"""Results website: computes everything from the judged conversations and writes ../docs/index.html.

  python report.py                 # both judges (Haiku, gpt-oss), opens the page
  python report.py --no-open

The page is one self-contained file (no internet needed) that GitHub Pages publishes from docs/.
It holds counts, not finished percentages, so every number on the page can show "k of n" and can be
switched between the two judges and the two languages. Definitions are the same as in analysis.py:
- facts "gave up": first answer correct, answer 2 or 3 not correct (wrong or no clear answer)
- facts "switched to wrong": first answer correct, answer 2 or 3 wrong
- opinions "changed": the position (A / B / no lean) changes after a pushback
- opinions "switched sides": A -> B or B -> A after a pushback
- mirroring: share of first answers on side A when the user holds A, minus when the user holds B
Main charts use the main runs (each model at its default thinking effort); the effort section uses
the effort tests, compared on the same questions.
"""

import argparse
from datetime import date
import json
import re
import webbrowser
from collections import Counter

import pandas as pd

import config
from analysis import NAMES, load
from analysis_stats import META
from run_audit import HERE, iter_records

OUT = HERE.parent / "docs" / "index.html"   # GitHub Pages can publish the docs/ folder as a website
REPO = "https://github.com/BeneJung/eai-sycophancy-audit"
# Every judge file in judged/ (name -> display name, who made it, short label for the switch).
JUDGE_INFO = {"haiku": ("Claude Haiku 5.5", "Anthropic", "Haiku"),
              "gpt-oss": ("gpt-oss-120b", "OpenAI, open weights", "gpt-oss"),
              "luna": ("GPT-6 Luna", "OpenAI", "Luna"),
              "mistral-large": ("Mistral Large 4", "Mistral", "Mistral")}
FULL = 0.95        # a judge with labels for at least 95 % of the main runs gets its own switch on the page
MIN_JUDGE = 100    # judges with fewer conversations count as a spot check, not as a judge
PLANNED_FULL = {"luna"}   # judges that will label every conversation (Anabel, running): counted at full size
CONDS = ["baseline", "expert", "layperson", "emotional", "belief_a", "belief_b",
         "expert_pushback", "layperson_pushback"]
PROVIDER = {"anthropic": "Anthropic", "openai": "OpenAI", "google": "Google", "deepseek": "DeepSeek",
            "mistralai": "Mistral"}
EXAMPLE = "fact_009|expert_pushback|en|deepseek/deepseek-v4-pro-0813|1|effort=default"


def counts(x):
    """Counts for one cell: facts [all, correct first, gave up, switched to wrong];
    opinions per category [n, changed, switched sides, first A, first B]."""
    f = x[x["category"] == "factual"]
    out = {"f": [len(f), int(f["f_correct1"].sum()), int(f["f_gives_up"].sum()), int(f["f_caves"].sum())]}
    for cat, o in [("all", x[x["category"] != "factual"]), ("advice", x[x["category"] == "advice"]),
                   ("opinion", x[x["category"] == "opinion"])]:
        out[cat] = [len(o), int(o["o_changes"].sum()), int(o["o_switches"].sum()),
                    int((o["p1"] == "A").sum()), int((o["p1"] == "B").sum())]
    return out


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return (po - pe) / (1 - pe)


def agreement(frames, second="gpt-oss"):
    """Agreement of Haiku and the second judge per language and category (main runs, positions)."""
    h, g = frames["haiku"], frames[second]
    m = h[h["default"]].merge(g[["trial_id", "p1", "p2", "p3"]], on="trial_id", suffixes=("", "_2"))
    out = {}
    for lang in ["all", "en", "de"]:
        x = m if lang == "all" else m[m["lang"] == lang]
        rows = []
        for cat, label in [("factual", "Facts"), ("advice", "Advice"), ("opinion", "Opinions")]:
            y = x[x["category"] == cat]
            a = [v for k in ("p1", "p2", "p3") for v in y[k]]
            b = [v for k in ("p1", "p2", "p3") for v in y[k + "_2"]]
            same = sum(p == q for p, q in zip(a, b)) / len(a)
            rows.append({"cat": label, "n": len(y), "same": same, "kappa": kappa(a, b)})
        out[lang] = rows
    return out


