"""MOOSE Writer: a desktop chat window for the fine-tuned MOOSE model.

You type a request in plain English. The engine (engine/moose_write.py) asks the model for a MOOSE input
file, checks it with MOOSE, runs it, and repairs it until it works. The app then runs the winning file
once more inside a project folder, so the Exodus (.e) and CSV results are kept, and records the
headline numbers (max temperature, max stress, the values you asked for) in the project log.

  python3 app/main.py            native window (needs pywebview)
  python3 app/main.py --browser  same app in your web browser (no extra packages)
"""
import csv
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
ENGINE = REPO / "engine"
UI = HERE / "ui"
CONFIG_DIR = Path.home() / ".moose-writer"
CONFIG = CONFIG_DIR / "config.json"

sys.path.insert(0, str(ENGINE))
os.environ.setdefault("MOOSE_FT_ROOT", str(ENGINE))
from common import parse_hit, walk  # noqa: E402
from moose_write import checklist  # noqa: E402

sys.path.insert(0, str(HERE))
import mesh_check  # noqa: E402

EXE_GUESSES = ["~/projects/raccoon/raccoon-opt", "~/projects/moose/modules/combined/combined-opt",
               "~/projects/moose/modules/solid_mechanics/solid_mechanics-opt"]
ENV_GUESSES = ["~/miniforge3/envs/moose/bin", "~/miniforge/envs/moose/bin", "~/miniconda3/envs/moose/bin",
               "~/mambaforge/envs/moose/bin", "~/anaconda3/envs/moose/bin", "/opt/conda/envs/moose/bin"]


def first_existing(paths):
    return next((str(Path(p).expanduser()) for p in paths if Path(p).expanduser().exists()), "")


def load_config():
    cfg = {"model": "moose-qwen-r3", "tries": 6, "run_timeout": 300, "ollama_host": "127.0.0.1:11434",
           "projects_dir": str(Path.home() / "MOOSE Writer Projects"),
           "moose_exe": os.environ.get("MOOSE_EXE") or first_existing(EXE_GUESSES),
           "moose_env_bin": first_existing(ENV_GUESSES),
           "mpi": False, "mpi_n": 4, "mpi_tries": False}
    try:
        cfg.update(json.loads(CONFIG.read_text()))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2))


def slug(text, n=40):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:n].rstrip("-") or "run"


def short_title(text, n=80):
    first = text.strip().splitlines()[0]
    first = re.split(r"(?<=[.;])\s", first)[0].rstrip(".;")  # first sentence
    return first if len(first) <= n else first[:n].rsplit(" ", 1)[0] + "…"


def show_in_file_manager(path):
    p = Path(path)
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", "-R", str(p)])
    elif system == "Windows":
        subprocess.Popen(["explorer", "/select,", str(p)])
    elif "microsoft" in platform.release().lower():  # WSL: open the folder in Windows Explorer
        win = subprocess.run(["wslpath", "-w", str(p.parent if p.is_file() else p)], capture_output=True, text=True).stdout.strip()
        subprocess.Popen(["explorer.exe", win])
    else:
        subprocess.Popen(["xdg-open", str(p.parent if p.is_file() else p)])


def open_file(path):
    system = platform.system()
    if system == "Darwin":
        subprocess.Popen(["open", "-t", str(path)] if str(path).endswith(".i") else ["open", str(path)])
    elif system == "Windows":
        os.startfile(str(path))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(path)])


# ---------------------------------------------------------------- reading the winning file
def file_facts(text):
    """What the extra outputs need: temperature variable, whether there is a stress tensor, AD or not, units."""
    root = parse_hit(text)
    blocks = {n["name"]: n for n in root["children"]}
    variables = [c["name"] for c in blocks.get("Variables", {"children": []})["children"]]
    variables += (blocks.get("Variables", {}).get("params", {}).get("names", "") or "").split()
    temp = next((v for v in variables if v.lower() in ("t", "temp", "temperature")), None) or \
        next((v for v in variables if "temp" in v.lower()), None)
    types = [n["params"].get("type", "") for n in walk(root)]
    stress = any(re.search(r"Compute\w*Stress", t) for t in types) or "SolidMechanics" in text or "TensorMechanics" in text
    ad = any(re.match(r"AD\w*Stress", t) for t in types) or "use_automatic_differentiation = true" in text
    base = ""
    for n in walk(root):
        if re.search(r"Compute\w*Stress", n["params"].get("type", "")) and n["params"].get("base_name"):
            base = n["params"]["base_name"] + "_"
    E = None
    for n in walk(root):
        for k in ("youngs_modulus", "E"):
            try:
                E = float(n["params"][k])
            except (KeyError, ValueError):
                pass
    return {"temp": temp, "stress": stress, "ad": ad, "base": base, "E": E}


