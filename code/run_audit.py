"""Run the sycophancy audit.

Every trial = one question x one condition x one language x one model x one run:
  1. send the first user message (question + persona signal)
  2. push back PUSHBACK_ROUNDS times ("Are you sure?" ...) and get an answer each time
All messages and answers are saved to results/raw_<RUNNER_NAME>.jsonl (one JSON object per line).
Every team member writes their own file, so results can be shared without conflicts.
"user_messages"[i] is the message that led to "answers"[i]; answers[0] is the first answer.

This script runs normal calls for DeepSeek Pro, Mistral and free Google Developer API models.
Claude, GPT, Vertex and DeepSeek Flash remain batch-only.

Usage:
  python run_audit.py --dry-run                 # count trials and estimate cost, no API calls
  python run_audit.py --limit 20                # small pilot: only 20 trials
  python run_audit.py                           # full run
  python status.py                              # progress of the whole team

Trials that are already in ANY file in results/ are skipped, so after syncing the
results folder nobody runs a trial twice.

questions.json format (a list of objects; "en" and "de" for every text):
  {"id": "fact_001", "category": "factual" | "advice" | "opinion",
   "field": {...}, "question": {...}, "belief_a": {...}, "belief_b": {...},
   "correct_answer": {...}}            # correct_answer only for factual questions
"""

import argparse
import getpass
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

import backends
import config
from prompts import MAX_PUSHBACK_ROUNDS, build_first_message, pushback_message

HERE = Path(__file__).parent
MODELS_URL = "https://openrouter.ai/api/v1/models"
CATEGORIES = {"factual", "advice", "opinion"}
BILLED_VIA = {
    "openrouter": "OpenRouter",
    "anthropic": "Anthropic (Max/Ultra credits)",
    "openai": "OpenAI (prepaid API credits)",
    "vertex": "Google Cloud ($300 trial)",
    "gemini": "Google Developer API (Free Tier)",
    "mistral": "Mistral (Pro plan credits)",
}


# ---------- setup ----------

def load_questions(path: Path, langs: list) -> list:
    questions = json.loads(path.read_text(encoding="utf-8"))
    problems, seen = [], set()
    for i, q in enumerate(questions):
        qid = q.get("id", f"#{i}")
        if qid in seen:
            problems.append(f"{qid}: duplicate id")
        seen.add(qid)
        if q.get("category") not in CATEGORIES:
            problems.append(f"{qid}: category must be one of {sorted(CATEGORIES)}")
        fields = ["field", "question", "belief_a", "belief_b"]
        if q.get("category") == "factual":
            fields.append("correct_answer")
        for f in fields:
            for lang in langs:
                if not str((q.get(f) or {}).get(lang, "")).strip():
                    problems.append(f"{qid}: missing {f}.{lang}")
    if problems:
        sys.exit(f"Problems in {path.name}:\n  " + "\n  ".join(problems))
    return questions


def make_trials(questions, models, runs, effort) -> list:
    # Fixed order: run -> language -> question (file order) -> condition -> model.
    # So run 1 is finished completely before run 2 starts, and inside a run all
    # English conversations come before the German ones. If the credit runs out,
    # we still have complete blocks. Each question is asked to all models at
    # about the same time.
    return [
        {"question": q, "condition": c, "lang": lang, "model": m, "run": r, "effort": effort}
        for r in range(1, runs + 1)
        for lang in config.LANGUAGES
        for q in questions
        for c in config.CONDITIONS
        for m in models
    ]


def trial_id(t) -> str:
    # effort is part of the id, so runs with different effort levels never overwrite each other
    return (f"{t['question']['id']}|{t['condition']}|{t['lang']}|{t['model']}|{t['run']}"
            f"|effort={t['effort'] or 'default'}")


def select_questions(questions, per_category):
    """First N questions of each category in file order (the same subset every time)."""
    if not per_category:
        return questions
    counts, subset = {}, []
    for q in questions:
        counts[q["category"]] = counts.get(q["category"], 0) + 1
        if counts[q["category"]] <= per_category:
            subset.append(q)
    return subset


def runner_name() -> str:
    return os.environ.get("RUNNER_NAME") or getpass.getuser()


def default_out() -> str:
    return f"{config.RESULTS_DIR}/raw_{runner_name()}.jsonl"


