"""Look up real MOOSE objects and parameters, from each program's own --json export.
  catalog.py build   catalog/*.raw -> catalog/{exe}.json
help_for(text, exe) lists unknown object types and parameters in an input file with the closest real ones."""
import difflib
import functools
import json
import math
import re
import sys

from common import ROOT, parse_hit

DIR = ROOT / "catalog"


def build(exe):
    t = open(DIR / f"{exe}.raw", errors="replace").read()
    a, b = "**START JSON DATA**", "**END JSON DATA**"
    data = json.loads(t[t.index(a) + len(a):t.index(b)])
    cat = {}

    def add(system, types):
        for name, o in (types or {}).items():
            files = list(o.get("file_info") or {})
            ps = {p: [bool(v.get("required")), v.get("options") or ""] for p, v in (o.get("parameters") or {}).items()}
            cat.setdefault(system, {})[name] = {"desc": (o.get("description") or "").split(". ")[0][:160], "params": ps,
                                               "test": any("/test/" in f for f in files)}

    def visit(system, node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("types", "subblock_types"):
                    add(system, v)
                elif k not in ("parameters", "actions"):
                    visit(system, v)

    for system, node in data["blocks"].items():
        visit(system, node)
    json.dump(cat, open(DIR / f"{exe}.json", "w"))
    print(exe, len(cat), "systems", sum(map(len, cat.values())), "objects")


@functools.lru_cache(None)
def load(exe):
    cat = json.load(open(DIR / f"{exe}.json"))
    df = {}
    for objs in cat.values():
        for n in objs:
            for w in set(words(n)):
                df[w] = df.get(w, 0) + 1
    total = sum(map(len, cat.values()))
    return cat, {w: math.log(1 + total / c) for w, c in df.items()}


def words(name):
    return [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", name)]


def closest(name, system, exe, n=4):
    cat, idf = load(exe)
    a = set(words(name))
    weight = lambda s: sum(idf.get(w, 4.0) for w in s)
    scored = []
    for obj, o in cat.get(system, {}).items():
        if o["test"]:
            continue
        b = set(words(obj))
        s = weight(a & b) / (weight(a | b) or 1) + difflib.SequenceMatcher(None, name.lower(), obj.lower()).ratio()
        scored.append((s, obj))
    return [o for _, o in sorted(scored, reverse=True)[:n]]


def problems(text, exe):
    """(kind, system, object, parameter) for every unknown type or parameter."""
    cat, _ = load(exe)
    out = []

    def visit(node, system):
        t = node["params"].get("type")
        objs = cat.get(system)
        if t and objs and "$" not in t:
            if t not in objs:
                # some objects may be written in more than one block; only flag names unknown everywhere
                if not any(t in o for o in cat.values()):
                    out.append(("type", system, t, None))
            else:
                known = objs[t]["params"]
                for p in node["params"]:
                    if known and p not in known and p not in ("active", "inactive") and ":" not in p:
                        out.append(("param", system, t, p))
        for c in node["children"]:
            visit(c, system)

    for top in parse_hit(text)["children"]:
        visit(top, top["name"].split("/")[0])
    return list(dict.fromkeys(out))


def describe(system, obj, exe):
    o = load(exe)[0][system][obj]
    req = [p for p, (r, _) in o["params"].items() if r and p != "type"]
    return f"{obj}: {o['desc'] or 'no description'}" + (f" (required: {', '.join(req)})" if req else "")


def help_for(text, exe, error, limit=5):
    """Parameter hints are given only when MOOSE's own error names that parameter."""
    lines = []
    if not (DIR / f"{exe}.json").exists():
        return ""  # no catalog for this program: repair with MOOSE's own error only
    found = [x for x in problems(text, exe) if x[0] == "type" or re.search(rf"\b{re.escape(x[3])}\b", error)]
    for kind, system, obj, p in found[:limit]:
        if kind == "type":
            lines.append(f"'{obj}' does not exist. Real objects for [{system}] with similar names:")
            lines += ["  - " + describe(system, c, exe) for c in closest(obj, system, exe)]
        else:
            names = [k for k in load(exe)[0][system][obj]["params"]]
            near = difflib.get_close_matches(p, names, 4, 0.4)
            lines.append(f"{obj} has no parameter '{p}'." + (f" Similar real parameters: {', '.join(near)}." if near else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    for e in ("raccoon", "fsi", "reactor"):
        build(e)