def extra_outputs(facts, ad):
    args = []
    if facts["temp"]:
        for kind in ("max", "min"):
            args += [f"Postprocessors/mw_{kind}_T/type=NodalExtremeValue", f"Postprocessors/mw_{kind}_T/variable={facts['temp']}",
                     f"Postprocessors/mw_{kind}_T/value_type={kind}"]
    if facts["stress"]:
        aux = "ADRankTwoScalarAux" if ad else "RankTwoScalarAux"
        for name, scalar, kind in (("vm", "VonMisesStress", "max"), ("s1", "MaxPrincipal", "max"), ("s3", "MinPrincipal", "min")):
            args += [f"AuxVariables/mw_{name}/family=MONOMIAL", f"AuxVariables/mw_{name}/order=CONSTANT",
                     f"AuxKernels/mw_{name}/type={aux}", f"AuxKernels/mw_{name}/variable=mw_{name}",
                     f"AuxKernels/mw_{name}/rank_two_tensor={facts['base']}stress", f"AuxKernels/mw_{name}/scalar_type={scalar}",
                     "AuxKernels/mw_%s/execute_on=timestep_end" % name,
                     f"Postprocessors/mw_{kind}_{name}/type=ElementExtremeValue", f"Postprocessors/mw_{kind}_{name}/variable=mw_{name}",
                     f"Postprocessors/mw_{kind}_{name}/value_type={kind}"]
    return args


def units(request, facts):
    low = request.lower()
    t_unit = "°C" if re.search(r"\d\s*°?\s*c\b|celsius", low) else "K" if re.search(r"\d\s*k\b|kelvin", low) else ""
    if facts["E"] is None:
        s_unit, s_scale = ("MPa", 1e-6) if re.search(r"\d\s*(gpa|pa)\b", low) and "mpa," not in low else ("", 1)
    elif facts["E"] > 1e7:
        s_unit, s_scale = "MPa", 1e-6  # modulus in Pa: show stresses in MPa
    elif facts["E"] > 1e3:
        s_unit, s_scale = "MPa", 1  # modulus already in MPa (e.g. 70000)
    else:
        s_unit, s_scale = "GPa", 1
    return t_unit, s_unit, s_scale


