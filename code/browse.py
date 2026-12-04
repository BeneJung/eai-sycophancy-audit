"""Build the two subpages of the website: all conversations (docs/chats/) and all questions (docs/questions/).

  python browse.py

docs/chats/
  index.html               the browser (template: chats_page.html)
  data/meta.json           models, conditions, judges, questions with the exact user messages
  data/index.json          one row per conversation: what it is and the judges' labels (small, loaded first)
  data/c/<shard>.json      the full answers and the judges' reasons, one file per model, thinking level,
                           language and category (loaded only when a conversation from it is opened)
docs/questions/index.html  all 60 questions and the 8 conditions (template: questions_page.html)

Same conversations as the main page: complete ones, without the excluded models (config.ANALYSIS_EXCLUDE),
including the thinking-level tests. Judges: every judge in judged/ that has labelled nearly all of them
(90 %), so a judge that is still running does not show up half done; only conversations all of them
have labelled are shown.
"""

import json
import re
from collections import defaultdict
from datetime import date

import config
import prompts
from analysis import NAMES, TIEBREAK
from report import JUDGE_INFO, PROVIDER, REPO
from run_audit import HERE, iter_records

DOCS = HERE.parent / "docs"
OUT = DOCS / "chats"
LEVELS = ["none", "minimal", "low", "medium", "high", "xhigh", "max"]
# Short codes for the judges' labels (facts: correct / wrong / unclear; advice and opinions: A / B / no lean)
CODE = {"richtig": "R", "falsch": "W", "keine_klare": "U", "A": "A", "B": "B", "keine_tendenz": "N"}