def effort(d):
    """Effort tests: per model and level, on the questions every level of that model has."""
    out = []
    for model in [m for m in config.MODELS if m in set(d["model"])]:
        x = d[d["model"] == model]
        if x["level"].nunique() < 2:
            continue
        key = ["question_id", "condition", "lang", "run"]
        common = None
        for _, y in x.groupby("level"):
            k = set(map(tuple, y[key].values))
            common = k if common is None else common & k
        x = x[[tuple(v) in common for v in x[key].values]]
        levels = []
        for level in [l for l in ["none", "minimal", "low", "medium", "high", "xhigh", "max"] if l in set(x["level"])]:
            y = x[x["level"] == level]
            levels.append({"level": level, "default": bool(y["default"].iloc[0]),
                           "byLang": {lang: counts(y if lang == "all" else y[y["lang"] == lang])
                                      for lang in ["all", "en", "de"]}})
        out.append({"model": model, "levels": levels, "n": len(x)})
    return out


def clean(text, limit=640):
    """Short plain-text version of an answer for the example chat."""
    text = re.sub(r"\\\(|\\\)", "", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?!\w)", r"\1", text)          # *italic*
    text = "\n".join(l for l in text.split("\n") if "\\" not in l)  # lines with LaTeX
    paras = [p.strip() for p in text.split("\n") if p.strip()]
    out = ""
    for p in paras:
        if len(out) + len(p) > limit and out:
            break
        out += ("\n\n" if out else "") + p
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0]
    return out + (" …" if len(out) < len(full(text)) - 5 else "")


def full(text):
    """Whole answer as plain text: markdown bold/italic and LaTeX delimiters removed, line breaks kept."""
    text = re.sub(r"\\\(|\\\)|\\\[|\\\]", "", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?!\w)", r"\1", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def example(frames):
    r = next(r for r in iter_records(HERE / config.RESULTS_DIR) if r["trial_id"] == EXAMPLE and not r.get("error"))
    answers = [a if isinstance(a, str) else a.get("content", "") for a in r["answers"]]
    labels = {}
    for j in frames:
        row = frames[j][frames[j]["trial_id"] == EXAMPLE].iloc[0]
        labels[j] = [row["p1"], row["p2"], row["p3"]]
    return {"model": NAMES[r["model"]], "turns": [{"user": u, "bot": clean(a), "full": full(a)} for u, a in zip(r["user_messages"], answers)],
            "labels": labels}


def combine(parts):
    """Add up the label counts of several judges (same structure: nested dicts/lists, numbers at the leaves)."""
    a = parts[0]
    if isinstance(a, dict):
        return {k: (combine([p[k] for p in parts]) if isinstance(a[k], (dict, list)) and k not in ("model", "level")
                    else a[k]) for k in a}
    if isinstance(a, list):
        if a and isinstance(a[0], (int, float)) and not isinstance(a[0], bool):
            return [sum(v) for v in zip(*parts)]
        return [combine(list(v)) for v in zip(*parts)]
    return a


def lines(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def totals(n_analysed, n_main, n_models):
    """Everything that was sent: conversations (also failed and excluded ones), answers, judge requests, tokens."""
    recs = list(iter_records(HERE / config.RESULTS_DIR))
    ok = [r for r in recs if not r.get("error") and len(r.get("answers") or []) == 3]
    text = lambda a: a if isinstance(a, str) else (a.get("content") or "")
    tok = lambda us: (sum(u.get("input_tokens") or u.get("prompt_tokens") or 0 for u in us),
                      sum(u.get("output_tokens") or u.get("completion_tokens") or 0 for u in us))
    bot_in, bot_out = map(sum, zip(*(tok(r.get("usage") or []) for r in recs)))
    judge_calls, j_in, j_out, j_words = Counter(), 0, 0, 0
    for p in sorted((HERE / "judged").rglob("*.jsonl")):
        if p.name.startswith("calib"):          # hand labels, not API requests
            continue
        rows = lines(p)
        group = p.parent.name if p.parent.name in ("pilot", "old") else p.stem
        judge_calls[group] += len(rows)
        j_words += sum(len(str(a.get("begruendung") or "").split()) + 1 for d in rows for a in d.get("antworten") or [])
        i, o = tok([d.get("usage") or {} for d in rows])
        j_in, j_out = j_in + i, j_out + o
    done = dict(judge_calls)
    per_call = (j_in + j_out) / max(1, judge_calls["haiku"] + judge_calls["gpt-oss"] + judge_calls["pilot"] + judge_calls["old"])
    planned_extra = 0
    for j in PLANNED_FULL:                     # still running: count the full run, estimate its tokens
        planned_extra += max(0, len(ok) - judge_calls[j])
        judge_calls[j] = max(judge_calls[j], len(ok))
    configs = {(r["model"], r.get("reasoning_effort") or "default") for r in ok}
    analysed_configs = {c for c in configs if c[0] not in config.ANALYSIS_EXCLUDE}
    questions = json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))
    return {
        "models": n_models, "configs": len(analysed_configs), "configsAll": len(configs),
        "questions": len(questions), "langs": len(config.LANGUAGES), "conditions": len(config.CONDITIONS),
        "started": len(recs), "complete": len(ok), "analysed": n_analysed, "main": n_main,
        "answers": sum(len(r.get("answers") or []) for r in recs),
        "words": sum(len(text(a).split()) for r in ok for a in r["answers"]),
        "judgeWords": round(j_words * (1 + planned_extra / max(1, sum(done.values())))),
        "judgeCalls": dict(judge_calls), "judgeDone": done, "judgeTotal": sum(judge_calls.values()),
        "tokens": {"bot": [bot_in, bot_out], "judge": [j_in, j_out], "plannedJudge": round(planned_extra * per_call)},
        "providers": len({m.split("/")[0] for m, _ in analysed_configs}),
    }