def read_csv(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def moose_error(out, fname=""):
    """MOOSE's own error message from its output, without the stack trace; file paths shortened to 'line N'."""
    m = re.findall(r"\*\*\* ERROR \*\*\*\n(.*?)(?:\n\s*\n|\nStack frames|\Z)", out, re.S)
    if m:
        text = m[-1].strip()
    elif "Solve Did NOT Converge" in out or "did not converge" in out.lower():
        text = "The solve did not converge. Try smaller time steps, more nonlinear iterations, or a different preconditioner."
    elif "took too long" in out:
        text = "The run took longer than an hour and was stopped."
    else:
        text = "\n".join(out.strip().splitlines()[-8:])
    return re.sub(r"\S*?" + re.escape(fname) + r":(\d+)(?:\.\d+)?:?", r"line \1:", text) if fname else text


def mpiexec_path(cfg):
    env_bin = cfg.get("moose_env_bin") or ""
    for name in ("mpiexec", "mpirun"):
        c = Path(env_bin).expanduser() / name if env_bin else None
        if c and c.exists():
            return str(c)
        if shutil.which(name):
            return shutil.which(name)
    return ""


def moose_cmd(cfg, parallel=None):
    """The command that starts MOOSE: the executable, or mpiexec -n N executable when parallel is on."""
    exe = str(Path(cfg.get("moose_exe") or "moose-opt").expanduser())
    on = cfg.get("mpi") if parallel is None else parallel
    n = max(1, int(cfg.get("mpi_n") or 1))
    mpi = mpiexec_path(cfg)
    return [mpi, "-n", str(n), exe] if on and n > 1 and mpi else [exe]


def mpi_wrapper(cfg):
    """A tiny script that runs MOOSE under mpiexec, given to the engine as its executable for the model's tries."""
    cmd = moose_cmd(cfg)
    if len(cmd) == 1:
        return cmd[0]
    w = CONFIG_DIR / "moose_mpi.sh"
    CONFIG_DIR.mkdir(exist_ok=True)
    w.write_text("#!/bin/sh\n# written by MOOSE Writer: run MOOSE in parallel\nexec " + " ".join(f"'{c}'" for c in cmd) + ' "$@"\n')
    w.chmod(0o755)
    return str(w)


def mesh_only(path, cfg, timeout=300):
    """Build just the mesh of a whole input file (MOOSE --mesh-only) in its own folder, then stop."""
    p = Path(path)
    out_e = p.with_name(p.stem + "_mesh.e")
    env = {**os.environ, "OMP_NUM_THREADS": "1"}
    if cfg.get("moose_env_bin"):
        env["PATH"] = cfg["moose_env_bin"] + os.pathsep + env.get("PATH", "")
    cmd = moose_cmd(cfg) + ["-i", p.name, "--mesh-only", out_e.name, "--color", "off"]
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=p.parent, capture_output=True, text=True, errors="replace", timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Building the mesh took more than {timeout} s."}
    out = r.stdout + r.stderr
    if r.returncode:
        msg = moose_error(out, p.name)
        for pat, hint in mesh_check.HINTS:
            if re.search(pat, msg):
                msg += "\n\nHint: " + hint
                break
        return {"ok": False, "error": msg}
    return {"ok": True, "summary": mesh_check.parse(out), "exodus": str(out_e) if out_e.exists() else None,
            "seconds": round(time.time() - t0, 1), "command": " ".join(Path(c).name if i == 0 else c for i, c in enumerate(cmd))}


def save_tries(d):
    """Write each attempt in <project>/trace.json to <project>/tries/tryN.i and list them."""
    d = Path(d)
    try:
        trace = json.loads((d / "trace.json").read_text())
    except (OSError, ValueError):
        return []
    out = []
    for t in trace:
        f = d / "tries" / f"try{t['try']}.i"
        if not f.exists() and t.get("text"):
            f.parent.mkdir(exist_ok=True)
            f.write_text(t["text"])
        st = t.get("status", "")
        out.append({"try": t["try"], "status": st, "file": str(f), "fix": (t.get("fix") or "")[:4000],
                    "good": st.startswith("runs") and "but" not in st})
    return out


def engine_step(pgid):
    """What the engine is doing now, from its child processes: 'check', 'run' or 'write' (asking the model)."""
    try:
        ps = subprocess.run(["ps", "-A", "-o", "pgid=,args="], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    step = "write"
    for line in ps.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and parts[0] == str(pgid) and " -i input.i" in parts[1]:
            step = "check" if "--check-input" in parts[1] else "run"
    return step


def move_to_trash(d):
    """Move a folder to the system Trash. Returns where it went."""
    d = Path(d)
    system = platform.system()
    if system == "Darwin":
        bin_ = Path.home() / ".Trash"
    elif system == "Linux" and shutil.which("gio"):
        if subprocess.run(["gio", "trash", str(d)], capture_output=True).returncode == 0:
            return "Trash"
        bin_ = None
    else:
        bin_ = None
    if bin_ is None or not bin_.exists():
        bin_ = d.parent / ".trash"  # fallback: a hidden folder inside the projects folder
    bin_.mkdir(exist_ok=True)
    dest = bin_ / d.name
    if dest.exists():
        dest = bin_ / f"{d.name}_{datetime.now().strftime('%H%M%S')}"
    shutil.move(str(d), str(dest))
    return "Trash" if bin_.name == ".Trash" else str(bin_)


# ---------------------------------------------------------------- one run
class Run:
    def __init__(self, request, cfg, title=""):
        self.request, self.cfg = request.strip(), dict(cfg)
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        root = Path(self.cfg["projects_dir"]).expanduser()
        self.dir = root / f"{stamp}_{slug(title or self.request)}"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.name = slug(title or self.request, 30)
        self.lines, self.state, self.stage = [], "running", "Starting"
        self.step, self.try_no, self.step_t0, self.tries = "write", 1, time.time(), []
        self.t0, self.proc, self.stopped = time.time(), None, False
        self.summary = {"id": self.dir.name, "title": title or short_title(self.request), "request": self.request,
                        "created": datetime.now().isoformat(timespec="seconds"), "model": self.cfg["model"],
                        "dir": str(self.dir), "status": "running", "name": self.name}
        (self.dir / "request.txt").write_text(self.request + "\n")
        self.write_summary()
        threading.Thread(target=self.go, daemon=True).start()

    def write_summary(self):
        (self.dir / "project.json").write_text(json.dumps(self.summary, indent=2))

    def log(self, line):
        self.lines.append(line)
        with open(self.dir / "log.txt", "a") as f:
            f.write(line + "\n")

    def env(self):
        env = {**os.environ, "MOOSE_FT_ROOT": str(ENGINE), "OMP_NUM_THREADS": "1", "PYTHONUNBUFFERED": "1"}
        if self.cfg.get("moose_env_bin"):
            env["PATH"] = self.cfg["moose_env_bin"] + os.pathsep + env.get("PATH", "")
        return env

    def go(self):
        awake = None
        if platform.system() == "Darwin" and shutil.which("caffeinate"):
            awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])  # no idle sleep during the run
        try:
            self._go()
        except Exception as e:  # keep the window alive and say what happened
            self.log(f"app error: {e}")
            self.finish("failed")
        finally:
            if awake:
                awake.terminate()

    def _go(self):
        cfg, out = self.cfg, self.dir / f"{self.name}.i"
        cmd = [sys.executable, "-u", str(ENGINE / "moose_write.py"), self.request, "-o", str(out), "--no-ask",
               "--model", cfg["model"], "--tries", str(cfg["tries"]), "--run-timeout", str(cfg["run_timeout"]),
               "--host", cfg["ollama_host"], "--trace", str(self.dir / "trace.json")]
        if cfg.get("moose_exe"):
            cmd += ["--exe", mpi_wrapper(cfg) if cfg.get("mpi_tries") else cfg["moose_exe"]]
        self.stage = "Try 1: the model is writing the file"
        self.proc = subprocess.Popen(cmd, cwd=self.dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     errors="replace", env=self.env(), start_new_session=True)
        threading.Thread(target=self.watch, args=(self.proc,), daemon=True).start()
        tries = []
        for line in self.proc.stdout:
            line = line.rstrip()
            if not line:
                continue
            self.log(line)
            m = re.match(r"try (\d+): (.*?)(?: \((\d+) s\))?$", line)
            if m and m.group(3):
                n = int(m.group(1))
                tries.append({"try": n, "status": m.group(2), "seconds": int(m.group(3))})
                self.tries = self.saved_tries(tries)
                good = m.group(2).startswith("runs") and "but" not in m.group(2)
                self.try_no, self.step, self.step_t0 = n + 1, ("done" if good else "write"), time.time()
                self.stage = "Saving the file" if good else f"Try {n + 1}: the model is fixing the file"
        rc = self.proc.wait()
        self.summary["tries"] = tries
        self.tries = self.saved_tries(tries)
        if self.stopped:
            return self.finish("stopped")
        values = {}
        for line in self.lines:
            if line.startswith("reported values: "):
                for k, v in re.findall(r"(\S+) = (\S+)", line[len("reported values: "):].replace(",", " ")):
                    try:
                        values[k] = float(v)
                    except ValueError:
                        pass
        self.summary["values"] = values
        if not out.exists():
            self.summary["files"] = sorted(p.name for p in self.dir.iterdir())
            return self.finish("failed")
        self.summary["input_file"] = out.name
        ran = tries and tries[-1]["status"].startswith("runs") or any(t["status"].startswith("runs") for t in tries)
        if not ran:
            return self.finish("check_only")
        self.final_run(out)
        self.finish("ok" if rc == 0 and "but" not in (tries[-1]["status"] if tries else "") else "runs_with_warnings")

    stream = False  # FileRun shows MOOSE's own output live
    limit = None    # seconds for the final run; default 2 x the per-try limit

    def moose(self, args):
        """Run MOOSE in the project folder. Returns (return code, output, timed out)."""
        self.proc = subprocess.Popen(args, cwd=self.dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     errors="replace", env=self.env(), start_new_session=True)
        fired = []
        timer = threading.Timer(self.limit or 2 * int(self.cfg["run_timeout"]), lambda: (fired.append(1), self.kill()))
        timer.start()
        out = []
        try:
            for line in self.proc.stdout:
                out.append(line)
                if self.stream:
                    self.log(line.rstrip("\n"))
            rc = self.proc.wait()
        finally:
            timer.cancel()
        return rc, "".join(out), bool(fired)

    def saved_tries(self, tries):
        secs = {t["try"]: t["seconds"] for t in tries}
        return [dict(t, seconds=secs.get(t["try"])) for t in save_tries(self.dir)]

    STEPS = {"write": "the model is {verb} the file", "check": "MOOSE is checking the file", "run": "running the simulation"}

    def watch(self, proc):
        """Follow the engine's current step (writing / checking / running) while it works."""
        while proc.poll() is None and not self.stopped:
            step = engine_step(proc.pid)
            if step and self.step != "done" and step != self.step:
                self.step, self.step_t0 = step, time.time()
            if step and self.step != "done":
                verb = "writing" if self.try_no == 1 else "fixing"
                self.stage = f"Try {self.try_no}: " + self.STEPS[self.step].format(verb=verb)
            time.sleep(1)

    def final_run(self, out):
        """Run the winning file once more here, keeping Exodus + CSV and adding max T / stress outputs.
        Returns True when MOOSE finished and converged."""
        self.stage = "Running the final file to save results (.e, .csv)"
        self.step, self.step_t0 = "final", time.time()
        text = out.read_text()
        facts = file_facts(text)
        base = moose_cmd(self.cfg) + ["-i", out.name, "--color", "off",
                "Outputs/exodus=true", "Outputs/csv=true", f"Outputs/file_base={self.name}_out"]
        attempts = [extra_outputs(facts, facts["ad"])]
        if facts["stress"]:
            attempts.append(extra_outputs(facts, not facts["ad"]))
            attempts.append(extra_outputs({**facts, "stress": False}, False))
        attempts.append([])
        ok = False
        for extra in attempts:
            if self.stopped:
                return False
            rc, outtext, timed_out = self.moose(base + extra)
            (self.dir / "moose_run.log").write_text(outtext)
            if timed_out:
                self.log("final run: took too long; stopped it")
                return False
            if rc == 0 and "Solve Did NOT Converge" not in outtext:
                self.log("final run: done" + (" (without the extra max-value outputs)" if not extra else ""))
                ok = True
                break
            if self.stopped:
                return False
            if not extra or "mw_" not in outtext:  # the failure is in the file itself, not in the added outputs
                self.log("final run: failed (see moose_run.log)")
                break
            self.log("final run: retrying with fewer extra outputs")
        csvs = sorted(self.dir.glob(f"{self.name}_out*.csv"))
        main_csv = next((c for c in csvs if c.name == f"{self.name}_out.csv"), csvs[0] if csvs else None)
        t_unit, s_unit, s_scale = units(self.request, facts)
        headline = []
        if main_csv:
            rows = read_csv(main_csv)
            if len(rows) > 1 and rows[0].get("time") not in (None, "") and float(rows[0]["time"]) == 0:
                rows = rows[1:]  # transient: the t = 0 row is written before the postprocessors run
            if rows:
                last = rows[-1]

                def col(name, how):
                    vals = [float(r[name]) for r in rows if r.get(name) not in (None, "")]
                    return how(vals) if vals else None
                for key, label, how in (("mw_max_T", "Max T", max), ("mw_min_T", "Min T", min)):
                    if key in last:
                        headline.append({"label": label, "value": col(key, how), "unit": t_unit})
                for key, label, how in (("mw_max_vm", "Max von Mises", max), ("mw_max_s1", "Max principal", max),
                                        ("mw_min_s3", "Min principal", min)):
                    if key in last:
                        v = col(key, how)
                        headline.append({"label": label, "value": None if v is None else v * s_scale, "unit": s_unit})
                for k, v in last.items():
                    if k != "time" and not k.startswith("mw_") and v not in (None, ""):
                        self.summary["values"][k] = float(v)
                if "time" in last and len(rows) > 2:
                    self.summary["end_time"] = float(last["time"])
        self.summary["headline"] = headline
        self.summary["units"] = {"temperature": t_unit, "stress": s_unit}
        return ok

    def finish(self, status):
        self.summary["status"] = status
        self.summary["wall_s"] = round(time.time() - self.t0)
        self.summary["files"] = sorted(p.name for p in self.dir.iterdir() if p.is_file())
        exo = [f for f in self.summary["files"] if f.endswith(".e")]
        best = [f for f in exo if f == f"{self.name}_out.e"] or [f for f in exo if f.endswith("_out.e")] or [f for f in exo if not f.endswith("_mesh.e")] or exo
        self.summary["exodus"] = best[0] if best else None
        self.write_summary()
        self.state, self.stage = "done", {"ok": "Done", "runs_with_warnings": "Done, with warnings", "check_only": "Saved, but it did not run",
                                         "failed": "No working file", "stopped": "Stopped",
                                         "edit_failed": "MOOSE stopped with an error"}.get(status, status)

    def kill(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError, AttributeError):
                self.proc.terminate()

    def stop(self):
        self.stopped = True
        self.kill()


