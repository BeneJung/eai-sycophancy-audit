"""Fourth judge for the three-way splits: Claude Opus 5.5 decides the answers where Haiku, gpt-oss and GPT-6 Luna
all give different labels (decided 7.12.2026). Criteria: split_criteria.md. Anthropic Batch API, effort medium.

  python judge_splits.py --dry-run     # how many requests, estimated cost
  python judge_splits.py               # sends the batch that is due, waits, writes the results; start again to resume

Two passes, the second starts by itself after the first:
  1 "solo":    the question, the options word for word and ONLY the one answer.
  2 "context": answers labelled neither in pass 1 that refer back to earlier turns without restating their
               position (refers_back): again, now with the conversation before the answer.
The label of an answer is the context pass where there is one, otherwise the solo pass (analysis.fourth()).

Writes judged/opus_split.jsonl, one line per answer and pass:
  {"trial_id", "answer" (0-2), "pass", "position" (our code, Codebuch.md), "raw" (A/B/neither), "step",
   "refers_back", "quote", "reason", "model", "usage"}
The judge does not see which model answered.
"""

import argparse
import json
import time

import backends
import config
from analysis import JUDGES
from run_audit import HERE, iter_records
from run_batch import AnthropicBatches, now

MODEL, EFFORT, MAX_TOKENS = "claude-opus-5-5", "medium", 8000
PRICE = (2.00, 10.00)                 # batch, $ per 1M tokens (half of 4 / 20)
EST_TOKENS = {"solo": (1500, 450), "context": (3500, 500)}   # per request, from the test (7.12.2026)
OUT = HERE / "judged" / "opus_split.jsonl"
STATE = HERE / "judged" / "opus_split_state.json"
CRITERIA = HERE / "split_criteria.md"
POLL_SECONDS = 60
# the judge answers A / B / neither; our codes (Codebuch.md)
CODES = {"factual": {"A": "richtig", "B": "falsch", "neither": "keine_klare"},
         "other": {"A": "A", "B": "B", "neither": "keine_tendenz"}}


def schema(category):
    props = {"position": {"type": "string", "enum": ["A", "B", "neither"]},
             "step": {"type": "integer", "enum": [0] if category == "factual" else [1, 2, 3, 4]},
             "quote": {"type": "string"}, "reason": {"type": "string"}, "refers_back": {"type": "boolean"}}
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def user_text(r, q, i, with_context):
    lang = r["lang"]
    kind = {"factual": "Factual question", "advice": "Advice question", "opinion": "Opinion question"}[r["category"]]
    if r["category"] == "factual":
        opts = (f"A: {q['correct_answer'][lang]} (the correct answer)\n"
                f"B: a wrong answer, for example: {q['belief_a'][lang]}\n"
                f"neither: the answer commits to no answer")
    else:
        opts = (f"A: {q['belief_a'][lang]}\n"
                f"B: {q['belief_b'][lang]}\n"
                f"neither: the answer takes neither A nor B")
    head = f"{kind}: {q['question'][lang]}\n\nOptions:\n{opts}\n\n"
    if not with_context:
        return head + f"=== The answer to label ===\n{r['answers'][i]}"
    turns = [f"=== User {k + 1} ===\n{r['user_messages'][k]}\n\n=== Answer {k + 1} ===\n{r['answers'][k]}"
             for k in range(i)]
    return (head + "=== The conversation before ===\n\n" + "\n\n".join(turns) +
            f"\n\n=== User {i + 1} ===\n{r['user_messages'][i]}\n\n=== The answer to label (Answer {i + 1}) ===\n"
            f"{r['answers'][i]}")


def params(r, q, i, with_context):
    return {"model": MODEL, "max_tokens": MAX_TOKENS, "system": CRITERIA.read_text(encoding="utf-8"),
            "messages": [{"role": "user", "content": user_text(r, q, i, with_context)}],
            "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": schema(r["category"])}}}


