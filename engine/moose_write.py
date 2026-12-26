"""Plain English -> a MOOSE input file that passes MOOSE's check AND runs.

In a terminal it first asks about missing essentials (supports, loads, material values, dimension, what to report); --no-ask skips that.

  moose_write.py "steady conduction in a 10 cm wall, 100 C left, 20 C right, k = 45" -o wall.i

Each try: (1) the model writes a file, shown the 3 most similar worked examples from its training library;
(2) MOOSE --check-input; (3) the file is run; (4) checks that the request's numbers appear in the file and that a
requested postprocessor exists. After a failure it alternates between a repair (the exact error, with real object
names from your MOOSE build, sent back) and a fresh attempt. It stops at the first file that passes everything,
otherwise keeps the best one. Values reported by the run are printed. A run that works can still be the wrong
problem: read the file."""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import EXES, ROOT, check_input, parse_hit, walk  # noqa: E402
from repair_prompts import repair_message  # noqa: E402
from retry_text import clean  # noqa: E402
from score import extract  # noqa: E402

SYSTEM = ("You are an assistant for the MOOSE finite element framework. When asked for an input file, "
          "reply with only the complete input file in HIT syntax, with no explanation.")
SIDES = (" (MOOSE's GeneratedMesh names its sides left/right for x, bottom/top for y and back/front for z.)")
UNIT = {"m": 1, "s": 1, "w": 1, "c": 1, "k": 1, "gpa": 1e9, "mpa": 1e6, "kpa": 1e3, "pa": 1, "km": 1e3, "cm": 1e-2, "mm": 1e-3, "kw": 1e3, "mw": 1e6}


# ---------------------------------------------------------------- model
def ask(messages, a, temperature=0.0, seed=0):
    host = a.host if "://" in a.host else "http://" + a.host
    body = {"model": a.model, "messages": messages, "stream": False, "think": False,
            "options": {"temperature": temperature, "seed": seed, "num_ctx": a.ctx, "num_predict": 3584}}
    req = urllib.request.Request(host + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=3600))["message"]["content"]


# ---------------------------------------------------------------- similar examples (small BM25, no extra packages)
def words(s):
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?", s.lower())


def similar(request, path, k):
    if k <= 0 or not path.exists():
        return []
    rows = [json.loads(l) for l in open(path)]
    docs = [Counter(words(r["request"])) for r in rows]
    N, avg = len(docs), sum(sum(d.values()) for d in docs) / len(docs)
    df = Counter(w for d in docs for w in d)
    q = set(words(request))

    def score(d):
        n = sum(d.values())
        return sum(math.log(1 + (N - df[w] + 0.5) / (df[w] + 0.5)) * d[w] * 2.2 / (d[w] + 1.2 * (0.25 + 0.75 * n / avg)) for w in q if w in d)
    best = sorted(range(N), key=lambda i: -score(docs[i]))[:k]
    return [rows[i] for i in reversed(best)]  # most similar last


# ---------------------------------------------------------------- checks beyond --check-input
def unsupported(text):
    """Displacement components that no boundary condition holds or prescribes (the part could slide freely)."""
    tree = parse_hit(text)
    disps = next((n["params"]["displacements"].split() for n in walk(tree) if "displacements" in n["params"]), [])
    held = set(disps[:1]) if re.search(r"coord_type\s*=\s*'?\"?\w*RZ", text) else set()  # hoop stiffness holds the radius
    for top in tree["children"]:
        if top["name"].split("/")[0] == "BCs":
            for n in walk(top):
                kind = n["params"].get("type", "")
                if "Dirichlet" in kind or "Displacement" in kind or "Periodic" in top["name"] + n["name"]:
                    held |= set((n["params"].get("variable", "") + " " + n["params"].get("displacements", "")).split())
                    if "Inclined" in kind or n["name"] == "Periodic" or ("variable" not in n["params"] and "auto_direction" in n["params"]):
                        held |= set(disps)
    return [d for d in disps if d not in held]


