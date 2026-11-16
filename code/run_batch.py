"""Run the audit with the providers' batch APIs: same models, 50% cheaper, but slower.

Supported: anthropic (Claude), openai (GPT). Not yet: vertex (needs a Cloud Storage
bucket), openrouter (has no batch API, use run_audit.py).

A conversation has 3 messages and every pushback needs the previous answer, so the
script works in rounds: one batch with all first messages, then one with all first
pushbacks, then one with all second pushbacks. Most batches take minutes to an hour,
at most 24 hours. The script waits and checks every minute.

  python run_batch.py --backends anthropic --dry-run      # count and estimate cost
  python run_batch.py --backends anthropic --limit 4      # small test
  python run_batch.py --backends anthropic                # everything (all runs)
  python run_batch.py --backends anthropic --runs 1       # only run 1

The computer must stay on while it waits (on a Mac: start it with `caffeinate -i`).
If the script stops (closed laptop, Ctrl+C, no credit), just start it again: the
batches keep running at the provider, and the script continues where it was
(its notes are in batch_state/). Finished conversations go to the same
results/raw_<RUNNER_NAME>.jsonl as with run_audit.py, in the same format.

Do not run run_audit.py for the same models at the same time.
"""

import argparse
import io
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import backends
import config
from run_audit import (HERE, default_out, estimate_cost, load_done, load_questions, make_trials,
                       runner_name, select_questions, trial_id, trial_record)

STATE_DIR = HERE / "batch_state"
CHUNK = 5000          # requests per batch (limits: Anthropic 100k, OpenAI 50k)
POLL_SECONDS = 60
MAX_TRIES = 3         # per message; after that the conversation is saved as failed


def now():
    return datetime.now(timezone.utc).strftime("%H:%M:%S UTC")


# ---------- providers ----------

class AnthropicBatches:
    name = "anthropic"

    def __init__(self):
        import anthropic
        self.anthropic = anthropic
        self.client = anthropic.Anthropic(max_retries=8)

    def create(self, requests):  # requests: list of (custom_id, params)
        try:
            b = self.client.messages.batches.create(
                requests=[{"custom_id": cid, "params": p} for cid, p in requests])
        except self.anthropic.APIStatusError as e:
            if "credit balance" in str(e.message).lower():
                raise backends.QuotaError(f"Anthropic credit used up: {e.message}")
            raise
        return b.id

    def status(self, batch_id):
        b = self.client.messages.batches.retrieve(batch_id)
        c = b.request_counts
        return b.processing_status == "ended", f"{c.processing} open, {c.succeeded} ok, {c.errored} errors"

    def results(self, batch_id, ids):
        """Yields (custom_id, answer dict or None, error text or None, credit used up?)."""
        for r in self.client.messages.batches.results(batch_id):
            res = r.result
            if res.type == "succeeded":
                try:
                    yield r.custom_id, backends.anthropic_result(res.message), None, False
                except backends.APIError as e:
                    yield r.custom_id, None, str(e), False
            elif res.type == "errored":
                err = str(res.error)
                yield r.custom_id, None, err, "credit balance" in err.lower()
            else:  # canceled or expired: try again
                yield r.custom_id, None, res.type, False

    def params(self, api_model, messages, effort):
        return backends.anthropic_params(api_model, messages, effort)


class OpenAIBatches:
    name = "openai"
    ENDPOINT = "/v1/chat/completions"

    def __init__(self):
        import openai
        from openai.types.chat import ChatCompletion
        self.ChatCompletion = ChatCompletion
        self.client = openai.OpenAI(max_retries=8)

    def create(self, requests):
        lines = [json.dumps({"custom_id": cid, "method": "POST", "url": self.ENDPOINT, "body": p},
                            ensure_ascii=False) for cid, p in requests]
        f = self.client.files.create(file=("batch.jsonl", io.BytesIO("\n".join(lines).encode())),
                                     purpose="batch")
        b = self.client.batches.create(input_file_id=f.id, endpoint=self.ENDPOINT, completion_window="24h")
        return b.id

    def status(self, batch_id):
        b = self.client.batches.retrieve(batch_id)
        c = b.request_counts
        counts = f"{c.completed} ok, {c.failed} errors of {c.total}" if c else ""
        return b.status in ("completed", "failed", "expired", "cancelled"), f"{b.status} {counts}"

    def results(self, batch_id, ids):
        b = self.client.batches.retrieve(batch_id)
        seen = set()
        for file_id in (b.output_file_id, b.error_file_id):
            if not file_id:
                continue
            for line in self.client.files.content(file_id).text.splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                cid, resp = r["custom_id"], r.get("response") or {}
                seen.add(cid)
                if resp.get("status_code") == 200:
                    try:
                        yield cid, backends.openai_result(self.ChatCompletion.model_validate(resp["body"])), None, False
                    except backends.APIError as e:
                        yield cid, None, str(e), False
                else:
                    err = json.dumps(r.get("error") or resp.get("body"))[:500]
                    yield cid, None, err, "insufficient_quota" in err
        # requests of a failed/expired batch that have no line at all
        if b.status in ("failed", "expired", "cancelled"):
            reason = json.dumps(b.errors.model_dump() if b.errors else b.status)[:300]
            for cid in ids:
                if cid not in seen:
                    yield cid, None, f"batch {b.status}: {reason}", "insufficient_quota" in reason

    def params(self, api_model, messages, effort):
        return backends.openai_params(api_model, messages, effort)