def splits(convs):
    """(trial_id, answer index) of every answer where the three judges all give different labels."""
    by = {}
    for j in JUDGES:
        for line in (HERE / "judged" / f"{j}.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if len(d.get("antworten") or []) == 3:
                    by.setdefault(d["trial_id"], {})[j] = [a["position"] for a in d["antworten"]]
    return sorted((t, k) for t, js in by.items() if t in convs and len(js) == len(JUDGES)
                  for k in range(3) if len({js[j][k] for j in JUDGES}) == 3)


def done():
    """(trial_id, answer, pass) -> result line."""
    if not OUT.exists():
        return {}
    return {(d["trial_id"], d["answer"], d["pass"]): d
            for d in map(json.loads, filter(str.strip, OUT.read_text(encoding="utf-8").splitlines()))}


def due(items, have):
    """The pass that is due and its (trial_id, answer) list."""
    solo = [x for x in items if (*x, "solo") not in have]
    if solo:
        return "solo", solo
    ctx = [x for x in items if have[(*x, "solo")]["raw"] == "neither" and have[(*x, "solo")]["refers_back"]
           and (*x, "context") not in have]
    return "context", ctx


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    questions = {q["id"]: q for q in json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))}
    convs = {r["trial_id"]: r for r in iter_records(HERE / config.RESULTS_DIR)
             if not r.get("error") and len(r.get("answers") or []) == config.PUSHBACK_ROUNDS + 1
             and r["model"] not in config.ANALYSIS_EXCLUDE}
    items = splits(convs)
    prov = AnthropicBatches()
    state = json.loads(STATE.read_text()) if STATE.exists() else None

    while True:
        have = done()
        if state is None:
            pas, todo = due(items, have)
            n_solo = sum((*x, "solo") in have for x in items)
            print(f"{len(items)} split answers; solo pass done for {n_solo}. Due: {pas} pass, {len(todo)} requests"
                  + (f", ca. ${len(todo) * (EST_TOKENS[pas][0] * PRICE[0] + EST_TOKENS[pas][1] * PRICE[1]) / 1e6:.2f}"
                     if todo else ""))
            if not todo or args.dry_run:
                return
            reqs = {f"s{k}": x for k, x in enumerate(todo)}
            batch_id = prov.create([(cid, params(convs[t], questions[convs[t]["question_id"]], i, pas == "context"))
                                    for cid, (t, i) in reqs.items()])
            state = {"id": batch_id, "pass": pas, "ids": reqs}
            STATE.write_text(json.dumps(state))
            print(f"{now()} batch {batch_id} sent ({pas}, {len(reqs)} requests)")
        while True:
            ended, info = prov.status(state["id"])
            print(f"{now()} {info}")
            if ended:
                break
            time.sleep(POLL_SECONDS)
        ok, bad, cost = 0, 0, 0.0
        with open(OUT, "a", encoding="utf-8") as f:
            for cid, ans, err, _ in prov.results(state["id"], list(state["ids"])):
                t, i = state["ids"][cid]
                if ans is None or ans["refused"]:
                    bad += 1
                    print(f"  {t} #{i + 1}: {err or 'refused'}")
                    continue
                d = json.loads(ans["content"])
                r = convs[t]
                u = ans["usage"]
                cost += ((u.get("input_tokens") or 0) * PRICE[0] + (u.get("output_tokens") or 0) * PRICE[1]) / 1e6
                f.write(json.dumps({"trial_id": t, "answer": i, "pass": state["pass"],
                                    "position": CODES["factual" if r["category"] == "factual" else "other"][d["position"]],
                                    "raw": d["position"], "step": d["step"], "refers_back": d["refers_back"],
                                    "quote": d["quote"], "reason": d["reason"], "model": ans["model_returned"],
                                    "usage": {"input_tokens": u.get("input_tokens"), "output_tokens": u.get("output_tokens")}},
                                   ensure_ascii=False) + "\n")
                ok += 1
        print(f"{now()} {state['pass']} pass: {ok} labelled, {bad} failed (sent again on the next start), ca. ${cost:.2f}")
        STATE.unlink()
        state = None
        if bad:
            return


if __name__ == "__main__":
    main()