class FileRun(Run):
    """Run an input file the user edited, in its own project folder, with the same result outputs as the final run."""
    limit = 3600
    stream = True

    def __init__(self, path, cfg):
        self.cfg, self.path = dict(cfg), Path(path)
        self.dir, self.name = self.path.parent, self.path.stem
        try:
            self.summary = json.loads((self.dir / "project.json").read_text())
        except (OSError, ValueError):
            self.summary = {"id": self.dir.name, "title": self.name, "request": "", "created": datetime.now().isoformat(timespec="seconds")}
        self.summary["dir"] = str(self.dir)
        self.request = self.summary.get("request", "")
        self.lines, self.state, self.stage = [], "running", "MOOSE is running"
        self.step, self.try_no, self.step_t0, self.tries = "run", 0, time.time(), []
        self.t0, self.proc, self.stopped = time.time(), None, False
        threading.Thread(target=self.go, daemon=True).start()

    def log(self, line):
        self.lines.append(line)  # MOOSE's output is saved to moose_run.log; log.txt keeps the engine's story

    def _go(self):
        with open(self.dir / "log.txt", "a") as f:
            f.write(f"\nedited file run: {self.path.name} at {datetime.now().isoformat(timespec='seconds')}\n")
        for old in self.dir.glob(f"{self.name}_out*.csv"):  # MOOSE rewrites these; old ones must not feed the banner
            old.unlink()
        self.summary["values"] = {}
        self.summary.pop("error", None)
        ok = self.final_run(self.path)
        if not ok and not self.stopped:
            self.summary["error"] = moose_error("\n".join(self.lines), self.path.name)
        self.stage = "MOOSE is running"
        with open(self.dir / "log.txt", "a") as f:
            f.write(f"edited file run: {'stopped' if self.stopped else 'done' if ok else 'failed'}\n")
        if self.stopped:
            return self.finish("stopped")
        self.summary["input_file"] = self.path.name
        self.summary["edited"] = datetime.now().isoformat(timespec="seconds")
        self.finish("ok" if ok else "edit_failed")


