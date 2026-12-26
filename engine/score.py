"""score.py NAME OUTPUTS.jsonl  -> results/NAME.scores.jsonl (pass/fail by --check-input)."""
import collections
import re
import sys
from concurrent.futures import ThreadPoolExecutor

from common import ROOT, check_input, read_jsonl, write_jsonl


def extract(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    fenced = re.findall(r"```[^\n]*\n(.*?)(?:```|\Z)", text, re.S)
    return (max(fenced, key=len) if fenced else text).strip() + "\n"


if __name__ == "__main__":
    name, path = sys.argv[1], sys.argv[2]
    test = {r["id"]: r for r in read_jsonl(ROOT / "data/pool.jsonl") if r["split"] == "test"}
    outs = {r["id"]: r for r in read_jsonl(path)}
    missing = set(test) - set(outs)
    assert not missing, f"{len(missing)} test prompts have no output"

    def one(i):
        ok, msg = check_input(extract(outs[i]["output"]), test[i]["exe"])
        return {"id": i, "pass": ok, "error": msg, "truncated": outs[i]["truncated"]}

    with ThreadPoolExecutor(12) as ex:
        rows = list(ex.map(one, sorted(test)))
    (ROOT / "results").mkdir(exist_ok=True)
    write_jsonl(ROOT / f"results/{name}.scores.jsonl", rows)
    n = sum(r["pass"] for r in rows)
    print(f"{name}: {n}/{len(rows)} pass, {sum(r['truncated'] for r in rows)} truncated")
    kinds = collections.Counter()
    for r in rows:
        if not r["pass"]:
            e = r["error"]
            kinds["syntax" if "syntax error" in e else "unused/unknown parameter" if "unused parameter" in e
                  else "unregistered object" if "not a registered" in e else "missing parameter" if "missing required" in e
                  else "other"] += 1
    print(dict(kinds))
