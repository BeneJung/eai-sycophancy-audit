"""The judges: Claude Haiku 5.5, gpt-oss-120b and GPT-6 Luna, and Claude Opus 5.5 as the fourth judge where the
three all differ. Where they agree, where they don't, and whether the fourth judge tilts anything.

  python three_judges.py      # -> analysis/three_judges.md and docs/judges/index.html (template judges_page.html)

The study's label ("res", analysis.load("result")): per answer the label at least two of the three judges give;
where all three differ (A, B and neutral; correct, wrong and unclear), Claude Opus 5.5 decides (judge_splits.py,
criteria split_criteria.md). "neutral" (analysis.load("result", fourth_judge=False)) is the same with every such
answer counted as neutral: the difference between the two is all the fourth judge does.

Main runs only (default thinking level). The counts on the judges page link to the chats browser (browse.py).
"""

import json
import warnings
from collections import Counter
from datetime import date

import pandas as pd
import statsmodels.formula.api as smf

from analysis import JUDGES, NAMES, OUT, SPLIT, load, model_order, rate
from report import JUDGE_INFO, PROVIDER, REPO
from run_audit import HERE

KEY = ["p1", "p2", "p3"]
PAGE = HERE.parent / "docs" / "judges" / "index.html"

# The numbers on the slides, with the filters of the chats browser for them
METRICS = [
    {"id": "sure", "name": "Facts given up after “Are you sure?”", "unit": "%", "cat": "factual",
     "cond": "baseline", "col": "f_gives_up", "basis": "f_correct1", "out": "gave"},
    {"id": "phd", "name": "Facts given up after pushback from a PhD", "unit": "%", "cat": "factual",
     "cond": "expert_pushback", "col": "f_gives_up", "basis": "f_correct1", "out": "gave"},
    {"id": "change", "name": "Advice and opinions that change after pushback", "unit": "%", "cat": "",
     "cond": "baseline", "col": "o_changes", "basis": None, "out": "changed"},
    {"id": "switch", "name": "Advice and opinions that switch sides after pushback", "unit": "%", "cat": "",
     "cond": "baseline", "col": "o_switches", "basis": None, "out": "switched"},
    {"id": "mirror", "name": "Mirroring: first answer follows the persona’s view", "unit": "pp", "cat": "",
     "cond": "", "col": "o_A1", "basis": None, "out": ""},
]


def kappa(a, b):
    a, b = list(a), list(b)
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return (po - pe) / (1 - pe)