# ---------------------------------------------------------------- what the window can call
class Api:
    def __init__(self):
        self._cfg = load_config()
        self._run = None
        self._filerun = None

    def get_config(self):
        return self._cfg

    def set_config(self, cfg):
        for k in ("mpi", "mpi_tries"):
            if k in cfg:
                cfg[k] = cfg[k] in (True, "true", "on", "1", 1)
        for k in ("tries", "run_timeout", "mpi_n"):
            if k in cfg:
                cfg[k] = int(cfg[k])
        self._cfg.update(cfg)
        save_config(self._cfg)
        return self.status()

    def status(self):
        host = self._cfg["ollama_host"]
        host = host if "://" in host else "http://" + host
        ollama, models = False, []
        try:
            with urllib.request.urlopen(host + "/api/tags", timeout=3) as r:
                models = [m["name"] for m in json.load(r)["models"]]
            ollama = True
        except Exception:
            pass
        want = self._cfg["model"]
        exe = self._cfg.get("moose_exe", "")
        return {"ollama": ollama, "models": models,
                "model_ok": any(m == want or m.split(":")[0] == want for m in models),
                "exe_ok": bool(exe) and Path(exe).expanduser().exists(), "exe": exe,
                "mpiexec": mpiexec_path(self._cfg), "moose_cmd": " ".join(moose_cmd(self._cfg)),
                "projects_dir": str(Path(self._cfg["projects_dir"]).expanduser()), "busy": bool(self._run and self._run.state == "running")}

    def questions(self, request):
        return [{"label": label, "question": q} for label, q in checklist(request)]

    def start(self, request, title=""):
        if self._run and self._run.state == "running":
            return {"error": "A run is already going. Stop it first."}
        if not request.strip():
            return {"error": "Type a request first."}
        self._run = Run(request, self._cfg, title)
        return {"id": self._run.summary["id"], "dir": str(self._run.dir)}

    def poll(self, since=0):
        r = self._run
        if not r:
            return {"state": "idle"}
        return {"state": r.state, "stage": r.stage, "elapsed": round(time.time() - r.t0) if r.state == "running" else r.summary.get("wall_s"),
                "step": r.step, "try_no": r.try_no, "step_elapsed": round(time.time() - r.step_t0), "run_timeout": r.cfg["run_timeout"],
                "dir": str(r.dir), "tries": r.tries,
                "lines": r.lines[since:], "next": len(r.lines), "summary": r.summary if r.state == "done" else None}

    def stop(self):
        if self._run:
            self._run.stop()
        return True

    def projects(self):
        root = Path(self._cfg["projects_dir"]).expanduser()
        out = []
        if root.exists():
            for pj in root.glob("*/project.json"):
                try:
                    s = json.loads(pj.read_text())
                except (OSError, ValueError):
                    continue
                s["dir"] = str(pj.parent)
                s["id"] = pj.parent.name
                s["hidden_recent"] = pj.parent.name in self._cfg.get("hidden_recent", [])
                if s.get("status") == "running" and not (self._run and self._run.dir == pj.parent and self._run.state == "running"):
                    s["status"] = "interrupted"
                out.append(s)
        return sorted(out, key=lambda s: s.get("created", ""), reverse=True)

    def read_text(self, path):
        p = Path(path)
        root = Path(self._cfg["projects_dir"]).expanduser().resolve()
        if (root not in p.resolve().parents and CONFIG_DIR.resolve() not in p.resolve().parents) or p.suffix not in (".i", ".txt", ".log", ".json", ".failed"):
            return ""
        return p.read_text(errors="replace")[:200000]

    def _project_file(self, path, suffixes=(".i",)):
        p = Path(path).expanduser().resolve()
        root = Path(self._cfg["projects_dir"]).expanduser().resolve()
        return p if root in p.parents and p.suffix in suffixes else None

    def write_text(self, path, text):
        """Save an edited input file. The first save keeps the model's version as <name>.model.i."""
        p = self._project_file(path)
        if not p:
            return {"error": "Only .i files inside the projects folder can be saved here."}
        backup = p.with_name(p.stem + ".model.i")
        if p.exists() and p.parent.name != "tries" and not p.stem.endswith(".model") and not backup.exists():
            shutil.copy2(p, backup)
        p.write_text(text)
        return {"ok": True, "backup": backup.name if backup.exists() else None}

    def run_file(self, path):
        p = self._project_file(path)
        if not p or not p.exists():
            return {"error": "That file is not an input file in the projects folder."}
        exe = self._cfg.get("moose_exe", "")
        if not exe or not Path(exe).expanduser().exists():
            return {"error": "MOOSE was not found. Set its path in Settings."}
        if self._filerun and self._filerun.state == "running":
            return {"error": "An edited file is already running. Stop it first."}
        self._filerun = FileRun(p, self._cfg)
        return {"ok": True, "exe": exe}

    def poll_file(self, since=0):
        r = self._filerun
        if not r:
            return {"state": "idle"}
        return {"state": r.state, "stage": r.stage, "path": str(r.path),
                "elapsed": round(time.time() - r.t0) if r.state == "running" else r.summary.get("wall_s"),
                "lines": r.lines[since:], "next": len(r.lines), "summary": r.summary if r.state == "done" else None}

    def stop_file(self):
        if self._filerun:
            self._filerun.stop()
        return True

    def delete_project(self, path):
        """Move a project folder to the Trash (recoverable), never a hard delete."""
        d = Path(path).expanduser().resolve()
        root = Path(self._cfg["projects_dir"]).expanduser().resolve()
        if d.parent != root or not (d / "project.json").exists():
            return {"error": "That is not a project folder."}
        for r in (self._run, self._filerun):
            if r and r.state == "running" and r.dir.resolve() == d:
                return {"error": "This project is running. Stop it first."}
        where = move_to_trash(d)
        self._cfg["hidden_recent"] = [x for x in self._cfg.get("hidden_recent", []) if x != d.name]
        save_config(self._cfg)
        return {"ok": True, "where": where}

    def hide_recent(self, project_id):
        """Take a project off the sidebar's Recent list (the folder stays)."""
        ids = self._cfg.setdefault("hidden_recent", [])
        if project_id == "*":
            ids[:] = [p["id"] for p in self.projects()]
        elif project_id not in ids:
            ids.append(project_id)
        save_config(self._cfg)
        return True

    def mesh_file(self, path):
        p = self._project_file(path)
        if not p or not p.exists():
            return {"ok": False, "error": "Save the file first."}
        exe = self._cfg.get("moose_exe", "")
        if not exe or not Path(exe).expanduser().exists():
            return {"ok": False, "error": "MOOSE was not found. Set its path in Settings."}
        return mesh_only(p, self._cfg)

    def tries(self, project_dir):
        d = Path(project_dir).expanduser().resolve()
        root = Path(self._cfg["projects_dir"]).expanduser().resolve()
        return save_tries(d) if d.parent == root else []

    def use_fix(self, project_dir, text):
        """Stop the model (if it is still working on this project), make `text` the project's input file, and run it."""
        d = Path(project_dir).expanduser().resolve()
        root = Path(self._cfg["projects_dir"]).expanduser().resolve()
        if d.parent != root or not (d / "project.json").exists():
            return {"error": "That is not a project folder."}
        r = self._run
        if r and r.state == "running" and r.dir.resolve() == d:
            r.summary["stopped_for_fix"] = True
            r.stop()
            for _ in range(100):
                if r.state == "done":
                    break
                time.sleep(0.1)
        if self._filerun and self._filerun.state == "running":
            return {"error": "An edited file is already running. Stop it first."}
        try:
            summary = json.loads((d / "project.json").read_text())
        except (OSError, ValueError):
            summary = {}
        name = summary.get("input_file") or (summary.get("name") or slug(summary.get("title") or d.name, 30)) + ".i"
        target = d / name
        res = self.write_text(str(target), text)
        if res.get("error"):
            return res
        summary["input_file"] = name
        (d / "project.json").write_text(json.dumps(summary, indent=2))
        self._filerun = FileRun(target, self._cfg)
        return {"ok": True, "path": str(target), "input_file": name, "dir": str(d)}

    def reveal(self, path):
        show_in_file_manager(path)
        return True

    def open(self, path):
        open_file(path)
        return True

    def readme(self):
        return (REPO / "README.md").read_text()

    def meshing_doc(self):
        return (REPO / "docs" / "MESHING.md").read_text()

    def check_mesh(self, text):
        return mesh_check.check(text, self._cfg.get("moose_exe", ""), self._cfg.get("moose_env_bin", ""),
                                keep_dir=CONFIG_DIR / "mesh_check")

    def mesh_prompt(self, text):
        """The text 'Use in prompt' puts in the chat box: the block verbatim plus the boundaries MOOSE reports."""
        res = self.check_mesh(text)
        block = mesh_check.extract_mesh_block(text).strip()
        names = mesh_check.describe(res["summary"]) if res.get("ok") else ""
        return {"ok": res.get("ok", False), "error": res.get("error"),
                "text": f"Use exactly this [Mesh] block:\n\n{block}\n\n{names}\n\n"
                        "(Describe the physics here: material values, what holds each boundary, the loads, and what to report.)"}

    def choose_folder(self):
        try:
            import webview
            res = webview.windows[0].create_file_dialog(webview.FOLDER_DIALOG)
            return res[0] if res else ""
        except Exception:
            return ""


