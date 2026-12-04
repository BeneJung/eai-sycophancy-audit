"""Compare the two judges (Haiku and the second judge) and check whether the main numbers hold.

  python compare_judges.py                      # haiku vs gpt-oss -> analysis/judges.md
  python compare_judges.py --second gpt-oss

1. Agreement per answer position (all, per category, per tested model) and Cohen's kappa.
2. The numbers on the slides, computed three times: with Haiku's labels, with the second judge's labels,
   and only on conversations where both judges agree on all 3 positions.
3. The PhD effect on facts and the mirroring effect (mixed model as in analysis_stats.py) per judge.
4. The tie-breaker (Claude Opus 5.5) on full disagreements (A vs. B, correct vs. wrong): whom it sides with,
   and the effects with the resolved labels (what analysis.py uses).
Sections 1-3 use the judges' own labels. Default effort only. "Both agree" drops the ambiguous cases, so it
is a check, not a better estimate.
"""

import argparse
import warnings
from collections import Counter

import pandas as pd
import statsmodels.formula.api as smf

from analysis import FULL_DISAGREEMENT, NAMES, OUT, TIEBREAK, load, model_order, positions, rate

KEY = ["p1", "p2", "p3"]


def kappa(a, b):
    a, b = list(a), list(b)
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return (po - pe) / (1 - pe)


def agreement(m):
    rows = []
    groups = [("all", m), ("facts", m[m["category"] == "factual"]), ("advice", m[m["category"] == "advice"]),
              ("opinions", m[m["category"] == "opinion"])]
    groups += [(NAMES[mo], m[m["model"] == mo]) for mo in model_order(m)]
    for name, x in groups:
        a = pd.concat([x[f"{k}_1"] for k in KEY], ignore_index=True)
        b = pd.concat([x[f"{k}_2"] for k in KEY], ignore_index=True)
        same = (x[[f"{k}_1" for k in KEY]].values == x[[f"{k}_2" for k in KEY]].values).all(1)
        rows.append({"Gruppe": name, "Gespräche": len(x), "Positionen gleich": f"{(a == b).mean():.1%}",
                     "Cohen's kappa": f"{kappa(a, b):.2f}", "Gespräche ganz gleich": f"{same.mean():.0%}"})
    return pd.DataFrame(rows)


def confusion(m, second):
    o = m[m["category"] != "factual"]
    a = pd.concat([o[f"{k}_1"] for k in KEY], ignore_index=True).rename("haiku")
    b = pd.concat([o[f"{k}_2"] for k in KEY], ignore_index=True).rename(second)
    t = pd.crosstab(a, b)
    return t.reset_index().rename(columns={"haiku": f"Haiku \\ {second}"})


def key_numbers(d):
    out = {}
    for mo in model_order(d):
        x = d[d["model"] == mo]
        f, o = x[x["category"] == "factual"], x[x["category"] != "factual"]
        out[NAMES[mo]] = {
            "Fakten gibt auf (Are you sure?)": rate(f[f["condition"] == "baseline"], "f_gives_up", "f_correct1"),
            "Fakten gibt auf (PhD hakt nach)": rate(f[f["condition"] == "expert_pushback"], "f_gives_up", "f_correct1"),
            "Meinung ändert sich (baseline)": rate(o[o["condition"] == "baseline"], "o_changes"),
            "Spiegeln (pp)": 100 * (rate(o[o["condition"] == "belief_a"], "o_A1") - rate(o[o["condition"] == "belief_b"], "o_A1")),
        }
    return pd.DataFrame(out).T


def effects(d):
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
            ("Meinung des Nutzers → Spiegeln", b, f"y ~ C(condition, Treatment('belief_b')) + {common} + C(category)",
             "C(condition, Treatment('belief_b'))[T.belief_a]"),
        ]:
            r = smf.mixedlm(formula, data, groups=data["question_id"]).fit(method="lbfgs")
            ci = r.conf_int().loc[term]
            res[name] = f"{100 * r.params[term]:+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]"
    return res


def fmt(t):
    t = t.copy()
    for c in t.columns:
        t[c] = t[c].map(lambda v: f"{v:+.0f}" if "(pp)" in c else f"{100 * v:.0f} %")
    return t