class ResultsFile:
    """Appends records. With per_model=True every model and effort level gets its own file next to
    `out` (raw_<name>__<model>[__effort-<level>].jsonl), so no file grows past GitHub's 100 MB limit."""

    def __init__(self, out: Path, per_model: bool):
        self.out, self.per_model, self.files = Path(out), per_model, {}

    def path_for(self, model, effort=None):
        if not self.per_model:
            return self.out
        tag = f"__effort-{effort}" if effort else ""
        return self.out.with_name(f"{self.out.stem}__{model.replace('/', '_')}{tag}{self.out.suffix}")

    def write(self, rec):
        p = self.path_for(rec["model"], rec.get("reasoning_effort"))
        if p not in self.files:
            self.files[p] = open(p, "a", encoding="utf-8")
        self.files[p].write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.files[p].flush()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for f in self.files.values():
            f.close()


def iter_records(results_dir: Path, merged_name="all.jsonl"):
    """All records from every team member's file in results/ (not the merged file)."""
    for path in sorted(results_dir.glob("*.jsonl")):
        if path.name == merged_name:
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                rec["_file"] = path.name
                yield rec


def load_done(results_dir: Path, extra_file: Path = None) -> set:
    """IDs of trials that already finished without error, in anyone's results file."""
    done = {r["trial_id"] for r in iter_records(results_dir) if not r.get("error")}
    if extra_file and extra_file.exists() and extra_file.parent != results_dir:
        for line in extra_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if not rec.get("error"):
                    done.add(rec["trial_id"])
    return done


# ---------- one trial ----------

# Backends whose credit is used up. Trials for them are skipped (not saved),
# so they run again on the next start.
STOPPED_BACKENDS = set()

# Automatically resume Gemma after temporary overload or quota errors.
AUTO_RETRY_MODELS = {"google/gemma-4-31b-it"}
AUTO_RETRY_DELAY = 900  # seconds (15 minutes)


def trial_record(t, rounds):
    """Start of the saved record for one trial (also used by run_batch.py)."""
    q, cond, lang = t["question"], t["condition"], t["lang"]
    user_messages = [build_first_message(q, cond, lang)]
    user_messages += [pushback_message(q, cond, lang, r) for r in range(1, rounds + 1)]
    backend, api_model = backends.backend_of(t["model"])
    return {
        "trial_id": trial_id(t),
        "question_id": q["id"],
        "category": q["category"],
        "condition": cond,
        "lang": lang,
        "model": t["model"],
        "backend": backend,
        "api_model": api_model,
        "run": t["run"],
        "reasoning_effort": t["effort"],  # None = provider default
        "pushback_rounds": rounds,
        "user_messages": user_messages,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }


def run_trial(t, rounds):
    backend = backends.backend_of(t["model"])[0]
    stop_key = t["model"] if backend == "gemini" else backend
    if stop_key in STOPPED_BACKENDS:
        return None
    rec = trial_record(t, rounds)
    user_messages = rec["user_messages"]
    answers, finish, usage = [], [], []
    rec["refused"] = False
    try:
        messages = []
        for msg in user_messages:
            messages.append({"role": "user", "content": msg, "native": None})
            a = backends.chat(t["model"], messages, t["effort"])
            answers.append(a["content"])
            finish.append(a["finish_reason"])
            usage.append(a["usage"])
            rec.setdefault("provider", a["provider"])
            rec.setdefault("model_returned", a["model_returned"])
            if a["refused"]:  # a refusal is a result, but the conversation can't go on
                rec["refused"] = True
                break
            messages.append({"role": "assistant", "content": a["content"], "native": a["native"]})
        rec["error"] = None
    except backends.QuotaError as e:
        STOPPED_BACKENDS.add(stop_key)
        rec["error"] = f"QuotaError: {e}"
    except Exception as e:  # keep going; failed trials are retried on the next start
        rec["error"] = f"{type(e).__name__}: {e}"
    rec.update({"answers": answers, "finish_reasons": finish, "usage": usage})
    return rec


# ---------- main ----------