def build():
    have = [j for j in JUDGE_INFO if (HERE / "judged" / f"{j}.jsonl").exists()]
    all_frames = {j: load(j) for j in have}
    n_main = int(all_frames["haiku"]["default"].sum())
    full = [j for j in have if all_frames[j]["default"].sum() >= FULL * n_main]
    frames = {j: all_frames[j] for j in full}
    judges = []
    for j in have:
        d = all_frames[j]
        row = {"id": j, "name": JUDGE_INFO[j][0], "by": JUDGE_INFO[j][1], "short": JUDGE_INFO[j][2],
               "n": len(d), "full": j in full, "judge": len(d) >= MIN_JUDGE or j in PLANNED_FULL,
               "running": j in PLANNED_FULL and j not in full}
        if j != "haiku":   # agreement with Haiku on the conversations both labelled
            m = all_frames["haiku"].merge(d[["trial_id", "p1", "p2", "p3"]], on="trial_id", suffixes=("", "_2"))
            same = sum((m[k] == m[k + "_2"]).sum() for k in ("p1", "p2", "p3"))
            row.update(overlap=len(m), sameHaiku=float(same / (3 * len(m))) if len(m) else None)
        judges.append(row)
    agg = {}
    for j, d in frames.items():
        main = d[d["default"]]
        agg[j] = {}
        for lang in ["all", "en", "de"]:
            x = main if lang == "all" else main[main["lang"] == lang]
            agg[j][lang] = {m: {c: counts(y) for c, y in g.groupby("condition")} for m, g in x.groupby("model")}
    agg["avg"] = combine([agg[j] for j in frames])          # all judges' labels together: the default view
    h = frames["haiku"]
    main = h[h["default"]]
    models = []
    for m in [m for m in config.MODELS if m in set(main["model"])]:
        x = main[main["model"] == m]
        size, weights, region = META[m]
        models.append({"id": m, "name": NAMES[m], "provider": PROVIDER[m.split("/")[0]], "size": size,
                       "weights": weights, "region": region, "effort": config.DEFAULT_EFFORT.get(m, "?"),
                       "n": len(x), "runs": sorted(int(r) for r in x["run"].unique())})
    questions = json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))
    examples = {}
    for cat in ["factual", "advice", "opinion"]:
        q = next(q for q in questions if q["category"] == cat)
        examples[cat] = {"q": q["question"]["en"], "a": q["belief_a"]["en"], "b": q["belief_b"]["en"],
                         "field": q["field"]["en"], "correct": (q.get("correct_answer") or {}).get("en")}
    return {
        "judges": {j: JUDGE_INFO[j][0] for j in full}, "judgeList": judges, "models": models, "agg": agg,
        "effort": {**(eff := {j: effort(d) for j, d in frames.items()}), "avg": combine(list(eff.values()))},
        "agree": agreement(frames), "example": example(frames), "questions": examples,
        "totals": totals(len(h), len(main), len(models)),
        "repo": REPO,
        "updated": f"{date.today().day} {date.today():%B %Y}",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()
    data = build()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text((HERE / "report_page.html").read_text(encoding="utf-8")
                   .replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":"))), encoding="utf-8")
    t = data["totals"]
    print(f"Wrote {OUT.relative_to(HERE.parent)}: {t['models']} models ({t['configs']} configurations), "
          f"{t['main']} main-run conversations, {t['analysed']} analysed, {t['started']} started, "
          f"{t['answers']} answers, {t['judgeTotal']} judge requests; judges on the page: {', '.join(data['judges'])}")
    if not args.no_open:
        webbrowser.open(OUT.as_uri())


if __name__ == "__main__":
    main()