def request_values(request):
    """Numbers the user gave, each with the forms it may take in a file (unit-converted, C or K)."""
    out = []
    for m in re.finditer(r"(?<![\w.])(-?\d+(?:\.\d+)?(?:e-?\d+)?)\s*(?:x\s*10\^(-?\d+))?\s*([a-zA-Z]+)?", request):
        v = float(m.group(1)) * (10 ** int(m.group(2)) if m.group(2) else 1); u = (m.group(3) or "").lower()
        if u in ("d", "nd", "rd", "th", "st", "layers", "elements", "holes", "tries") or abs(v) in (0, 1, 2, 3) and u not in UNIT:
            continue
        forms = {v, v * UNIT.get(u, 1)}
        if u in ("c", "k") or "°" in request[m.end():m.end() + 2]:
            forms |= {v + 273.15, v - 273.15}
        out.append((m.group(0).strip(), forms))
    return out


def autofix(text):
    """Fix known spelling traps without asking the model. Returns (text, list of what changed)."""
    done = []
    if re.search(r"planar_formulation\s*=\s*'?PLANE_STRESS\b", text):
        text = re.sub(r"planar_formulation\s*=\s*'?PLANE_STRESS'?", "planar_formulation = WEAK_PLANE_STRESS", text); done.append("PLANE_STRESS -> WEAK_PLANE_STRESS")
    weak = re.search(r"planar_formulation\s*=\s*'?WEAK_PLANE_STRESS", text)
    if weak and "out_of_plane_strain" not in text:
        line = text[:weak.start()].rsplit("\n", 1)[-1]
        text = text[:weak.end()] + "\n" + " " * (len(line) - len(line.lstrip())) + "out_of_plane_strain = strain_zz" + text[weak.end():]; done.append("added out_of_plane_strain")
    if not weak and "out_of_plane_strain" in text:
        text = re.sub(r"\n[ \t]*out_of_plane_strain\s*=.*", "", text); done.append("removed out_of_plane_strain (only for WEAK_PLANE_STRESS)")
    if weak:
        var = re.search(r"out_of_plane_strain\s*=\s*'?(\w+)", text).group(1)
        if not re.search(rf"^\s*\[{var}\]", text, re.M):
            if re.search(r"^\[Variables\]", text, re.M):
                text = re.sub(r"^\[Variables\]\n", f"[Variables]\n  [{var}]\n  []\n", text, count=1, flags=re.M)
            else:
                text = text.rstrip() + f"\n\n[Variables]\n  [{var}]\n  []\n[]\n"
            done.append(f"added variable {var}")
    return text, done


def file_numbers(text):
    nums = set()
    for t in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", re.sub(r"#.*", "", text)):
        nums.add(float(t))
    return nums


def soft_issues(request, text):
    have, issues = file_numbers(text), []
    missing = [s for s, forms in request_values(request) if not any(abs(f - x) <= 1e-6 * max(abs(f), 1e-12) for f in forms for x in have)]
    if missing:
        issues.append("these values from the request do not appear in the file (check units): " + ", ".join(dict.fromkeys(missing)))
    if re.search(r"postprocessor|report|output .* to csv|print", request, re.I) and not re.search(r"^\s*\[Postprocessors\]", text, re.M):
        issues.append("the request asks for a reported value but the file has no [Postprocessors] block")
    low = request.lower()
    if "plane strain" in low and not re.search(r"PLANE_STRAIN", text):
        issues.append("the request says plane strain, so use planar_formulation = PLANE_STRAIN")
    if "plane stress" in low and re.search(r"=\s*'?PLANE_STRAIN", text):
        issues.append("the request says plane stress, but the file uses PLANE_STRAIN; use WEAK_PLANE_STRESS")
    if re.search(r"\brz\b|axisymmetric|axi-symmetric", low) and not re.search(r"coord_type\s*=\s*'?RZ", text):
        issues.append("the request is axisymmetric, so set coord_type = RZ in [Mesh]")
    if re.search(r"after \d|at t ?=|time step|transient|end time|seconds|\bdt\b", low) and re.search(r"type\s*=\s*Steady\b", text):
        issues.append("the request asks for a result in time, so the Executioner must be Transient")
    if loose := unsupported(text):
        issues.append(f"nothing holds {', '.join(loose)}, so the part can move freely; add the supports the request describes")
    return issues