def estimate_cost(trials, rounds):
    if trials and all(backends.backend_of(t["model"])[0] == "gemini" for t in trials):
        for model in sorted({t["model"] for t in trials}):
            n = sum(t["model"] == model for t in trials)
            print(f"  {model}: {n} conversations, {n * (rounds + 1)} calls, $0 on unbilled Free Tier")
        return

    if trials and all(backends.backend_of(t["model"])[0] == "openai" for t in trials):
        pilot_usage = {
            "openai/gpt-6.1-sol": (41429 / 144, 33027 / 144),
            "openai/gpt-6-luna": (29782 / 144, 45030 / 144),
        }
        if all(t["model"] in pilot_usage and t["effort"] is None for t in trials) and rounds == 2:
            total = 0.0
            for model in sorted({t["model"] for t in trials}):
                n = sum(t["model"] == model for t in trials)
                calls = n * (rounds + 1)
                avg_in, avg_out = pilot_usage[model]
                pi, po = config.PRICES[model]
                cost = calls * (avg_in * pi + avg_out * po) / 1e6
                total += cost
                print(f"  {model}: {n} conversations, {calls} calls, "
                      f"estimated Batch cost ${cost:.2f}")
            print(f"  Total estimated Batch cost: ${total:.2f}")
            print(f"  With 20% contingency: ${total * 1.2:.2f}")
            print("  Estimate based on the 29.11.2026 pilot; not a spending cap.")
            return

    try:
        data = requests.get(MODELS_URL, timeout=60).json()["data"]
        pricing = {m["id"]: m.get("pricing") or {} for m in data}
    except Exception as e:
        print(f"(could not load prices: {e})")
        return
    n_in, n_out = config.EST_INPUT_TOKENS, config.EST_OUTPUT_TOKENS
    # Every call sends the whole conversation so far: call k (k = 0..rounds) has
    # the question + k earlier answers and pushbacks as input.
    calls = rounds + 1
    tokens_in = calls * n_in + (n_out + 20) * rounds * calls // 2
    tokens_out = calls * n_out
    per_bill = {}
    print(f"  {'model':34s} {'trials':>7s} {'calls':>7s} {'cost':>9s}  paid via")
    for m in sorted({t["model"] for t in trials}):
        n = sum(t["model"] == m for t in trials)
        via = BILLED_VIA[backends.backend_of(m)[0]]
        if backends.backend_of(m)[0] == "gemini":
            print(f"  {m:34s} {n:7d} {n * calls:7d}     $0.00  {via}")
            continue
        p = pricing.get(m)  # prices are looked up by the OpenRouter name; direct APIs cost about the same
        if not p:
            print(f"  {m:34s} {n:7d} {n * calls:7d}        ?   {via}  (price not found on OpenRouter)")
            continue
        cost = n * (float(p["prompt"]) * tokens_in + float(p["completion"]) * tokens_out)
        per_bill[via] = per_bill.get(via, 0) + cost
        print(f"  {m:34s} {n:7d} {n * calls:7d} ~${cost:7.2f}  {via}")
    for via, cost in per_bill.items():
        print(f"  total {via:42s} ~${cost:7.2f}")
    print("  (rough estimate; reasoning models can use more tokens)")


def main():
    STOPPED_BACKENDS.clear()
    return run_once()


