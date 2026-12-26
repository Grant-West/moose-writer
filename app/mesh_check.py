"""Build a [Mesh] block with MOOSE's --mesh-only and summarize what it made (size, blocks, boundaries)."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

NUM = r"[-+0-9.eE]+"
BOX = re.compile(rf"\(x,y,z\)=\(\s*({NUM}),\s*({NUM}),\s*({NUM})\)")


HINTS = [
    (r"add_mesh_generator is not registered", "inside [Mesh] sub-blocks every type must be a generator: GeneratedMeshGenerator, "
     "not GeneratedMesh; FileMeshGenerator, not FileMesh (Meshing essentials, section 2)."),
    (r"is not a registered object", "check the spelling of the type; generator names end in 'Generator'."),
    (r"input.*not found|Unable to find mesh generator|unknown mesh generator", "every 'input =' must name an earlier sub-block exactly."),
    (r"[Bb]lock.*(does not exist|not found)", "the block id or name doesn't exist at this step; check the mesh before this step with Check."),
    (r"[Bb]oundary.*(does not exist|not found)", "the boundary doesn't exist at this step; the boundary list from Check shows what does."),
]


def _box(lines, i):
    """Bounding box min/max from the lines following line i."""
    lo = hi = None
    for l in lines[i + 1:i + 6]:
        if "minimum" in l.lower() and (m := BOX.search(l)):
            lo = [float(v) for v in m.groups()]
        elif "maximum" in l.lower() and (m := BOX.search(l)):
            hi = [float(v) for v in m.groups()]
    return lo, hi


def parse(out):
    lines = out.splitlines()
    s = {"blocks": [], "sidesets": [], "nodesets": []}
    for key, pat in (("dim", r"spatial_dimension\(\)=(\d+)"), ("nodes", r"\bn_nodes\(\)=(\d+)"), ("elems", r"\bn_active_elem\(\)=(\d+)")):
        if m := re.search(pat, out):
            s[key] = int(m.group(1))
    if m := re.search(r"elem_default_orders\(\)=\{(\w+)", out):
        s["order"] = m.group(1)
    if m := re.search(rf"Global mesh volume = ({NUM})", out):
        s["volume"] = float(m.group(1))
    for i, l in enumerate(lines):
        if l.strip() == "Mesh Bounding Box:":
            mins, maxs = BOX.search(lines[i + 1]), BOX.search(lines[i + 2])
            if mins and maxs:
                s["bbox"] = [[float(v) for v in mins.groups()], [float(v) for v in maxs.groups()]]
        elif m := re.match(r"\s+Subdomain (\d+)(?: \((.*?)\))?: \d+ elems \((\w+), (\d+) active", l):
            vol = re.search(rf"Volume: ({NUM})", lines[i + 1]) if i + 1 < len(lines) else None
            s["blocks"].append({"id": int(m.group(1)), "name": m.group(2) or "", "elems": int(m.group(4)), "type": m.group(3),
                                "volume": float(vol.group(1)) if vol else None})
        elif m := re.match(r"\s+Sideset (\d+)(?: \((.*?)\))?, (\d+) sides \((\w+)\)", l):
            vol = re.search(rf"Side volume: ({NUM})", lines[i + 1]) if i + 1 < len(lines) else None
            lo, hi = _box(lines, i)
            s["sidesets"].append({"id": int(m.group(1)), "name": m.group(2) or "", "sides": int(m.group(3)),
                                  "area": float(vol.group(1)) if vol else None, "bbox": [lo, hi] if lo else None})
        elif m := re.match(r"\s+Nodeset (\d+)(?: \((.*?)\))?, (\d+) nodes", l):
            lo, hi = _box(lines, i)
            s["nodesets"].append({"id": int(m.group(1)), "name": m.group(2) or "", "nodes": int(m.group(3)), "bbox": [lo, hi] if lo else None})
    return s


def extract_mesh_block(text):
    """The [Mesh] ... [] block from a pasted file or snippet (keeps everything if no [Mesh] header is found)."""
    m = re.search(r"^\s*\[Mesh\]", text, re.M)
    if not m:
        return text
    depth, out = 0, []
    for line in text[m.start():].splitlines():
        out.append(line)
        code = line.split("#", 1)[0].strip()
        if re.match(r"\[\s*(\.\./)?\s*\]$", code):
            depth -= 1
        elif re.match(r"\[[^\]]+\]$", code):
            depth += 1
        if depth == 0:
            break
    return "\n".join(out)


def check(text, exe, env_bin="", keep_dir=None, timeout=180):
    """Returns {'ok', 'summary' or 'error', 'exodus' (path of the written mesh)}."""
    block = extract_mesh_block(text).strip()
    if not block:
        return {"ok": False, "error": "Paste a [Mesh] block first."}
    if not exe or not Path(exe).expanduser().exists():
        return {"ok": False, "error": "MOOSE executable not found. Set it in Settings."}
    d = Path(keep_dir) if keep_dir else Path(tempfile.mkdtemp(prefix="mesh_check_"))
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("mesh*"):
        old.unlink()
    (d / "mesh.i").write_text(block + "\n")
    env = {**os.environ, "OMP_NUM_THREADS": "1"}
    if env_bin:
        env["PATH"] = env_bin + os.pathsep + env.get("PATH", "")
    try:
        p = subprocess.run([str(Path(exe).expanduser()), "-i", "mesh.i", "--mesh-only", "--color", "off"], cwd=d,
                           capture_output=True, text=True, errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Building the mesh took more than {timeout} s. Use fewer elements."}
    out = p.stdout + p.stderr
    if p.returncode:
        i = out.find("*** ERROR ***")
        msg = out[i + 13:] if i >= 0 else "\n".join(out.splitlines()[-12:])
        msg = msg.split("Stack frames")[0].strip()[:1500]
        for pat, hint in HINTS:
            if re.search(pat, msg):
                msg += "\n\nHint: " + hint
                break
        return {"ok": False, "error": msg}
    exo = d / "mesh_in.e"
    return {"ok": True, "summary": parse(out), "exodus": str(exo) if exo.exists() else None, "mesh": block}


def describe(s):
    """One paragraph naming the boundaries and blocks, for pasting into a prompt."""
    parts = []
    ss = [b["name"] or str(b["id"]) for b in s["sidesets"]]
    ns = [b["name"] or str(b["id"]) for b in s["nodesets"] if (b["name"] or str(b["id"])) not in ss]
    bl = [b["name"] or str(b["id"]) for b in s["blocks"]]
    if ss:
        parts.append("Its boundaries (sidesets) are " + ", ".join(ss) + ".")
    if ns:
        parts.append("Its node sets are " + ", ".join(ns) + ".")
    if len(bl) > 1 and any(b["name"] for b in s["blocks"]):
        parts.append("Its blocks are " + ", ".join(bl) + ".")
    return " ".join(parts)