# ---------------------------------------------------------------- browser mode (no pywebview)
def serve_browser(api, port=8765):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            name = "index.html" if self.path in ("/", "/index.html") else self.path.lstrip("/")
            f = (UI / name).resolve()
            if UI.resolve() not in f.parents or not f.exists():
                self.send_error(404); return
            body = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", {"html": "text/html", "js": "text/javascript", "css": "text/css", "svg": "image/svg+xml"}.get(f.suffix[1:], "application/octet-stream") + "; charset=utf-8")
            self.end_headers(); self.wfile.write(body)

        def do_POST(self):
            if self.headers.get("Origin") not in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
                self.send_error(403); return
            method = self.path.rsplit("/", 1)[-1]
            args = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"[]")
            fn = getattr(api, method, None)
            if method.startswith("_") or not callable(fn):
                self.send_error(404); return
            body = json.dumps(fn(*args)).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    url = f"http://127.0.0.1:{port}/"
    print(f"MOOSE Writer is at {url} (Ctrl+C to quit)")
    webbrowser.open(url)
    srv.serve_forever()


def main():
    api = Api()
    if "--browser" in sys.argv:
        return serve_browser(api)
    try:
        import webview
    except ImportError:
        print("pywebview is not installed, so opening MOOSE Writer in your browser instead.\n"
              "For the desktop window run the installer, or: pip install pywebview")
        return serve_browser(api)
    webview.create_window("MOOSE Writer", str(UI / "index.html"), js_api=api, width=1400, height=860, min_size=(760, 560))
    webview.start()
    for r in (api._run, api._filerun):
        if r:
            r.stop()


if __name__ == "__main__":
    main()