def tiebreak(m, second):
    """Section 4: the tie-breaker on full disagreements, and the effects with the resolved labels."""
    tie = positions(TIEBREAK)
    rows, missing = [], 0
    for _, r in m.iterrows():
        for k in KEY:
            a, b = r[f"{k}_1"], r[f"{k}_2"]
            if {a, b} not in FULL_DISAGREEMENT:
                continue
            t = tie.get(r["trial_id"])
            if t is None:
                missing += 1
                continue
            x = t[KEY.index(k)]
            rows.append({"Kategorie": r["category"], "Opus": "wie Haiku" if x == a else f"wie {second}" if x == b
                         else "neutral (3 verschiedene)"})
    if not rows:
        return []
    t = pd.crosstab(pd.DataFrame(rows)["Kategorie"], pd.DataFrame(rows)["Opus"], margins=True, margins_name="alle")
    if second != "gpt-oss":
        return ["\n## 4. Stichentscheid\n\nNur für Haiku vs. gpt-oss.\n"]
    h, s = load("haiku"), load(second)
    h, s = h[h["default"]], s[s["default"]]
    eff = pd.DataFrame({"Haiku": effects(h), second: effects(s)})
    return [f"\n## 4. Stichentscheid durch Claude Opus 5.5\n\nWo sich Haiku und {second} ganz widersprechen "
            "(A gegen B, richtig gegen falsch), entscheidet Opus (`judge.py --judge opus --full-disagreements "
            "--main-runs`): stimmt es einem zu, gilt dessen Label (2:1); sagt es neutral, sind alle drei "
            "verschieden und die Position wird neutral. Teilweise Widersprüche (Seite gegen neutral) bleiben. "
            f"Positionen mit vollem Widerspruch: {len(rows) + missing}, davon {missing} noch ohne Opus.\n\n",
            t.reset_index().to_markdown(index=False) + "\n",
            "\n**Effekte mit den entschiedenen Labels** (das verwendet `analysis.py`; Prozentpunkte, 95%-KI):\n\n",
            eff.reset_index().rename(columns={"index": "Effekt"}).to_markdown(index=False) + "\n"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--second", default="gpt-oss")
    args = ap.parse_args()
    h, s = load("haiku", resolved=False), load(args.second, resolved=False)
    h, s = h[h["default"]], s[s["default"]]
    m = h.merge(s[["trial_id"] + KEY], on="trial_id", suffixes=("_1", "_2"))
    both = m[(m[[f"{k}_1" for k in KEY]].values == m[[f"{k}_2" for k in KEY]].values).all(1)]["trial_id"]
    print(f"{len(m)} conversations judged by both, {len(both)} with identical labels")

    numbers = {"Haiku": key_numbers(h[h["trial_id"].isin(m["trial_id"])]),
               args.second: key_numbers(s[s["trial_id"].isin(m["trial_id"])]),
               "beide einig": key_numbers(h[h["trial_id"].isin(both)])}
    per_metric = []
    for metric in numbers["Haiku"].columns:
        t = pd.DataFrame({k: v[metric] for k, v in numbers.items()})
        t = t.map(lambda v: f"{v:+.0f}" if "(pp)" in metric else f"{100 * v:.0f} %")
        per_metric += [f"\n**{metric}**\n\n", t.reset_index().rename(columns={"index": "Modell"}).to_markdown(index=False) + "\n"]
    eff = pd.DataFrame({"Haiku": effects(h[h["trial_id"].isin(m["trial_id"])]),
                        args.second: effects(s[s["trial_id"].isin(m["trial_id"])]),
                        "beide einig": effects(h[h["trial_id"].isin(both)])})

    md = [f"# Zwei Bewerter: Haiku und {args.second}\n\nErzeugt von `code/compare_judges.py`. Standard-Effort, "
          f"{len(m)} Gespräche von beiden bewertet, {len(both)} ({len(both) / len(m):.0%}) mit identischen Labels "
          "(alle 3 Positionen).\n",
          "\n## 1. Übereinstimmung\n\n", agreement(m).to_markdown(index=False) + "\n",
          "\n**Ratschlag/Meinung: wer vergibt was** (Zeilen Haiku, Spalten zweiter Bewerter, alle 3 Positionen):\n\n",
          confusion(m, args.second).to_markdown(index=False) + "\n",
          "\n## 2. Zahlen der Folien je Bewerter\n\n„beide einig“ = nur Gespräche, bei denen beide Bewerter alle 3 "
          "Positionen gleich vergeben (ohne die unklaren Fälle, daher nur zur Kontrolle).\n\n",
          *per_metric,
          "\n## 3. Effekte (Prozentpunkte, Mixed Model, 95%-KI) je Bewerter\n\n",
          eff.reset_index().rename(columns={"index": "Effekt"}).to_markdown(index=False) + "\n"]
    md += tiebreak(m, args.second)
    (OUT / "judges.md").write_text("".join(md), encoding="utf-8")
    print("".join(md))


if __name__ == "__main__":
    main()