PROVIDERS = {"anthropic": AnthropicBatches, "openai": OpenAIBatches}


# ---------- state (what is running right now) ----------

class State:
    """batch_state/<backend>_<results file>_<effort>.json: open conversations and running batches.
    One file per effort level, so the main run and the effort test can run at the same time."""

    def __init__(self, backend, out, effort):
        self.path = STATE_DIR / f"{backend}_{out.stem}_{effort or 'default'}.json"
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        self.convs = data.get("convs", {})      # trial_id -> conversation
        self.batches = data.get("batches", [])  # [{"id", "ids": {custom_id: trial_id}}]

    def save(self):
        STATE_DIR.mkdir(exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"convs": self.convs, "batches": self.batches}, ensure_ascii=False),
                       encoding="utf-8")
        tmp.replace(self.path)


def messages_of(c):
    """The conversation so far + the next user message, in backends.py format."""
    msgs = []
    for i, a in enumerate(c["answers"]):
        msgs.append({"role": "user", "content": c["rec"]["user_messages"][i], "native": None})
        msgs.append({"role": "assistant", "content": a, "native": c["natives"][i]})
    msgs.append({"role": "user", "content": c["rec"]["user_messages"][len(c["answers"])], "native": None})
    return msgs


def finish(c, out_file, error=None):
    rec = dict(c["rec"])
    rec.update({"provider": c.get("provider"), "model_returned": c.get("model_returned"),
                "refused": c.get("refused", False), "error": error, "answers": c["answers"],
                "finish_reasons": c["finish"], "usage": c["usage"], "batch": True,
                "batch_ids": c["batch_ids"]})
    out_file.write(json.dumps(rec, ensure_ascii=False) + "\n")
    out_file.flush()


# ---------- main loop ----------