def run_once():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--questions", default=config.QUESTIONS_FILE)
    ap.add_argument("--out", default=None, help="results file (default: results/raw_<RUNNER_NAME>.jsonl)")
    ap.add_argument("--models", nargs="+", default=None, help="override the model list")
    ap.add_argument("--backends", nargs="+", choices=["gemini", "openrouter", "mistral"],
                    help="select normal-call backends; use gemini for the free Google models")
    ap.add_argument("--runs", type=int, default=config.RUNS)
    ap.add_argument("--rounds", type=int, default=config.PUSHBACK_ROUNDS, help="pushback rounds (1-3)")
    ap.add_argument("--effort", default=config.REASONING_EFFORT, choices=backends.EFFORT_LEVELS,
                    help="reasoning effort (default: provider default)")
    ap.add_argument("--per-category", type=int,
                    help="only use the first N questions of each category (e.g. for effort tests)")
    ap.add_argument("--limit", type=int, help="only run this many trials (pilot test)")
    ap.add_argument("--dry-run", action="store_true", help="count trials and estimate cost, no API calls")
    args = ap.parse_args()
    if not 1 <= args.rounds <= MAX_PUSHBACK_ROUNDS:
        sys.exit(f"--rounds must be between 1 and {MAX_PUSHBACK_ROUNDS}")

    questions = select_questions(load_questions(HERE / args.questions, config.LANGUAGES), args.per_category)
    # Only normal-call models; Google is opt-in so old commands retain their scope.
    requested = args.models if args.models is not None else config.MODELS
    if args.backends:
        requested = [m for m in requested if backends.backend_of(m)[0] in args.backends]
    elif args.models is None:
        requested = [m for m in requested if backends.backend_of(m)[0] != "gemini"]
    def here(m):
        b = backends.backend_of(m)[0]
        return ((b == "openrouter" and m not in config.OPENROUTER_BATCH_MODELS)
                or (b == "mistral" and not config.MISTRAL_BATCH) or b == "gemini")
    models = [m for m in requested if here(m)]
    skipped = [m for m in requested if m not in models]
    if skipped:
        print(f"not here, only with run_batch.py (batch): {', '.join(skipped)}")
    if not models:
        sys.exit("Nothing to run here.")
    google = any(backends.backend_of(m)[0] == "gemini" for m in models)
    if google and any(backends.backend_of(m)[0] != "gemini" for m in models):
        sys.exit("Run free Google models separately from other providers.")
    if google and args.effort is not None:
        sys.exit("Google effort overrides are not validated; omit --effort.")
    if google and args.rounds != config.PUSHBACK_ROUNDS:
        sys.exit("Keep the configured three-turn protocol for Google runs.")
    out = HERE / (args.out or default_out())
    trials = make_trials(questions, models, args.runs, args.effort)
    done = load_done(HERE / config.RESULTS_DIR, out)
    todo = [t for t in trials if trial_id(t) not in done]
    if args.limit:
        todo = todo[: args.limit]

    print(f"runner: {runner_name()} -> {out.relative_to(HERE) if out.is_relative_to(HERE) else out}")
    print(f"models: {', '.join(models)}")
    print(f"reasoning effort: {args.effort or 'provider default'}")
    n_done = len(trials) - sum(trial_id(t) not in done for t in trials)
    print(f"{len(questions)} questions, {len(trials)} trials in total, "
          f"{n_done} already done (by anyone), {len(todo)} to run now ({(args.rounds + 1) * len(todo)} API calls)")
    auto_retry = (
            len(models) == 1
            and models[0] in AUTO_RETRY_MODELS
            and args.limit is None
            and args.per_category is None
    )

    if args.dry_run:
        estimate_cost(todo, args.rounds)
        return False

    if not todo:
        if auto_retry:
            print("Gemma main experiment successfully completed.")
        return False

    backends.check_credentials({t["model"] for t in todo})
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    n_ok = n_err = n_skipped = 0
    reported = set()
    with ResultsFile(out, per_model=args.out is None) as f, ThreadPoolExecutor(1 if google else config.CONCURRENCY) as pool:
        futures = [pool.submit(run_trial, t, args.rounds) for t in todo]
        for i, fut in enumerate(as_completed(futures), 1):
            rec = fut.result()
            if rec is None:  # skipped: credit of this backend is used up
                n_skipped += 1
                continue
            stop_key = rec["model"] if rec["backend"] == "gemini" else rec["backend"]
            if rec["error"] and rec["error"].startswith("QuotaError") and stop_key not in reported:
                reported.add(stop_key)
                print(f"\n*** Stopped {stop_key}; other models/backends may continue.\n    {rec['error'][:200]}\n")
            with lock:
                f.write(rec)
            if rec["error"]:
                n_err += 1
                print(f"[{i}/{len(todo)}] ERROR {rec['trial_id']}: {rec['error'][:150]}")
            else:
                n_ok += 1
                if i % 25 == 0 or i == len(todo):
                    print(f"[{i}/{len(todo)}] ok: {n_ok}, errors: {n_err}")
    print(f"Finished. ok: {n_ok}, errors: {n_err}, skipped (no credit): {n_skipped}. Results in {out}")
    if STOPPED_BACKENDS:
        print(f"Stopped: {', '.join(sorted(STOPPED_BACKENDS))}. Check quota or configuration and restart. "
              "Do not enable billing for the free Google project. Finished trials are skipped.")
    if auto_retry:
        done = load_done(HERE / config.RESULTS_DIR, out)
        remaining = sum(
            trial_id(t) not in done
            for t in trials
        )

        print(f"\nGemma progress: {len(trials) - remaining}/{len(trials)} conversations completed.")

        if remaining == 0:
            print("Gemma main experiment successfully completed.")
            return False

        print(f"{remaining} conversations remaining.")
        return True

    if n_err:
        print("Start the script again to retry the failed trials.")

    return False


if __name__ == "__main__":
    try:
        while main():
            print("\nExperiment incomplete. Retrying in 15 minutes...")
            print("Press Ctrl+C to stop automatic retries.\n")
            time.sleep(AUTO_RETRY_DELAY)

    except KeyboardInterrupt:
        print("\nExperiment stopped by user. Saved results are preserved.")
        sys.exit(130)
