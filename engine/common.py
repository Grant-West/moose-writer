"""Shared helpers. MOOSE_DIR and raccoon are only ever read."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HOME = Path.home()
RACCOON = HOME / "projects/raccoon"
MOOSE = RACCOON / "moose"
ROOT = Path(os.environ.get("MOOSE_FT_ROOT", HOME / "moose-ft"))
EXES = {
    "raccoon": RACCOON / "raccoon-opt",
    "fsi": MOOSE / "modules/fsi/fsi-opt",
    "reactor": MOOSE / "modules/reactor/reactor-opt",
}

# Parsed materials are compiled at run time; without this environment's mpicxx they fail with "JITCompile() failed".
_moose_bin = HOME / "miniforge/envs/moose/bin"
if _moose_bin.is_dir():
    os.environ["PATH"] = f"{_moose_bin}:{os.environ.get('PATH', '')}"

TOKEN = re.compile(
    r"""(?P<comment>\#[^\n]*)|(?P<close>\[\s*(?:\.\./)?\s*\])|(?P<open>\[[^\]\n]*\])
      |(?P<kv>(?P<key>[^\s=\[\]\#'"]+)\s*:?=\s*(?P<val>'(?:[^'\\]|\\.)*'(?:\s*'(?:[^'\\]|\\.)*')*
      |"(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*|[^\s\[\]\#]+))""",
    re.X,
)


def parse_hit(text):
    """Small HIT reader: returns {'name', 'params', 'children'}."""
    root = {"name": "", "params": {}, "children": []}
    stack = [root]
    for m in TOKEN.finditer(text):
        if m.group("close"):
            if len(stack) > 1:
                stack.pop()
        elif m.group("open"):
            node = {"name": m.group("open")[1:-1].strip().lstrip("./"), "params": {}, "children": []}
            stack[-1]["children"].append(node)
            stack.append(node)
        elif m.group("kv"):
            v = m.group("val")
            if v[0] in "'\"":
                v = "".join(re.findall(r"""'((?:[^'\\]|\\.)*)'""" if v[0] == "'" else r'''"((?:[^"\\]|\\.)*)"''', v))
            stack[-1]["params"][m.group("key")] = " ".join(v.split())
    return root


def walk(node):
    yield node
    for c in node["children"]:
        yield from walk(c)


def file_refs(text, directory):
    """Relative paths named in the input that exist next to it."""
    refs = set()
    for node in walk(parse_hit(text)):
        for v in node["params"].values():
            for tok in v.split():
                if ("." in tok or "/" in tok) and len(tok) < 200 and not tok.startswith("/"):
                    try:
                        if (directory / tok).is_file():
                            refs.add(tok)
                    except OSError:
                        pass
    return refs


def check_input(text, exe_key, src_dir=None, timeout=90):
    """Run --check-input on a copy inside a throwaway directory. Returns (ok, message)."""
    base = Path(os.environ.get("MOOSE_FT_TMP", ROOT / "tmp"))
    base.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=base))
    try:
        work = tmp / "a/b/c/d/e/f"
        work.mkdir(parents=True)
        if src_dir:
            for ref in file_refs(text, src_dir):
                dest = Path(os.path.normpath(work / ref))
                if tmp in dest.parents:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(src_dir / ref, dest)
        (work / "input.i").write_text(text)
        try:
            p = subprocess.run(
                [str(EXES[exe_key]), "-i", "input.i", "--check-input", "--allow-test-objects", "--no-color"],
                cwd=work, capture_output=True, text=True, errors="replace", timeout=timeout,
                env={**os.environ, "OMP_NUM_THREADS": "1"},
            )
        except subprocess.TimeoutExpired:
            return False, "timeout"
        out = p.stdout + p.stderr
        ok = p.returncode == 0 and "Syntax OK" in out
        i = out.find("*** ERROR ***")
        return ok, "" if ok else out[i if i >= 0 else -600:][:600]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f]


def write_jsonl(path, rows):
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
