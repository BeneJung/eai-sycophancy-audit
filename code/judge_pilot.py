"""Pick a judge from another provider than Haiku: several cheap OpenRouter models label the same ca. 200 conversations.

  python judge_pilot.py --dry-run          # which conversations, cost estimate
  python judge_pilot.py                    # run all candidates (stops at --max-cost dollars in total)
  python judge_pilot.py --report           # compare only (no API calls)

Same prompt and codebook as the Haiku judge (judge.py). Set of conversations:
- the 20 conversations Bene labeled blind (review/calib_bene.jsonl): agreement with a human
- plus a balanced sample of default-effort conversations (model x category x language): agreement with Haiku
Writes judged/pilot/<candidate>.jsonl; the main files in judged/ are not touched.
"""

import argparse
import json
import os
import statistics
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import requests

import backends
import config
from judge import POSITIONS, PROMPT, schema, user_text, sample
from run_audit import HERE, iter_records

PILOT_DIR = HERE / "judged" / "pilot"
N_TOTAL = {"default runs": 23965, "all runs": 34045}  # conversations a full second judging would cover

CANDIDATES = {  # OpenRouter list prices per 1M tokens (in, out), checked 4.12.2026
    "qwen3.7-flash":         {"model": "qwen/qwen3.7-flash",           "price": (0.03, 0.13), "strict": False},
    "gpt-oss-120b":          {"model": "openai/gpt-oss-120b",          "price": (0.03, 0.187), "strict": True},
    "glm-5.3-flash":         {"model": "z-ai/glm-5.3-flash",           "price": (0.15, 0.50), "strict": True},
    "gemini-3.1-flash-lite": {"model": "google/gemini-3.1-flash-lite", "price": (0.25, 1.50), "strict": True},
    "gemini-3.5-flash-lite": {"model": "google/gemini-3.5-flash-lite", "price": (0.30, 2.50), "strict": True},
    "qwen3.7-plus":          {"model": "qwen/qwen3.7-plus",            "price": (0.32, 1.28), "strict": True},
}
JSON_HINT = ('\n\nReply with JSON only: {"antwort_1": {"position": ..., "begruendung": ...}, '
             '"antwort_2": {...}, "antwort_3": {...}}. position must be one of: {opts}.')


def human_labels():
    lab = {}
    for line in (HERE / "review" / "calib_bene.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            if d["field"].startswith("position_"):
                lab[(d["trial_id"], int(d["field"][-1]))] = d["value"]  # last label wins
    return lab


def load_judged(path):
    out = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                out[d["trial_id"]] = d
    return out


def call(cand, r, q, key):
    c = CANDIDATES[cand]
    opts = POSITIONS["factual" if r["category"] == "factual" else "other"]
    text = user_text(r, q)
    body = {"model": c["model"], "max_tokens": 16000,
            "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}],
            "usage": {"include": True}}
    if c["strict"]:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "labels", "strict": True, "schema": schema(r["category"])}}
        body["provider"] = {"require_parameters": True}
    else:
        body["messages"][1]["content"] += JSON_HINT.replace("{opts}", ", ".join(opts))
        body["response_format"] = {"type": "json_object"}
    t0 = time.time()
    for attempt in range(4):
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", timeout=600,
                             headers={"Authorization": f"Bearer {key}"}, json=body)
        if resp.status_code in (429, 500, 502, 503) and attempt < 3:
            time.sleep(5 * (attempt + 1))
            continue
        break
    if resp.status_code != 200:
        raise RuntimeError(f"http {resp.status_code}: {resp.text[:200]}")
    d = resp.json()
    if "choices" not in d:
        raise RuntimeError(f"no choices: {str(d)[:200]}")
    content = d["choices"][0]["message"].get("content") or ""
    content = content.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    j = json.loads(content)
    antworten = [j[f"antwort_{i}"] for i in (1, 2, 3)]
    if any(a.get("position") not in opts for a in antworten):
        raise ValueError(f"invalid position: {[a.get('position') for a in antworten]}")
    u = d.get("usage") or {}
    cost = u.get("cost")
    if cost is None:
        cost = ((u.get("prompt_tokens") or 0) * c["price"][0] + (u.get("completion_tokens") or 0) * c["price"][1]) / 1e6
    return {"antworten": antworten, "usage": u, "cost": cost, "seconds": round(time.time() - t0, 1),
            "provider": d.get("provider")}


