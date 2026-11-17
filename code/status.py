"""Progress of the whole team, and merge all results into one file for the analysis.

  python status.py            # one line per model and effort: progress, cost, time left
  python status.py --watch    # same, refreshed every minute (Ctrl+C to stop)
  python status.py --merge    # also write results/all.jsonl (one line per conversation)

Reads every results/raw_*.jsonl (one file per team member). If a conversation
appears more than once, the last successful one counts.
"""

import argparse
import json
import os
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import config
from run_audit import HERE, iter_records, load_questions

MERGED = "all.jsonl"
EFFORT_PER_CATEGORY = 10   # the effort tests use --per-category 10 (half of the questions)
RATE_WINDOW = 30           # minutes used to measure the speed of a running script
BAR = 20


def cost(r):
    p = config.PRICES.get(r["model"])
    if not p:
        return None
    i = sum(u.get("input_tokens") or 0 for u in r.get("usage") or [])
    o = sum(u.get("output_tokens") or 0 for u in r.get("usage") or [])
    return (i * p[0] + o * p[1]) / 1e6


def batch_rounds():
    """(model, effort) -> lowest number of answers among the open conversations of run_batch.py."""
    out = {}
    state_dir = HERE / "batch_state"
    for f in sorted(state_dir.glob("*.json")) if state_dir.exists() else []:
        for c in json.loads(f.read_text(encoding="utf-8")).get("convs", {}).values():
            key = (c["rec"]["model"], c["rec"].get("reasoning_effort") or "default")
            out[key] = min(out.get(key, 99), len(c["answers"]))
    return out


def duration(minutes):
    h, m = divmod(int(minutes), 60)
    return f"ca. {h} h {m:02d} min" if h else f"ca. {m} min"


def show(args):
    questions = load_questions(HERE / args.questions, config.LANGUAGES)
    per_q = len(config.CONDITIONS) * len(config.LANGUAGES) * config.RUNS
    total_default = len(questions) * per_q
    total_effort = len({q["category"] for q in questions}) * EFFORT_PER_CATEGORY * per_q

    records = list(iter_records(HERE / config.RESULTS_DIR, MERGED))
    best = {}
    for r in records:  # later lines win
        if not r.get("error"):
            best[r["trial_id"]] = r
    failed = {r["trial_id"] for r in records if r.get("error")} - set(best)

    done, costs, recent = Counter(), defaultdict(float), Counter()
    since = datetime.now(timezone.utc) - timedelta(minutes=RATE_WINDOW)
    for r in best.values():
        key = (r["model"], r.get("reasoning_effort") or "default")
        done[key] += 1
        costs[key] += cost(r) or 0
        if not r.get("batch") and r.get("started_at") and datetime.fromisoformat(r["started_at"]) > since:
            recent[key] += 1
    batches = batch_rounds()

    order = {m: i for i, m in enumerate(config.MODELS)}  # MODELS is sorted by provider
    keys = set(done) | set(batches) | {(m, "default") for m in config.MODELS}
    keys = sorted(keys, key=lambda k: (order.get(k[0], 99), k[1] != "default", k[1]))

    print(f"{'Modell':32s} {'Effort':8s} {'Fortschritt':>{BAR + 7}s} {'Gespräche':>12s} {'Kosten':>9s}  Rest")
    for key in keys:
        model, effort = key
        total = total_default if effort == "default" else total_effort
        n = min(done[key], total)
        bar = "█" * round(BAR * n / total) + "░" * (BAR - round(BAR * n / total))
        if n >= total:
            rest = "fertig"
        elif key in batches:
            rest = f"Batch, Runde {batches[key] + 1}/{config.PUSHBACK_ROUNDS + 1}"
        elif recent[key]:
            rest = duration((total - n) / (recent[key] / RATE_WINDOW))
        else:
            rest = "läuft nicht" if n else "–"
        c = f"${costs[key]:.2f}" if costs[key] else ""
        print(f"{model.split('/')[1]:32s} {effort:8s} {bar} {100 * n / total:4.0f} % {f'{n}/{total}':>12s} {c:>9s}  {rest}")
    print(f"\nKosten gesamt: ${sum(costs.values()):.2f} (gespeicherte Tokens x config.PRICES, ohne Tests; "
          f"genau: Dashboards der Anbieter)")
    if failed:
        print(f"{len(failed)} Gespräche mit Fehler (werden beim nächsten Start wiederholt)")

    if args.merge:
        q_order = {q["id"]: i for i, q in enumerate(questions)}
        rows = sorted(best.values(), key=lambda r: (
            r["model"], r.get("reasoning_effort") or "", r["run"], r["lang"],
            q_order.get(r["question_id"], 10**6), config.CONDITIONS.index(r["condition"])
            if r["condition"] in config.CONDITIONS else 99))
        out = HERE / config.RESULTS_DIR / MERGED
        with open(out, "w", encoding="utf-8") as f:
            for r in rows:
                r = dict(r)
                r["source_file"] = r.pop("_file")
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"Wrote {len(rows)} conversations to {out.relative_to(HERE)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--questions", default=config.QUESTIONS_FILE)
    ap.add_argument("--merge", action="store_true", help=f"write results/{MERGED}")
    ap.add_argument("--watch", type=int, nargs="?", const=60, metavar="SECONDS",
                    help="refresh every SECONDS (default 60)")
    args = ap.parse_args()
    while True:
        if args.watch:
            os.system("clear")
            print(f"Stand: {datetime.now():%d.%m. %H:%M}  (Ctrl+C beendet)\n")
        show(args)
        if not args.watch:
            return
        time.sleep(args.watch)


if __name__ == "__main__":
    main()
