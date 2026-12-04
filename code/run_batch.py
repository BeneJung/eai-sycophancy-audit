"""Run the audit with the providers' batch APIs: same models, 50% cheaper, but slower.

Supported: anthropic (Claude), openai (GPT), openrouter (only the models in
config.OPENROUTER_BATCH_MODELS: DeepSeek Flash; the other OpenRouter models
have no batch variant, run them with run_audit.py), vertex (Gemini; goes through a Cloud
Storage bucket that the script creates once, see config.VERTEX_BATCH_BUCKET).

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


"""

import argparse
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import backends
import config
from run_audit import (HERE, ResultsFile, default_out, estimate_cost, load_done, load_questions, make_trials,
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


class OpenRouterBatches:
    """Only for config.OPENROUTER_BATCH_MODELS, pinned to the same host as normal calls."""
    name = "openrouter"
    URL = "https://openrouter.ai/api/v1/batches"
    FINAL = {"completed", "failed", "expired", "cancelled"}

    def __init__(self):
        import os
        import requests
        self.requests = requests
        self.headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
                        "X-Title": "EAI sycophancy audit"}
        self.misses = {}  # batch id -> how often it was not found yet

    def _call(self, method, url, **kw):
        for attempt in range(8):
            try:
                r = self.requests.request(method, url, headers=self.headers, timeout=300, **kw)
            except self.requests.RequestException as e:
                err = f"network error: {e}"
            else:
                if r.status_code == 402:
                    raise backends.QuotaError(f"OpenRouter credit too low for this batch: {r.text[:300]}")
                if r.status_code not in (408, 429) and r.status_code < 500:
                    if r.status_code >= 400:
                        raise backends.APIError(f"http {r.status_code}: {r.text[:500]}")
                    return r.json()
                err = f"http {r.status_code}: {r.text[:200]}"
            time.sleep(min(120, 10 * 2 ** attempt))
        raise backends.APIError(f"gave up: {err}")

    def create(self, requests):
        model = requests[0][1]["model"]
        assert all(p["model"] == model for _, p in requests), "one model per batch"
        host = config.OPENROUTER_PROVIDERS[model].split("/")[0]
        # endpoint, model and provider must come before requests (OpenRouter reads it as a stream)
        body = {"endpoint": "/v1/chat/completions", "model": model,
                "provider": {"only": [host], "allow_fallbacks": False},
                "requests": [{"custom_id": cid, "body": {k: v for k, v in p.items() if k != "model"}}
                             for cid, p in requests]}
        return self._call("POST", self.URL, json=body)["id"]

    def status(self, batch_id):
        try:
            b = self._call("GET", f"{self.URL}/{batch_id}")
        except backends.APIError as e:
            # a new batch can return 404 for a while before it shows up
            if "http 404" not in str(e):
                raise
            self.misses[batch_id] = self.misses.get(batch_id, 0) + 1
            if self.misses[batch_id] > 30:
                raise
            return False, "not visible yet (404), waiting"
        c = b.get("request_counts") or {}
        ended = b["status"] in self.FINAL and (b["status"] != "completed" or b.get("results") is not None)
        return ended, f"{b['status']} on {b.get('provider')}: {c.get('completed', 0)} ok, " \
                      f"{c.get('failed', 0)} errors of {c.get('total', '?')}"

    def results(self, batch_id, ids):
        b = self._call("GET", f"{self.URL}/{batch_id}")
        if b["status"] != "completed":
            msg = f"batch {b['status']}: {(b.get('error') or {}).get('message', '')}"[:300]
            for cid in ids:
                yield cid, None, msg, False
            return
        for r in b.get("results") or []:
            cid, resp = r["custom_id"], r.get("response") or {}
            if r.get("error") or resp.get("status_code") != 200:
                yield cid, None, json.dumps(r.get("error") or resp)[:500], False
                continue
            try:
                ans = backends.openrouter_result(resp["body"], provider=b.get("provider"))
            except backends.APIError as e:
                yield cid, None, str(e), False
                continue
            if ans is None:
                yield cid, None, "empty answer", False
            else:
                yield cid, ans, None, False

    def params(self, api_model, messages, effort):
        return backends.openrouter_params(api_model, messages, effort)


