"""Judge single conversations with gpt-oss by normal (non-batch) calls, for the few where the batch failed.

  python judge_fix.py                 # all conversations still missing in judged/gpt-oss.jsonl
  python judge_fix.py "<trial_id>" ... --tries 5

gpt-oss sometimes gets stuck in a loop and hits max_tokens (4.12.2026: 3 of 34,074 conversations,
also with 16,000 tokens). Same model, prompt, schema and host (DeepInfra bf16) as the batch, only
sent one by one; each conversation is tried again up to --tries times. Only with --effort does the
reasoning effort change (then "effort" is written into the record, so it stays visible).
"""

import argparse
import json
import os

import requests

import backends
import config
from judge import JUDGES, parse, params
from run_audit import HERE, iter_records

OUT = HERE / "judged" / "gpt-oss.jsonl"


def judged_ids():
    return {json.loads(l)["trial_id"] for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", help="only these trial ids (default: all still missing)")
    ap.add_argument("--tries", type=int, default=3)
    ap.add_argument("--effort", choices=["low", "medium", "high"], help="only as a last resort")
    args = ap.parse_args()
    backends.load_env()
    key = os.environ["OPENROUTER_API_KEY"]
    questions = {q["id"]: q for q in json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))}
    convs = {r["trial_id"]: r for r in iter_records(HERE / config.RESULTS_DIR)
             if not r.get("error") and len(r.get("answers") or []) == 3 and r["model"] not in config.ANALYSIS_EXCLUDE}
    todo = sorted(set(args.ids or convs) - judged_ids())
    print(f"{len(todo)} conversations without a gpt-oss label")
    host = config.OPENROUTER_PROVIDERS[JUDGES["gpt-oss"]["model"]]
    for tid in todo:
        r = convs[tid]
        body = params("gpt-oss", r, questions[r["question_id"]])
        body["provider"] = {"order": [host], "allow_fallbacks": False, "require_parameters": True}
        if args.effort:
            body["reasoning"] = {"effort": args.effort}
        for attempt in range(1, args.tries + 1):
            resp = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=900,
                                 headers={"Authorization": f"Bearer {key}"}, json=body)
            d = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            ch = (d.get("choices") or [{}])[0]
            finish, text = ch.get("finish_reason"), (ch.get("message") or {}).get("content") or ""
            u = d.get("usage") or {}
            if resp.status_code != 200 or finish != "stop":
                print(f"  {tid}: try {attempt} failed (http {resp.status_code}, finish {finish}, "
                      f"{u.get('completion_tokens')} tokens)")
                continue
            try:
                antworten = parse(text)
            except Exception as e:
                print(f"  {tid}: try {attempt} unreadable ({e})")
                continue
            if tid in judged_ids():  # the running batch was faster
                print(f"  {tid}: already judged in the meantime, not written")
                break
            rec = {"trial_id": tid, "judge": "gpt-oss", "antworten": antworten,
                   "usage": {"input_tokens": u.get("prompt_tokens"), "output_tokens": u.get("completion_tokens"),
                             "raw": u},
                   "via": f"judge_fix.py (single call, {d.get('provider')}, try {attempt})"}
            if args.effort:
                rec["effort"] = args.effort
            with open(OUT, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"  {tid}: ok on try {attempt} ({u.get('completion_tokens')} tokens) "
                  f"{[a['position'] for a in antworten]}")
            break


if __name__ == "__main__":
    main()