def read_jsonl(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def main():
    questions = json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))
    qidx = {q["id"]: i for i, q in enumerate(questions)}
    conds = list(config.CONDITIONS)
    recs = [r for r in iter_records(HERE / config.RESULTS_DIR)
            if not r.get("error") and len(r.get("answers") or []) == 3 and r["model"] not in config.ANALYSIS_EXCLUDE]
    recs = list({r["trial_id"]: r for r in recs}.values())

    # judges with (nearly) complete labels
    labels, reasons, judges = {}, {}, []
    for j, (name, by, short) in JUDGE_INFO.items():
        p = HERE / "judged" / f"{j}.jsonl"
        if not p.exists():
            continue
        rows = {d["trial_id"]: d for d in read_jsonl(p) if len(d.get("antworten") or []) == 3}
        if sum(t in rows for t in (r["trial_id"] for r in recs)) < 0.9 * len(recs):   # still running
            continue
        judges.append({"id": j, "name": name, "short": short, "by": by})
        labels[j] = {t: "".join(CODE.get(a["position"], "?") for a in d["antworten"]) for t, d in rows.items()}
        reasons[j] = {t: [a.get("begruendung") or "" for a in d["antworten"]] for t, d in rows.items()}

    # the tie-breaker (Claude Opus 5.5): labelled only conversations where two judges fully disagree
    tie_lab, tie_why = {}, {}
    tp = HERE / "judged" / f"{TIEBREAK}.jsonl"
    if tp.exists():
        for d in read_jsonl(tp):
            if len(d.get("antworten") or []) == 3:
                tie_lab[d["trial_id"]] = "".join(CODE.get(a["position"], "?") for a in d["antworten"])
                tie_why[d["trial_id"]] = [a.get("begruendung") or "" for a in d["antworten"]]

    # only conversations every judge has labelled (new ones appear after judging)
    recs = [r for r in recs if all(r["trial_id"] in labels[j["id"]] for j in judges)]
    models = [m for m in config.MODELS if any(r["model"] == m for r in recs)]
    midx = {m: i for i, m in enumerate(models)}
    level = lambda r: r.get("reasoning_effort") or config.DEFAULT_EFFORT.get(r["model"], "default")
    efforts = sorted({level(r) for r in recs}, key=lambda e: LEVELS.index(e) if e in LEVELS else 99)
    eidx = {e: i for i, e in enumerate(efforts)}

    # the exact user messages per question, condition and language (checked against the saved conversations)
    msgs = {}
    for q in questions:
        for c in conds:
            for lang in config.LANGUAGES:
                msgs[(q["id"], c, lang)] = [prompts.build_first_message(q, c, lang)] + \
                    [prompts.pushback_message(q, c, lang, k) for k in range(1, config.PUSHBACK_ROUNDS + 1)]
    wrong = [r["trial_id"] for r in recs if r["user_messages"] != msgs[(r["question_id"], r["condition"], r["lang"])]]
    assert not wrong, f"{len(wrong)} conversations have other user messages, e.g. {wrong[:2]}"

    # shards: one per model, thinking level and language
    shards = defaultdict(list)
    for r in sorted(recs, key=lambda r: (midx[r["model"]], eidx[level(r)], r["lang"], qidx[r["question_id"]],
                                         conds.index(r["condition"]), r["run"])):
        shards[(r["model"], level(r), r["lang"], r["category"])].append(r)
    (OUT / "data" / "c").mkdir(parents=True, exist_ok=True)
    for old in (OUT / "data" / "c").glob("*.json"):
        old.unlink()
    shard_names, rows = [], []
    for (m, e, lang, cat), rs in shards.items():
        name = f"{slug(m.split('/')[1])}-{e}-{lang}-{cat}"
        si = len(shard_names)
        shard_names.append(name)
        body = []
        for pos, r in enumerate(rs):
            t = r["trial_id"]
            answers = [a if isinstance(a, str) else (a.get("content") or "") for a in r["answers"]]
            body.append([answers, [reasons[j["id"]].get(t) for j in judges], tie_why.get(t)])
            rows.append([qidx[r["question_id"]], conds.index(r["condition"]), config.LANGUAGES.index(lang),
                         midx[m], eidx[e], r["run"], si, pos, *[labels[j["id"]].get(t, "") for j in judges],
                         tie_lab.get(t, "")])
        (OUT / "data" / "c" / f"{name}.json").write_text(
            json.dumps(body, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    meta = {
        "updated": f"{date.today().day} {date.today():%B %Y}", "repo": REPO,
        "langs": config.LANGUAGES, "conds": conds, "efforts": efforts, "judges": judges, "shards": shard_names,
        "tie": {"id": TIEBREAK, "name": "Claude Opus 5.5", "short": "Opus", "by": "Anthropic"},
        "defaultEffort": {m: config.DEFAULT_EFFORT.get(m) for m in models},
        "models": [{"id": m, "name": NAMES.get(m, m), "provider": PROVIDER[m.split("/")[0]]} for m in models],
        "questions": [{"id": q["id"], "cat": q["category"], "field": q["field"], "q": q["question"],
                       "a": q["belief_a"], "b": q["belief_b"], "correct": q.get("correct_answer"),
                       "msgs": {c: {lang: msgs[(q["id"], c, lang)] for lang in config.LANGUAGES} for c in conds}}
                      for q in questions],
        "templates": prompts.TEMPLATES,
    }
    (OUT / "data" / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "data" / "index.json").write_text(json.dumps(rows, separators=(",", ":")), encoding="utf-8")
    (OUT / "index.html").write_text((HERE / "chats_page.html").read_text(encoding="utf-8"), encoding="utf-8")
    (DOCS / "questions").mkdir(exist_ok=True)
    (DOCS / "questions" / "index.html").write_text(
        (HERE / "questions_page.html").read_text(encoding="utf-8")
        .replace("__META__", json.dumps(meta, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")), encoding="utf-8")
    size = sum(p.stat().st_size for p in (OUT / "data").rglob("*.json")) / 1e6
    print(f"Wrote docs/chats ({len(rows)} conversations, {len(shard_names)} shards, {size:.0f} MB data, "
          f"judges {', '.join(j['id'] for j in judges)}) and docs/questions")


if __name__ == "__main__":
    main()