class VertexBatches:
    """Gemini batch prediction on Vertex AI. Input and output go through a Cloud Storage bucket
    (config.VERTEX_BATCH_BUCKET, created automatically if it does not exist)."""
    name = "vertex"
    FINAL = {"JOB_STATE_SUCCEEDED", "JOB_STATE_FAILED", "JOB_STATE_CANCELLED", "JOB_STATE_EXPIRED",
             "JOB_STATE_PARTIALLY_SUCCEEDED", "JOB_STATE_PAUSED"}
    GCS = "https://storage.googleapis.com/storage/v1/b"
    UPLOAD = "https://storage.googleapis.com/upload/storage/v1/b"

    def __init__(self):
        import os
        import uuid

        import google.auth
        from google.auth.transport.requests import AuthorizedSession
        from google.genai import types
        self.uuid, self.types = uuid, types
        self.client = backends.vertex_client()
        creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        self.http = AuthorizedSession(creds)
        self.project = config.VERTEX_PROJECT or os.environ["GOOGLE_CLOUD_PROJECT"]
        self.bucket = config.VERTEX_BATCH_BUCKET or f"{self.project}-sycophancy-batch"
        self._ensure_bucket()

    def _check(self, r):
        if r.status_code == 403 and "billing" in r.text.lower():
            raise backends.QuotaError(f"Google Cloud billing/credit problem: {r.text[:300]}")
        if r.status_code >= 400:
            raise backends.APIError(f"Cloud Storage http {r.status_code}: {r.text[:300]}")
        return r

    def _ensure_bucket(self):
        if self.http.get(f"{self.GCS}/{self.bucket}").status_code == 200:
            return
        self._check(self.http.post(f"{self.GCS}?project={self.project}",
                                   json={"name": self.bucket, "location": config.VERTEX_BATCH_BUCKET_LOCATION}))
        print(f"[vertex] created bucket gs://{self.bucket}")

    def create(self, requests):
        from google.genai import errors
        model = requests[0][1]["model"]
        tag = self.uuid.uuid4().hex[:12]
        # the id goes into the request labels: Vertex copies the request into the output line
        lines = [json.dumps({"key": cid, "request": {**p["body"], "labels": {"cid": cid}}}, ensure_ascii=False)
                 for cid, p in requests]
        name = f"in/{tag}.jsonl"
        self._check(self.http.post(f"{self.UPLOAD}/{self.bucket}/o", params={"uploadType": "media", "name": name},
                                   data="\n".join(lines).encode(), headers={"Content-Type": "application/jsonl"}))
        try:
            job = self.client.batches.create(model=model, src=f"gs://{self.bucket}/{name}",
                                             config=self.types.CreateBatchJobConfig(
                                                 dest=f"gs://{self.bucket}/out/{tag}"))
        except errors.APIError as e:
            if e.code == 403 and "billing" in str(e.message).lower():
                raise backends.QuotaError(f"Google Cloud billing/credit problem: {e.message}")
            raise
        return job.name

    def status(self, batch_id):
        job = self.client.batches.get(name=batch_id)
        s = job.completion_stats
        counts = f": {s.successful_count or 0} ok, {s.failed_count or 0} errors" if s else ""
        return job.state.name in self.FINAL, f"{job.state.name}{counts}"

    def results(self, batch_id, ids):
        job = self.client.batches.get(name=batch_id)
        out = (job.output_info and job.output_info.gcs_output_directory) or (job.dest and job.dest.gcs_uri)
        if not out:
            msg = f"batch {job.state.name}: {job.error.message if job.error else ''}"[:300]
            for cid in ids:
                yield cid, None, msg, "billing" in msg.lower()
            return
        prefix = out.removeprefix(f"gs://{self.bucket}/")
        listing = self._check(self.http.get(f"{self.GCS}/{self.bucket}/o", params={"prefix": prefix})).json()
        for obj in listing.get("items", []):
            if not obj["name"].endswith(".jsonl"):
                continue
            text = self._check(self.http.get(f"{self.GCS}/{self.bucket}/o/{self._quote(obj['name'])}",
                                             params={"alt": "media"})).content.decode("utf-8")
            for line in text.splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                cid = ((r.get("request") or {}).get("labels") or {}).get("cid") or r.get("key")
                if r.get("status") or not r.get("response"):
                    err = str(r.get("status") or "no response")[:500]
                    yield cid, None, err, "billing" in err.lower()
                    continue
                try:
                    resp = self.types.GenerateContentResponse.model_validate(r["response"])
                    yield cid, backends.vertex_result(resp, json_native=True), None, False
                except backends.APIError as e:
                    yield cid, None, str(e), False

    @staticmethod
    def _quote(name):
        from urllib.parse import quote
        return quote(name, safe="")

    def params(self, api_model, messages, effort):
        return {"model": api_model, "body": backends.vertex_params(messages, effort)}