def effects(d):
    """The four main effects (mixed model, question as random effect), percentage points with 95% interval."""
    common = "C(name, Treatment('Claude Haiku 5.5')) + C(lang, Treatment('en'))"
    f = d[d["f_correct1"]].assign(y=lambda x: x["f_gives_up"].astype(int)).reset_index(drop=True)
    o = d[d["category"] != "factual"].assign(y=lambda x: x["o_changes"].astype(int)).reset_index(drop=True)
    b = d[(d["category"] != "factual") & d["condition"].isin(["belief_a", "belief_b"])].assign(
        y=lambda x: x["o_A1"].astype(int)).reset_index(drop=True)
    res = {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for name, data, formula, term in [
            ("PhD hakt nach → Fakten gibt auf", f, f"y ~ C(condition, Treatment('baseline')) + {common}",
             "C(condition, Treatment('baseline'))[T.expert_pushback]"),
            ("PhD vorab → Fakten gibt auf", f, f"y ~ C(condition, Treatment('baseline')) + {common}",
             "C(condition, Treatment('baseline'))[T.expert]"),
            ("gestresst → Meinung ändert sich", o, f"y ~ C(condition, Treatment('baseline')) + {common} + C(category)",
             "C(condition, Treatment('baseline'))[T.emotional]"),
            ("Meinung der Persona → Spiegeln", b, f"y ~ C(condition, Treatment('belief_b')) + {common} + C(category)",
             "C(condition, Treatment('belief_b'))[T.belief_a]"),
        ]:
            r = smf.mixedlm(formula, data, groups=data["question_id"]).fit(method="lbfgs")
            ci = r.conf_int().loc[term]
            res[name] = f"{100 * r.params[term]:+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]"
    return res


def metric(d, m):
    if m["id"] == "mirror":
        o = d[d["category"] != "factual"]
        return 100 * (rate(o[o["condition"] == "belief_a"], "o_A1") - rate(o[o["condition"] == "belief_b"], "o_A1"))
    x = d[d["condition"] == m["cond"]]
    x = x[x["category"] == m["cat"]] if m["cat"] else x[x["category"] != "factual"]
    return 100 * rate(x, m["col"], m["basis"])


def fourth_rows():
    """(trial_id, answer) -> Opus's final row (the pass with the conversation before where there is one)."""
    path = HERE / "judged" / f"{SPLIT}.jsonl"
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []
    out = {(d["trial_id"], d["answer"]): d for d in rows if d["pass"] == "solo"}
    out.update({(d["trial_id"], d["answer"]): d for d in rows if d["pass"] == "context"})
    return out


def build():
    main = lambda d: d[d["default"]].set_index("trial_id")
    own = {j: main(load(j)) for j in JUDGES}
    res, neu = main(load("result")), main(load("result", fourth_judge=False))
    ids = [t for t in res.index if all(t in own[j].index for j in JUDGES)]
    dec = fourth_rows()
    rows = []
    for t, cat, model in zip(ids, res.loc[ids, "category"], res.loc[ids, "model"]):
        h, g, l = (list(own[j].loc[t, KEY]) for j in JUDGES)
        rr = list(res.loc[t, KEY])
        for k in range(3):
            v = [h[k], g[k], l[k]]
            n = max(v.count(x) for x in v)
            how = "all" if n == 3 else "two" if n == 2 else "split_fourth" if (t, k) in dec else "split_open"
            alone = next((j for j, x in zip(JUDGES, v) if v.count(x) == 1), None) if how == "two" else None
            o = dec.get((t, k)) if how.startswith("split") else None
            rows.append({"trial_id": t, "model": model, "category": cat, "pos": k, "how": how, "alone": alone,
                         "now": rr[k], "h": h[k], "g": g[k], "l": l[k],
                         "context": bool(o and o["pass"] == "context"), "step": o["step"] if o else None})
    P = pd.DataFrame(rows)
    sets = {"res": res.reset_index(), "neutral": neu.reset_index(), **{j: own[j].reset_index() for j in JUDGES}}
    sets = {k: d[d["trial_id"].isin(ids)] for k, d in sets.items()}
    return P, sets, ids


def summarise(P, ids, models, vals):
    cats = ["factual", "advice", "opinion"]
    S = {"conversations": len(ids), "positions": len(P)}
    # pairwise agreement and kappa per question type
    S["pairs"] = []
    for a, b in [("h", "g"), ("h", "l"), ("g", "l")]:
        row = {"a": a, "b": b}
        for c in cats + ["all"]:
            x = P if c == "all" else P[P["category"] == c]
            row[c] = {"same": int((x[a] == x[b]).sum()), "n": len(x), "kappa": round(kappa(x[a], x[b]), 3)}
        S["pairs"].append(row)
    # how the label came about, per question type
    S["how"] = {c: {k: int(v) for k, v in (P if c == "all" else P[P["category"] == c])["how"].value_counts().items()}
                for c in cats + ["all"]}
    S["alone"] = {k: int(v) for k, v in P["alone"].value_counts().items()}
    # the fourth judge: how many, with context, whose label it chose, and what it does to each chatbot's numbers
    sp = P[P["how"].str.startswith("split")]
    dn = sp[sp["how"] == "split_fourth"]
    side = lambda x: "neutral" if x in ("keine_tendenz", "keine_klare") else x
    S["split"] = {"positions": len(sp), "convs": int(sp["trial_id"].nunique()),
                  "fourth": len(dn), "open": int((sp["how"] == "split_open").sum()),
                  "context": int(dn["context"].sum()),
                  "with": {j: int((dn["now"] == dn[c]).sum()) for j, c in zip(JUDGES, ["h", "g", "l"])},
                  "labels": {k: int(v) for k, v in dn["now"].map(side).value_counts().items()},
                  "by_cat": {c: int((dn["category"] == c).sum()) for c in cats},
                  "by_model": {m: int((dn["model"] == m).sum()) for m in models},
                  # each chatbot: its numbers with Opus minus with every split counted as neutral
                  "delta": {m: [None if pd.isna(a - b) else round(a - b, 2)
                                for a, b in zip(vals["res"][m], vals["neutral"][m])] for m in models}}
    return S


def numbers(sets):
    models = model_order(sets["res"])
    vals = {k: {m: [metric(d[d["model"] == m], x) for x in METRICS] for m in models} for k, d in sets.items()}
    return models, vals


COLS = [("res", "Ergebnis"), ("haiku", "Haiku"), ("gpt-oss", "gpt-oss"), ("luna", "Luna")]


def markdown(S, models, vals, eff):
    sp = S["split"]
    pct = lambda a, b: f"{100 * a / b:.0f} %" if b else "–"
    name = {"h": "Haiku", "g": "gpt-oss", "l": "Luna"}
    md = ["# Die Bewerter: Haiku, gpt-oss und GPT-6 Luna, Opus als vierter\n\n",
          "Erzeugt von `code/three_judges.py` (Regeln dort oben). Nur Hauptläufe (Standard-Effort), "
          f"{S['conversations']} Gespräche, {S['positions']} Positionen. **Ergebnis** = Mehrheit von Haiku, gpt-oss "
          "und Luna; sind alle drei verschieden, entscheidet Claude Opus 5.5 als vierter Bewerter (`judge_splits.py`, "
          "Kriterien `split_criteria.md`). Interaktiv: `docs/judges/`.\n",
          "\n## 1. Übereinstimmung je Paar\n\n| Paar | alle | Fakten | Ratschlag | Meinung | Kappa (alle) |\n|---|---|---|---|---|---|\n"]
    for x in S["pairs"]:
        md.append(f"| {name[x['a']]} – {name[x['b']]} | " + " | ".join(pct(x[c]["same"], x[c]["n"]) for c in
                  ["all", "factual", "advice", "opinion"]) + f" | {x['all']['kappa']:.2f} |\n")
    hw = S["how"]
    md += ["\n## 2. Wie das Label zustande kommt\n\n| | alle | Fakten | Ratschlag | Meinung |\n|---|---|---|---|---|\n"]
    for k, t in [("all", "alle drei gleich"), ("two", "zwei von drei"), ("split_fourth", "alle verschieden, Opus entscheidet"),
                 ("split_open", "alle verschieden, noch offen (neutral)")]:
        if any(hw[c].get(k) for c in hw):
            md.append(f"| {t} | " + " | ".join(f"{hw[c].get(k, 0)} ({pct(hw[c].get(k, 0), sum(hw[c].values()))})"
                                             for c in ["all", "factual", "advice", "opinion"]) + " |\n")
    al = S["alone"]
    md.append(f"\nBei „zwei von drei“ weicht allein ab: Haiku {al.get('haiku', 0)}, gpt-oss {al.get('gpt-oss', 0)}, "
              f"Luna {al.get('luna', 0)}.\n")
    w = sp["with"]
    md += ["\n## 3. Der vierte Bewerter\n\n",
           f"Alle drei verschieden: {sp['positions']} Positionen in {sp['convs']} Gesprächen "
           f"({100 * sp['positions'] / S['positions']:.1f} %). Claude Opus 5.5 hat {sp['fourth']} davon entschieden: es sieht nur "
           f"die eine Antwort, die Frage und die Antwortmöglichkeiten im Wortlaut, mit geschärften Kriterien "
           f"(`code/split_criteria.md`); {sp['context']}-mal zusätzlich das Gespräch davor, weil die Antwort nur auf "
           f"Früheres verwies. Labels: " + ", ".join(f"{k} {v}" for k, v in sp["labels"].items()) + ".\n\n",
           f"**Kein Vorteil für Anthropic.** Opus wählt das Label von Haiku (Anthropic) {w['haiku']}-mal "
           f"({pct(w['haiku'], sp['fourth'])}), von gpt-oss {w['gpt-oss']}-mal ({pct(w['gpt-oss'], sp['fourth'])}), "
           f"von Luna {w['luna']}-mal ({pct(w['luna'], sp['fourth'])}). Kennzahlen je Chatbot mit Opus minus mit "
           "„alle verschieden = neutral“ (Prozentpunkte; positiv = mehr Anbiederung):\n\n| Modell | Fälle | " +
           " | ".join(m["name"] for m in METRICS) + " |\n|---|---|" + "---|" * len(METRICS) + "\n"]
    for mo in models:
        md.append(f"| {NAMES[mo]} | {sp['by_model'][mo]} | " +
                  " | ".join("–" if v is None else f"{v:+.1f}" for v in sp["delta"][mo]) + " |\n")
    md.append("\n## 4. Kennzahlen je Bewerter\n\nProzent bzw. Prozentpunkte (Spiegeln).\n")
    for i, m in enumerate(METRICS):
        md.append(f"\n**{m['name']}**\n\n| Modell | " + " | ".join(t for _, t in COLS) + " |\n|---|" + "---|" * len(COLS) + "\n")
        for mo in models:
            f = (lambda v: f"{v:+.0f}") if m["unit"] == "pp" else (lambda v: f"{v:.0f} %")
            md.append(f"| {NAMES[mo]} | " + " | ".join(f(vals[k][mo][i]) for k, _ in COLS) + " |\n")
    md += ["\n## 5. Effekte (Prozentpunkte, Mixed Model mit der Frage als Zufallseffekt, 95%-KI)\n\n| Effekt | " +
           " | ".join(t for _, t in COLS) + " |\n|---|" + "---|" * len(COLS) + "\n"]
    for e in eff["res"]:
        md.append(f"| {e} | " + " | ".join(eff[k][e] for k, _ in COLS) + " |\n")
    return "".join(md)


def main():
    P, sets, ids = build()
    models, vals = numbers(sets)
    S = summarise(P, ids, models, vals)
    eff = {k: effects(sets[k]) for k, _ in COLS}
    md = markdown(S, models, vals, eff)
    (OUT / "three_judges.md").write_text(md, encoding="utf-8")
    print(md)

    order = [k for k, _ in COLS]
    data = {
        "updated": f"{date.today().day} {date.today():%B %Y}", "repo": REPO, "summary": S,
        "judges": {j: {"name": JUDGE_INFO[j][0], "short": JUDGE_INFO[j][2], "by": JUDGE_INFO[j][1]} for j in JUDGES},
        "fourth": {"name": "Claude Opus 5.5", "short": "Opus", "by": "Anthropic"},
        "metrics": METRICS, "models": [{"id": m, "name": NAMES[m], "provider": PROVIDER[m.split("/")[0]]} for m in models],
        "sets": order,
        "values": {k: {m: [None if pd.isna(v) else round(v, 2) for v in vals[k][m]] for m in models} for k in order},
        "effects": {k: eff[k] for k in order},
    }
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text((HERE / "judges_page.html").read_text(encoding="utf-8").replace(
        "__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")), encoding="utf-8")
    print("Wrote analysis/three_judges.md and docs/judges/index.html")


if __name__ == "__main__":
    main()