# ---------------------------------------------------------------- checklist for vague requests
def has(low, *pats):
    return any(re.search(p, low) for p in pats)


def checklist(request):
    """Questions about essentials the request leaves out. Rules only: it never fills in numbers itself."""
    low = request.lower(); q = []
    solid = has(low, r"stress|strain|displac|deform|elastic|load|pressure|tension|compress|\bpa\b|gpa|mpa|young|\be\s*=|pull|push|bend")
    expansion = has(low, r"expansion|alpha|thermal strain")
    heat = has(low, r"heat (flux|source|transfer|conduction|generat)|conduct|convect|flux|w/m|insulat") or (
        has(low, r"heat|temperatur|therm|\bhot\b|cool|warm|\d\s*°?c\b") and not (solid and expansion))
    if not heat and not solid:
        q.append(("Physics", "What physics: heat transfer, elasticity (stress), or both?"))
    shape = r"\b[123]\s*-?d\b|plane str|axisymm|\brz\b|dimension|\bcube\b|\bblock\b|\bbox\b|column|slab|wall|\bbar\b|\brod\b|beam|sphere|cylinder|tube|pipe|\bz\s*(=|axis|from|direction)|square|layers?\b"
    if solid and not has(low, shape):
        q.append(("Dimension", "1D, 2D (plane stress or plane strain), axisymmetric (RZ), or 3D?"))
    elif solid and has(low, r"\b2\s*-?d\b|two.dimension|square|plate") and not has(low, r"plane str|axisymm|\brz\b|3\s*-?d|cube|\bz\b"):
        q.append(("Formulation", "For 2D elasticity: plane stress or plane strain?"))
    if not has(low, r"\d\s*(m|cm|mm|km)\b|\bx\s*(=|from)|radius|\(\s*-?\d|unit (square|cube|length)"):
        q.append(("Geometry", "What are the dimensions (with units, or as coordinates)?"))
    if heat and not has(low, r"\bk\s*=|conductiv|w/m\s*k|w/mk"):
        q.append(("Thermal conductivity", "What is the thermal conductivity k (W/mK)?"))
    transient = has(low, r"after \d|at t ?=|time step|transient|end time|seconds|\bdt\b|over time|cool(s|ing) down|heat(s|ing) up")
    if heat and transient and not has(low, r"density|rho|specific heat|\bcp\b|diffusiv"):
        q.append(("Density and specific heat", "For a time-dependent heat problem: density (kg/m3) and specific heat (J/kgK)?"))
    if transient and not has(low, r"\d\s*(s|sec|seconds|min|minutes|h|hours)\b|end time|t\s*=\s*\d"):
        q.append(("Time", "How long should it run, and with what time step?"))
    if solid and not has(low, r"\be\s*=|young|modulus|gpa|steel|alumin|concrete|titanium|copper"):
        q.append(("Young's modulus", "What is the Young's modulus E (and Poisson's ratio)?"))
    if solid and not has(low, r"\bnu\b|poisson|ν"):
        q.append(("Poisson's ratio", "What is Poisson's ratio?"))
    if solid and not has(low, r"fix|held|hold|roller|clamp|pin|support|symmetr|restrain|cannot move|constrain|built.in|confin|stop|rigid|u_[xyz]\s*=|axisymm|\brz\b|hydrostatic"):
        q.append(("Supports", "What holds the part? Which faces or points are fixed, and in which directions?"))
    if solid and not has(low, r"pa\b|gpa|mpa|kpa|\bn\b|newton|force|displacement of|moved by|heated|cooled|temperature (rise|change)|gravity|weight"):
        q.append(("Load", "What load acts on it, where, in which direction and how big?"))
    if heat and not has(low, r"\d\s*°?\s*c\b|\d\s*k\b|flux|w/m2|insulat|convect|\bh\s*=|heat source|generat|w/m3|held at|(is|are|at) (at )?-?\d|edges? at"):
        q.append(("Thermal boundary conditions", "What are the thermal boundary conditions (fixed temperatures, heat flux, convection)?"))
    if not has(low, r"report|postprocessor|output|print|what is|find|give"):
        q.append(("Report", "Which value should it report (for example the temperature or displacement at a point)?"))
    return q