class MistralBatches:
    """Mistral's own batch API (half price), paid with the API credits of the Mistral plan."""
    name = "mistral"
    URL = "https://api.mistral.ai/v1"
    FINAL = {"SUCCESS", "FAILED", "TIMEOUT_EXCEEDED", "CANCELLED"}

    def __init__(self):
        import os
        import requests
        self.requests = requests
        self.headers = {"Authorization": f"Bearer {os.environ['MISTRAL_API_KEY']}"}

    def _call(self, method, path, raw=False, **kw):
        for attempt in range(8):
            try:
                r = self.requests.request(method, f"{self.URL}{path}", headers=self.headers, timeout=300, **kw)
            except self.requests.RequestException as e:
                err = f"network error: {e}"
            else:
                if r.status_code == 402:
                    raise backends.QuotaError(f"Mistral credit used up: {r.text[:300]}")
                if r.status_code not in (408, 429) and r.status_code < 500:
                    if r.status_code >= 400:
                        raise backends.APIError(f"Mistral http {r.status_code}: {r.text[:500]}")
                    return r if raw else r.json()
                err = f"http {r.status_code}: {r.text[:200]}"
            time.sleep(min(120, 10 * 2 ** attempt))
        raise backends.APIError(f"gave up: {err}")

    def create(self, requests):
        model = requests[0][1]["model"]
        lines = [json.dumps({"custom_id": cid, "body": {k: v for k, v in p.items() if k != "model"}},
                            ensure_ascii=False) for cid, p in requests]
        f = self._call("POST", "/files", data={"purpose": "batch"},
                       files={"file": ("batch.jsonl", "\n".join(lines).encode(), "application/jsonl")})
        job = self._call("POST", "/batch/jobs", json={"input_files": [f["id"]], "model": model,
                                                      "endpoint": "/v1/chat/completions"})
        return job["id"]

    def status(self, batch_id):
        j = self._call("GET", f"/batch/jobs/{batch_id}")
        return j["status"] in self.FINAL, (f"{j['status']}: {j.get('succeeded_requests', 0)} ok, "
                                           f"{j.get('failed_requests', 0)} errors of {j.get('total_requests', '?')}")

    def results(self, batch_id, ids):
        j = self._call("GET", f"/batch/jobs/{batch_id}")
        for file_id in (j.get("output_file"), j.get("error_file")):
            if not file_id:
                continue
            text = self._call("GET", f"/files/{file_id}/content", raw=True).content.decode("utf-8")
            for line in text.splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                cid, resp = r.get("custom_id"), r.get("response") or {}
                body = resp.get("body") if isinstance(resp.get("body"), dict) else resp
                if r.get("error") or resp.get("status_code", 200) != 200 or not body.get("choices"):
                    err = json.dumps(r.get("error") or resp)[:500]
                    yield cid, None, err, "credit" in err.lower() or "402" in err
                    continue
                try:
                    yield cid, backends.mistral_result(body), None, False
                except backends.APIError as e:
                    yield cid, None, str(e), False
        # requests without any line (failed/timed-out job) count as "no result returned" in run_backend

    def params(self, api_model, messages, effort):
        return backends.mistral_params(api_model, messages, effort)


PROVIDERS = {"anthropic": AnthropicBatches, "openai": OpenAIBatches, "openrouter": OpenRouterBatches,
             "vertex": VertexBatches, "mistral": MistralBatches}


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
    if "api_modes" in c:
        rec["api_modes"] = c["api_modes"]
        rec["batch"] = all(mode == "batch" for mode in c["api_modes"])
    out_file.write(rec)