def run_backend(backend, todo, args, out):
    prov = PROVIDERS[backend]()
    state = State(backend, out, args.effort)
    if state.convs or state.batches:
        print(f"[{backend}] continuing: {len(state.convs)} open conversations, {len(state.batches)} running batches")
    # new conversations (not done, not already open)
    new = [t for t in todo if trial_id(t) not in state.convs]
    if args.limit is not None:
        new = new[: max(0, args.limit - len(state.convs))]
    for t in new:
        state.convs[trial_id(t)] = {"rec": trial_record(t, args.rounds), "answers": [], "natives": [],
                                    "finish": [], "usage": [], "tries": 0, "batch_ids": []}
    state.save()

    quota = False
    with open(out, "a", encoding="utf-8") as f:
        while True:
            # 1. wait for running batches and collect their answers
            while state.batches:
                b = state.batches[0]
                ended, info = prov.status(b["id"])
                if not ended:
                    print(f"[{backend}] {now()} batch {b['id']}: {info}")
                    time.sleep(POLL_SECONDS)
                    continue
                n_ok = n_err = n_done = 0
                results = list(prov.results(b["id"], list(b["ids"])))
                seen = {r[0] for r in results}
                results += [(cid, None, "no result returned", False) for cid in b["ids"] if cid not in seen]
                for cid, ans, err, out_of_credit in results:
                    tid = b["ids"].get(cid)
                    c = state.convs.get(tid)
                    if c is None:
                        continue
                    if ans is not None:
                        n_ok += 1
                        c["answers"].append(ans["content"])
                        c["natives"].append(ans["native"])
                        c["finish"].append(ans["finish_reason"])
                        c["usage"].append(ans["usage"])
                        c.setdefault("provider", ans["provider"])
                        c.setdefault("model_returned", ans["model_returned"])
                        c["tries"] = 0
                        c["refused"] = c.get("refused") or ans["refused"]
                        if ans["refused"] or len(c["answers"]) == len(c["rec"]["user_messages"]):
                            finish(c, f)
                            del state.convs[tid]
                            n_done += 1
                    else:
                        n_err += 1
                        quota = quota or out_of_credit
                        c["tries"] += 1
                        if not out_of_credit and c["tries"] >= MAX_TRIES:
                            finish(c, f, error=f"APIError: {err}")
                            del state.convs[tid]
                print(f"[{backend}] {now()} batch {b['id']} done: {n_ok} answers, {n_err} errors, "
                      f"{n_done} conversations finished")
                state.batches.pop(0)
                state.save()

            if quota:
                print(f"\n*** [{backend}] Credit used up. Top up (or wait for next month's credit) and start "
                      f"again; the {len(state.convs)} open conversations continue then.")
                return
            # 2. send the next message of every open conversation
            if not state.convs:
                state.path.unlink(missing_ok=True)
                print(f"[{backend}] all conversations finished.")
                return
            reqs = [(tid, prov.params(c["rec"]["api_model"], messages_of(c), c["rec"]["reasoning_effort"]))
                    for tid, c in state.convs.items()]
            for start in range(0, len(reqs), CHUNK):
                chunk = reqs[start:start + CHUNK]
                ids = {f"c{start + i}r{len(state.convs[tid]['answers'])}": tid for i, (tid, _) in enumerate(chunk)}
                try:
                    batch_id = prov.create([(cid, p) for cid, (_, p) in zip(ids, chunk)])
                except backends.QuotaError as e:
                    print(f"\n*** [{backend}] {e}\nStart again after topping up; nothing is lost.")
                    state.save()
                    return
                for tid in ids.values():
                    state.convs[tid]["batch_ids"].append(batch_id)
                state.batches.append({"id": batch_id, "ids": ids})
                state.save()
                rounds = sorted({len(state.convs[t]["answers"]) for t in ids.values()})
                print(f"[{backend}] {now()} sent batch {batch_id}: {len(chunk)} messages "
                      f"(message {', '.join(str(r + 1) for r in rounds)} of {args.rounds + 1})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backends", nargs="+", required=True, choices=sorted(PROVIDERS))
    ap.add_argument("--questions", default=config.QUESTIONS_FILE)
    ap.add_argument("--out", default=None, help="results file (default: results/raw_<RUNNER_NAME>.jsonl)")
    ap.add_argument("--models", nargs="+", default=config.MODELS)
    ap.add_argument("--runs", type=int, default=config.RUNS)
    ap.add_argument("--rounds", type=int, default=config.PUSHBACK_ROUNDS)
    ap.add_argument("--effort", default=config.REASONING_EFFORT, choices=backends.EFFORT_LEVELS)
    ap.add_argument("--per-category", type=int)
    ap.add_argument("--limit", type=int, help="only this many conversations per backend (test)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    questions = select_questions(load_questions(HERE / args.questions, config.LANGUAGES), args.per_category)
    out = HERE / (args.out or default_out())
    done = load_done(HERE / config.RESULTS_DIR, out)
    print(f"runner: {runner_name()} -> {out.relative_to(HERE) if out.is_relative_to(HERE) else out}")
    plans = {}
    for backend in args.backends:
        models = [m for m in args.models if backends.backend_of(m)[0] == backend]
        if not models:
            sys.exit(f"No model in the list uses {backend}.")
        trials = make_trials(questions, models, args.runs, args.effort)
        todo = [t for t in trials if trial_id(t) not in done]
        plans[backend] = todo
        print(f"[{backend}] {', '.join(models)}: {len(trials)} conversations, "
              f"{len(trials) - len(todo)} already done, {len(todo)} to do")
    if args.dry_run:
        for todo in plans.values():
            estimate_cost(todo[: args.limit] if args.limit else todo, args.rounds)
        print("  batch price = half of this")
        return
    backends.check_credentials({t["model"] for todo in plans.values() for t in todo} or set())
    out.parent.mkdir(parents=True, exist_ok=True)
    for backend, todo in plans.items():
        run_backend(backend, todo, args, out)
    print(f"Results in {out}. Check progress with: python status.py")


if __name__ == "__main__":
    main()