def ask_user(request):
    qs = checklist(request)
    if not qs:
        return request
    print("A few details are missing. Answer each (or press Enter to let the model choose):", file=sys.stderr)
    extra = []
    for label, q in qs:
        try:
            ans = input(f"  - {q} ").strip()
        except EOFError:
            break
        if ans:
            extra.append(f"{label}: {ans.rstrip('.')}.")
    if extra:
        request = request.rstrip() + " " + " ".join(extra)
        print(f"Request used:\n  {request}", file=sys.stderr)
    return request


# ---------------------------------------------------------------- running
def run(text, exe, timeout):
    """Run in a scratch folder. Returns (ok, message or {postprocessor: value})."""
    d = Path(tempfile.mkdtemp(prefix="moose_write_"))
    try:
        (d / "input.i").write_text(text)
        try:
            p = subprocess.run([str(exe), "-i", "input.i", "--no-color", "Outputs/mw/type=CSV"], cwd=d, capture_output=True,
                               text=True, errors="replace", timeout=timeout, env={**os.environ, "OMP_NUM_THREADS": "1"})
        except subprocess.TimeoutExpired:
            return False, f"the run took longer than {timeout} s; use a coarser mesh or fewer time steps"
        out = p.stdout + p.stderr
        if p.returncode or "Solve Did NOT Converge" in out or "Solve Failed" in out:
            i = out.find("*** ERROR ***")
            tail = out[i:i + 700] if i >= 0 else "\n".join(out.splitlines()[-15:])
            return False, ("the solve did not converge. " if "Converge" in out else "") + clean(tail.split("Stack frames")[0])[:700]
        c = list(d.glob("*mw.csv"))
        if not c:
            return True, {}
        rows = c[0].read_text().split()
        return True, {k: float(v) for k, v in zip(rows[0].split(","), rows[-1].split(",")) if k != "time"}
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------- main loop
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("request")
    ap.add_argument("-o", "--out", default="generated.i")
    ap.add_argument("--app", default="raccoon", choices=sorted(EXES), help="MOOSE program to check with")
    ap.add_argument("--exe", default=os.environ.get("MOOSE_EXE"), help="path to a MOOSE executable (overrides --app)")
    ap.add_argument("--tries", type=int, default=6, help="most files to generate (default 6)")
    ap.add_argument("--examples", type=int, default=3, help="similar worked examples shown to the model (0 = none)")
    ap.add_argument("--library", default=str(ROOT / "out/examples.jsonl"))
    ap.add_argument("--no-run", action="store_true", help="only --check-input; do not run the file")
    ap.add_argument("--run-timeout", type=int, default=300)
    ap.add_argument("--model", default="moose-qwen")
    ap.add_argument("--ctx", type=int, default=16384)
    ap.add_argument("--host", default=os.environ.get("OLLAMA_HOST", "127.0.0.1:11434"))
    ap.add_argument("--no-ask", action="store_true", help="never ask about missing details (asking only happens in a terminal)")
    ap.add_argument("--checklist", action="store_true", help="only print what the request leaves out, then stop")
    ap.add_argument("--trace", help="write every attempt (file, outcome, message sent back) to this JSON file")
    a = ap.parse_args()
    if a.checklist:
        print("\n".join(q for _, q in checklist(a.request)) or "nothing obvious is missing"); return 0
    if not a.no_ask and sys.stdin.isatty():
        a.request = ask_user(a.request)
    if Path(a.out).exists():
        sys.exit(f"{a.out} already exists; choose another name with -o")
    exe = Path(a.exe) if a.exe else EXES[a.app]
    if a.exe:
        EXES["custom"] = exe; a.app = "custom"
    # parameter catalog for repair hints: this program's own if exported, else raccoon's (same framework objects)
    cat_key = a.app if (ROOT / "catalog" / f"{a.app}.json").exists() else "raccoon"
    ask_text = a.request + (SIDES if re.search(r"\bz\b|3d|three.dimension|cube|column|\bbox\b|\bblock\b", a.request, re.I) else "")
    shots = []
    for r in similar(a.request, Path(a.library), a.examples):
        shots += [{"role": "user", "content": r["request"]}, {"role": "assistant", "content": r["file"]}]
    start = [{"role": "system", "content": SYSTEM}] + shots + [{"role": "user", "content": ask_text}]
    messages, temperature, seen, best, trace = start, 0.0, set(), None, []
    for n in range(1, a.tries + 1):
        t0 = time.time()
        text, fixed = autofix(extract(ask(messages, a, temperature, n)))
        if fixed:
            print(f"try {n}: fixed automatically: {'; '.join(fixed)}", file=sys.stderr)
        ok, err = check_input(text, a.app)
        score, values, issues = 0, {}, []
        if not ok:
            reason = next((l.strip() for l in clean(err).splitlines() if "ERROR" not in l and not l.startswith(("The following occurred", "input.i:"))), clean(err))[:140]
            fix = repair_message(text, err, cat_key); status = "rejected by check: " + reason
        else:
            score = 1; issues = soft_issues(a.request, text)
            ran, res = (True, {}) if a.no_run else run(text, exe, a.run_timeout)
            if not ran:
                status = "passes check, run fails: " + res[:140]
                fix = f"MOOSE accepted the file but running it failed:\n{res}\nFix the file. Reply with only the complete corrected input file."
            else:
                score, values = 2 + (not issues), res
                status = "runs" + ("" if not issues else "; but " + "; ".join(issues))
                fix = "The file runs, but " + "; ".join(issues) + ". Fix the file to match the request. Reply with only the complete corrected input file."
        print(f"try {n}: {status} ({time.time() - t0:.0f} s)", file=sys.stderr, flush=True)
        trace.append({"try": n, "repair": len(messages) > len(start), "text": text, "score": score, "status": status, "values": values, "fix": None if score == 3 else fix})
        if a.trace:
            Path(a.trace).write_text(json.dumps(trace))
        if score and (best is None or score > best[0]):
            best = (score, text, values, issues)
        if score == 3:
            break
        if n % 2 and text not in seen:  # odd tries failed: repair that file next
            messages, temperature = start + [{"role": "assistant", "content": text[:6000]}, {"role": "user", "content": fix}], 0.0
        else:  # a repair failed, or the model repeated itself: start again with some randomness
            messages, temperature = start, 0.7
        seen.add(text)
    if best is None:
        Path(a.out + ".failed").write_text(text)
        print(f"no file passed MOOSE's check in {a.tries} tries; last one saved as {a.out}.failed", file=sys.stderr)
        return 1
    score, text, values, issues = best
    Path(a.out).write_text(text)
    if values:
        print("reported values: " + ", ".join(f"{k} = {v:.6g}" for k, v in values.items()), file=sys.stderr)
    note = {3: "it passes the check and runs", 2: "it runs, but: " + "; ".join(issues), 1: "it passes the check but did NOT run"}[score]
    print(f"wrote {a.out}: {note}. Read it before relying on it.", file=sys.stderr)
    return 0 if score >= 2 else 1


if __name__ == "__main__":
    sys.exit(main())