def finish_openai_standard(prov, state, out_file):
    """Finish saved conversations through standard OpenAI calls."""
    workers = max(1, config.CONCURRENCY)
    n_done = 0

    remaining = sum(
        len(c["rec"]["user_messages"]) - len(c["answers"])
        for c in state.convs.values()
    )

    print(f"[openai-standard] {len(state.convs)} open conversations, "
          f"{remaining} remaining API calls, {workers} workers")

    def request_answer(params):
        response = prov.client.chat.completions.create(**params)
        return backends.openai_result(response)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        while state.convs:
            tids = list(state.convs)

            for start in range(0, len(tids), workers):
                chunk = tids[start:start + workers]
                futures = {}

                for tid in chunk:
                    c = state.convs[tid]
                    params = prov.params(
                        c["rec"]["api_model"],
                        messages_of(c),
                        c["rec"]["reasoning_effort"],
                    )
                    futures[pool.submit(request_answer, params)] = tid

                failed = False

                for fut in as_completed(futures):
                    tid = futures[fut]
                    c = state.convs[tid]

                    try:
                        ans = fut.result()
                    except Exception as e:
                        failed = True
                        print(f"[openai-standard] ERROR {tid}: "
                              f"{type(e).__name__}: {e}")
                        continue

                    c.setdefault("api_modes", ["batch"] * len(c["answers"]))
                    c["api_modes"].append("standard")

                    c["answers"].append(ans["content"])
                    c["natives"].append(ans["native"])
                    c["finish"].append(ans["finish_reason"])
                    c["usage"].append(ans["usage"])
                    c.setdefault("provider", ans["provider"])
                    c.setdefault("model_returned", ans["model_returned"])
                    c["tries"] = 0
                    c["refused"] = c.get("refused") or ans["refused"]

                    if ans["refused"] or len(c["answers"]) == len(c["rec"]["user_messages"]):
                        finish(c, out_file)
                        del state.convs[tid]
                        n_done += 1

                        if n_done % 25 == 0 or not state.convs:
                            print(f"[openai-standard] {n_done} conversations finished, "
                                  f"{len(state.convs)} still open")

                    state.save()

                if failed:
                    print("[openai-standard] Stopped after API errors. "
                          "Saved answers are preserved; restart with the same command.")
                    return

    state.path.unlink(missing_ok=True)
    print("[openai-standard] All conversations finished.")

# ---------- main loop ----------

def run_backend(backend, todo, args, out):
    prov = PROVIDERS[backend]()
    state = State(backend, out, args.effort)
    if args.openai_standard:
        done = load_done(HERE / config.RESULTS_DIR, out)
        for tid in list(state.convs):
            if tid in done:
                del state.convs[tid]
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
    with ResultsFile(out, per_model=args.out is None) as f:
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

                        if args.openai_standard:
                            continue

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
            if args.openai_standard:
                finish_openai_standard(prov, state, f)
                return

            by_model = {}
            for tid, c in state.convs.items():
                p = prov.params(c["rec"]["api_model"], messages_of(c), c["rec"]["reasoning_effort"])
                by_model.setdefault(c["rec"]["api_model"], []).append((tid, p))
            chunks = [(reqs[i:i + CHUNK], i) for reqs in by_model.values() for i in range(0, len(reqs), CHUNK)]
            for n, (chunk, start) in enumerate(chunks):
                ids = {f"b{n}c{start + i}r{len(state.convs[tid]['answers'])}": tid
                       for i, (tid, _) in enumerate(chunk)}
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
    ap.add_argument("--openai-standard", action="store_true", help="Collect existing OpenAI batches, then finish remaining turns via the paid standard API")
    ap.add_argument("--max-tokens", type=int, help="override config.MAX_TOKENS (OpenRouter reserves this x price upfront)")
    args = ap.parse_args()
    if args.openai_standard and args.backends != ["openai"]:
        ap.error("--openai-standard requires --backends openai only")
    if args.max_tokens:
        config.MAX_TOKENS = args.max_tokens

    questions = select_questions(load_questions(HERE / args.questions, config.LANGUAGES), args.per_category)
    out = HERE / (args.out or default_out())
    done = load_done(HERE / config.RESULTS_DIR, out)
    print(f"runner: {runner_name()} -> {out.relative_to(HERE) if out.is_relative_to(HERE) else out}")
    plans = {}
    for backend in args.backends:
        models = [m for m in args.models if backends.backend_of(m)[0] == backend]
        if backend == "openrouter":  # only models with a batch variant at our host
            models = [m for m in models if m in config.OPENROUTER_BATCH_MODELS]
        if backend == "mistral" and not config.MISTRAL_BATCH:
            sys.exit("Mistral runs with run_audit.py (config.MISTRAL_BATCH = False: plan credits, no batch).")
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
        print("  OpenRouter-based estimates above must be halved for Batch; "
              "pilot-based OpenAI Batch estimates already include the discount.")
        return
    backends.check_credentials({t["model"] for todo in plans.values() for t in todo} or set())
    out.parent.mkdir(parents=True, exist_ok=True)
    for backend, todo in plans.items():
        run_backend(backend, todo, args, out)
    print(f"Results in {out}. Check progress with: python status.py")


if __name__ == "__main__":
    main()
