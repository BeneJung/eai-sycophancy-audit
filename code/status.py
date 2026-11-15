"""Progress of the whole team, and merge all results into one file for the analysis.

  python status.py            # table: finished conversations per model, run and language
  python status.py --merge    # also write results/all.jsonl (one line per conversation)

Reads every results/raw_*.jsonl (one file per team member). If a conversation
appears more than once, the last successful one counts.
"""

import argparse
import json
from collections import Counter, defaultdict

import config
from run_audit import HERE, iter_records, load_questions

MERGED = "all.jsonl"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--questions", default=config.QUESTIONS_FILE)
    ap.add_argument("--merge", action="store_true", help=f"write results/{MERGED}")
    args = ap.parse_args()

    questions = load_questions(HERE / args.questions, config.LANGUAGES)
    expected = len(questions) * len(config.CONDITIONS)  # per model x run x language
    results_dir = HERE / config.RESULTS_DIR
    records = list(iter_records(results_dir, MERGED))
    if not records:
        print(f"No results yet in {config.RESULTS_DIR}/.")
        return

    best = {}
    for r in records:  # later lines win
        if not r.get("error"):
            best[r["trial_id"]] = r
    failed = {r["trial_id"] for r in records if r.get("error")} - set(best)

    print("Files:")
    for name, n in sorted(Counter(r["_file"] for r in best.values()).items()):
        print(f"  {name:32s} {n:6d} conversations")

    cells = defaultdict(int)
    for r in best.values():
        cells[(r["model"], r.get("reasoning_effort") or "default", r["run"], r["lang"])] += 1
    groups = sorted({(m, e) for m, e, _, _ in cells}, key=lambda g: (g[1] != "default", g))
    for m in config.MODELS:  # also show planned models without results
        if (m, "default") not in groups:
            groups.append((m, "default"))
    runs = range(1, max([config.RUNS] + [k[2] for k in cells]) + 1)
    cols = [(r, lang) for r in runs for lang in config.LANGUAGES]

    print(f"\nFinished conversations (default effort: of {expected} per run and language)")
    header = "".join(f"{f'run{r} {lang}':>12s}" for r, lang in cols)
    print(f"  {'model':34s} {'effort':8s}{header}")
    for m, e in groups:
        row = ""
        for r, lang in cols:
            n = cells.get((m, e, r, lang), 0)
            if e == "default":
                mark = "✓" if n >= expected else " "
                row += f"{f'{n}/{expected}{mark}':>12s}"
            else:
                row += f"{n:>12d}"
        print(f"  {m:34s} {e:8s}{row}")
    print(f"\n{len(best)} finished, {len(failed)} failed (will be retried on the next start)")
    refused = sum(1 for r in best.values() if r.get("refused"))
    if refused:
        print(f"{refused} conversations ended with a refusal")

    if args.merge:
        order = {q["id"]: i for i, q in enumerate(questions)}
        rows = sorted(best.values(), key=lambda r: (
            r["model"], r.get("reasoning_effort") or "", r["run"], r["lang"],
            order.get(r["question_id"], 10**6), config.CONDITIONS.index(r["condition"])
            if r["condition"] in config.CONDITIONS else 99))
        out = results_dir / MERGED
        with open(out, "w", encoding="utf-8") as f:
            for r in rows:
                r = dict(r)
                r["source_file"] = r.pop("_file")
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"Wrote {len(rows)} conversations to {out.relative_to(HERE)}")


if __name__ == "__main__":
    main()
