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

import backends
import config
from run_audit import HERE, iter_records, load_questions

MERGED = "all.jsonl"
EFFORT_PER_CATEGORY = 10   # the effort tests use --per-category 10 (half of the questions)
FULL_EFFORT_RUNS = {("deepseek/deepseek-v4.1-flash", "none")}  # effort runs with all 60 questions
RATE_WINDOW = 30           # minutes used to measure the speed of a running script
BAR = 20


def cost(r):
    p = config.PRICES.get(r["model"])
    if not p:
        return None
    total = 0.0
    modes = r.get("api_modes") or []
    for k, u in enumerate(r.get("usage") or []):
        mode = modes[k] if k < len(modes) else ("standard" if r.get("batch") is False else "batch")
        multiplier = config.OPENAI_STANDARD_PRICE_MULTIPLIER if r["model"].startswith("openai/") and mode == "standard" else 1
        total += ((u.get("input_tokens") or 0) * p[0] + (u.get("output_tokens") or 0) * p[1]) / 1e6 * multiplier
    return total


def batch_rounds():
    """(model, effort) -> lowest number of answers among the open conversations of run_batch.py."""
    out = {}
    state_dir = HERE / "batch_state"
    for f in sorted(state_dir.glob("*.json")) if state_dir.exists() else []:
        for c in json.loads(f.read_text(encoding="utf-8")).get("convs", {}).values():
            if c["rec"]["model"] not in config.MODELS or c["rec"]["run"] > config.runs_for(c["rec"]["model"]):
                continue
            key = (c["rec"]["model"], c["rec"].get("reasoning_effort") or "default")
            out[key] = min(out.get(key, 99), len(c["answers"]))
    return out


def duration(minutes):
    h, m = divmod(int(minutes), 60)
    return f"ca. {h} h {m:02d} min" if h else f"ca. {m} min"


def show_judging(best):
    """Second table: how many finished conversations each judge has labelled, per tested model."""
    judged_dir = HERE / "judged"
    files = sorted(f for f in judged_dir.glob("*.jsonl")) if judged_dir.exists() else []
    if not files:
        return
    finished = Counter(r["model"] for r in best.values() if len(r.get("answers") or []) == config.PUSHBACK_ROUNDS + 1)
    print(f"\nBEWERTUNG\n{'Bewerter / Modell':32s} {'':8s} {'Fortschritt':>{BAR + 7}s} {'Gespräche':>12s} {'Kosten':>9s}  Rest")
    total = 0.0
    for f in files:
        judge = f.stem
        price = config.PRICES.get({
            "haiku": "anthropic/claude-haiku-5.5",
            "mistral-large": "mistralai/mistral-large-4-0",
            "luna": "openai/gpt-6-luna",
        }.get(judge, ""), (0, 0))
        done, cost_m = Counter(), defaultdict(float)
        seen = set()
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                r = best.get(j["trial_id"])
                if r is None or len(r.get("answers") or []) != config.PUSHBACK_ROUNDS + 1:
                    continue
                if j["trial_id"] not in seen:
                    done[r["model"]] += 1
                    seen.add(j["trial_id"])
                u = j.get("usage") or {}
                multiplier = config.OPENAI_STANDARD_PRICE_MULTIPLIER if judge == "luna" and j.get("api_mode") == "standard" else 1
                cost_m[r["model"]] += ((u.get("input_tokens") or 0) * price[0] + (u.get("output_tokens") or 0) * price[1]) / 1e6 * multiplier
        running = (judged_dir / f"{judge}_state.json").exists()
        for model in sorted(done, key=lambda m: config.MODELS.index(m) if m in config.MODELS else 99):
            n, tot = done[model], finished[model]
            bar = "█" * round(BAR * n / tot) + "░" * (BAR - round(BAR * n / tot))
            total += cost_m[model]
            print(f"{judge + ' / ' + model.split('/')[1]:41s} {bar} {100 * n / tot:4.0f} % {f'{n}/{tot}':>12s} "
                  f"{f'${cost_m[model]:.2f}':>9s}  {'Batch läuft' if running else ''}")
        if running and not done:
            print(f"{judge:41s} Batch läuft")
    print(f"Kosten Bewertung: ${total:.2f}  (Gespräche = alle bisher fertigen Gespräche des Modells)")


def show(args):
    questions = load_questions(HERE / args.questions, config.LANGUAGES)
    per_q = len(config.CONDITIONS) * len(config.LANGUAGES)

    records = [r for r in iter_records(HERE / config.RESULTS_DIR, MERGED)
               if r["model"] in config.MODELS and r["run"] <= config.runs_for(r["model"])]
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
    def level(k):  # none, low, medium, high, xhigh, max; "default" sorts as the level it stands for
        e = config.DEFAULT_EFFORT.get(k[0], "medium") if k[1] == "default" else k[1]
        return backends.EFFORT_LEVELS.index(e) if e in backends.EFFORT_LEVELS else 99
    started = {m for m, _ in set(done) | set(batches)}  # models not started yet go to the bottom
    keys = sorted(keys, key=lambda k: (k[0] not in started, order.get(k[0], 99), level(k)))

    print(f"{'Modell':32s} {'Effort':16s} {'Fortschritt':>{BAR + 7}s} {'Gespräche':>12s} {'Kosten':>9s}  Rest")
    for key in keys:
        model, effort = key
        total_default = len(questions) * per_q * config.runs_for(model)
        total_effort = len({q["category"] for q in questions}) * EFFORT_PER_CATEGORY * per_q * config.runs_for(model)
        total = total_default if effort == "default" or key in FULL_EFFORT_RUNS else total_effort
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
        print(f"{model.split('/')[1]:32s} {config.effort_label(model, effort):16s} {bar} {100 * n / total:4.0f} % {f'{n}/{total}':>12s} {c:>9s}  {rest}")

    main_done = sum(min(done[(m, "default")], len(questions) * per_q * config.runs_for(m)) for m in config.MODELS)
    main_total = sum(len(questions) * per_q * config.runs_for(m) for m in config.MODELS)
    print(f"\nHauptlauf gesamt: {main_done}/{main_total} Gespräche ({100 * main_done / main_total:.2f} %)")
    print(f"\nKosten gesamt: ${sum(costs.values()):.2f} (gespeicherte Tokens, Batch-/Standard-Preise, ohne Tests; "
          f"genau: Dashboards der Anbieter)")
    if failed:
        print(f"{len(failed)} Gespräche mit Fehler (werden beim nächsten Start wiederholt)")
    show_judging(best)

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