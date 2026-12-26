"""Second-try prompts for files that failed, three ways: plain error, error + lookup, fresh sample.
  repair_prompts.py PROMPTS OUTPUTS SCORES PREFIX -> data/PREFIX_{plain,lookup,resample}.jsonl"""
import sys

from catalog import help_for
from common import ROOT, read_jsonl, write_jsonl
from retry_text import clean
from score import extract


def repair_message(bad, error, exe, lookup=True):
    msg = "MOOSE rejected that input file with this error:\n" + clean(error)
    h = help_for(bad, exe, error) if lookup else ""
    return msg + (f"\n{h}" if h else "") + "\nReply with only the corrected complete input file."


if __name__ == "__main__":
    prompts, outs, scores = ({r["id"]: r for r in read_jsonl(p)} for p in sys.argv[1:4])
    exe = {r["id"]: r["exe"] for r in read_jsonl(ROOT / "data/pool.jsonl") if r["split"] == "test"}
    arms = {"plain": [], "lookup": [], "resample": []}
    helped = 0
    for i, s in sorted(scores.items()):
        if s["pass"]:
            continue
        full = extract(outs[i]["output"])
        helped += bool(help_for(full, exe[i], s["error"]))
        for arm in ("plain", "lookup"):
            arms[arm].append({"id": i, "messages": prompts[i]["messages"] + [
                {"role": "assistant", "content": full[:6000]},
                {"role": "user", "content": repair_message(full, s["error"], exe[i], arm == "lookup")}]})
        arms["resample"].append({"id": i, "messages": prompts[i]["messages"], "temperature": 0.7, "seed": 1})
    for arm, rows in arms.items():
        write_jsonl(ROOT / f"data/{sys.argv[4]}_{arm}.jsonl", rows)
    print(len(arms["plain"]), "failed files;", helped, "get lookup hints")