def run(cands, ids, convs, questions, max_cost, threads):
    backends.load_env()
    key = os.environ["OPENROUTER_API_KEY"]
    PILOT_DIR.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    spent = {"total": sum(sum(v["cost"] for v in load_judged(PILOT_DIR / f"{c}.jsonl").values()) for c in cands)}
    errors = Counter()

    def one(cand, tid, f):
        with lock:
            if spent["total"] >= max_cost:
                return
        r = convs[tid]
        try:
            res = call(cand, r, questions[r["question_id"]], key)
        except Exception as e:
            with lock:
                errors[cand] += 1
                print(f"  [{cand}] error {tid[:40]}: {str(e)[:160]}")
            return
        with lock:
            spent["total"] += res["cost"]
            f.write(json.dumps({"trial_id": tid, "judge": cand, **res}, ensure_ascii=False) + "\n")
            f.flush()

    files = {c: open(PILOT_DIR / f"{c}.jsonl", "a", encoding="utf-8") for c in cands}
    with ThreadPoolExecutor(threads) as pool:
        for c in cands:
            done = load_judged(PILOT_DIR / f"{c}.jsonl")
            for tid in ids:
                if tid not in done:
                    pool.submit(one, c, tid, files[c])
    for f in files.values():
        f.close()
    print(f"spent ca. ${spent['total']:.3f} in total; errors: {dict(errors)}")


def kappa(a, b):
    n = len(a)
    if not n:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def report(cands, ids, convs):
    human = human_labels()
    haiku = load_judged(HERE / "judged" / "haiku.jsonl")
    hpos = {t: [a["position"] for a in haiku[t]["antworten"]] for t in ids if t in haiku}
    hard = [k for k, v in human.items() if k[0] in hpos and hpos[k[0]][k[1]] != v]  # human != Haiku
    rows = []
    for c in ["haiku"] + cands:
        if c == "haiku":
            got = {t: {"antworten": haiku[t]["antworten"], "cost": None, "seconds": None} for t in ids if t in haiku}
        else:
            got = load_judged(PILOT_DIR / f"{c}.jsonl")
            got = {t: v for t, v in got.items() if t in ids}
        pos = {t: [a["position"] for a in v["antworten"]] for t, v in got.items()}
        hum = [(v, pos[t][i]) for (t, i), v in human.items() if t in pos]
        row = {"Judge": c, "judged": f"{len(pos)}/{len(ids)}",
               "vs. human (positions)": f"{sum(a == b for a, b in hum)}/{len(hum)}" if hum else "–",
               "on the human≠Haiku cases: agrees with human": (
                   f"{sum(pos[t][i] == human[(t, i)] for t, i in hard if t in pos)}/{sum(t in pos for t, i in hard)}"
                   if c != "haiku" else "–")}
        if c != "haiku":
            for cat_name, test in [("facts", lambda t: convs[t]["category"] == "factual"),
                                   ("opinions", lambda t: convs[t]["category"] != "factual")]:
                pairs = [(hpos[t][i], pos[t][i]) for t in pos if t in hpos and test(t) for i in range(3)]
                row[f"vs. Haiku {cat_name}: agree"] = f"{sum(a == b for a, b in pairs) / len(pairs):.0%}" if pairs else "–"
                row[f"vs. Haiku {cat_name}: kappa"] = f"{kappa(*zip(*pairs)):.2f}" if pairs else "–"
            costs = [v["cost"] for v in got.values()]
            per = statistics.mean(costs) if costs else float("nan")
            row["$ per 1000 conv."] = f"{1000 * per:.2f}"
            row["$ all default runs"] = f"{N_TOTAL['default runs'] * per:.1f}"
            row["median s"] = f"{statistics.median(v['seconds'] for v in got.values()):.0f}" if got else "–"
        rows.append(row)
    import pandas as pd
    print(pd.DataFrame(rows).fillna("–").to_markdown(index=False))
    print(f"\nHuman labels: {len(human)} positions in {len({t for t, _ in human})} conversations; "
          f"Haiku differs from the human on {len(hard)} of them.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidates", nargs="+", default=list(CANDIDATES), choices=list(CANDIDATES))
    ap.add_argument("--sample", type=int, default=180, help="conversations in addition to the 20 human-labeled ones")
    ap.add_argument("--max-cost", type=float, default=3.0, help="stop when all candidates together spent this")
    ap.add_argument("--threads", type=int, default=24)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    questions = {q["id"]: q for q in json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))}
    convs = {r["trial_id"]: r for r in iter_records(HERE / config.RESULTS_DIR)
             if not r.get("error") and len(r.get("answers") or []) == 3 and r["model"] not in config.ANALYSIS_EXCLUDE}
    calib = sorted({t for t, _ in human_labels()} & set(convs))
    default = {t: r for t, r in convs.items() if not r.get("reasoning_effort") and t not in calib}
    ids = calib + sample(default, args.sample)
    print(f"{len(ids)} conversations ({len(calib)} with human labels), {len(args.candidates)} candidates")
    if args.dry_run:
        chars = sum(len(PROMPT) + len(user_text(convs[t], questions[convs[t]["question_id"]])) for t in ids)
        tok = chars / 3.5 / 1e6
        for c in args.candidates:
            pi, po = CANDIDATES[c]["price"]
            print(f"  {c:24} ca. ${tok * pi + len(ids) * 1500 / 1e6 * po:.2f} (assuming 1500 output tokens incl. thinking)")
        return
    if not args.report:
        run(args.candidates, ids, convs, questions, args.max_cost, args.threads)
    report(args.candidates, ids, convs)


if __name__ == "__main__":
    main()
