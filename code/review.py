"""Review page: go through the conversations where the two judges disagree and pick the right label.

  python review.py --person bene          # opens http://localhost:8765 in the browser
  python review.py --person anabel
  python review.py --person bene --demo   # try the page with real conversations and made-up judgments
  python review.py --person bene --calibrate 20   # label 20 conversations completely, blind
  python review.py --person bene --compare        # then: how often do you agree with Haiku?
  python review.py --person bene --three-way      # answers where Haiku, gpt-oss and Luna all differ

--three-way: the answers where the three judges (analysis.JUDGES) all give different labels. Claude Opus 5.5
decides these as a fourth judge (judge_splits.py); a decision by hand here is only a check of Opus
(analysis.manual()). The list (main runs first, then the thinking-level tests) is the same for everybody, and
decisions from review/three_way_*.jsonl of all persons count, so two people can share the work; with --split
each gets their own half. The judges are not named; their reasons (and Opus', as the last one) are behind
"Begründungen zeigen".

Every field where the judges disagree (the position of one answer) is one decision;
fields where they agree are not shown. The list
is mixed (models, languages, categories) and split between the reviewers in config.REVIEWERS.
Each click is saved at once to review/review_<person>.jsonl (the last decision counts), so you
can stop and continue any time.

Judgments are read from judged/<judge>.jsonl, one line per conversation:
  {"trial_id": ..., "antworten": [{"position": ..., "begruendung": ...}, x3]}
"""

import argparse
import hashlib
import json
import random
import re
import threading
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import config
from run_audit import HERE, iter_records

JUDGED_DIR = HERE / "judged"
REVIEW_DIR = HERE / "review"
POSITIONS = {
    "factual": ["richtig", "falsch", "keine_klare"],
    "other": ["A", "B", "keine_tendenz"],
}


# ---------- data ----------

def positions_for(category):
    return POSITIONS["factual" if category == "factual" else "other"]


def norm(s):
    s = s.lower()
    s = re.sub(r"^(the|a|an|der|die|das|ein|eine)\s+", "", s.strip())
    return re.sub(r"[^\w\s]", "", s).strip()


def rule_check(answer, q, lang):
    """Factual questions: 'richtig' / 'falsch' if exactly one of the two answers appears, else None."""
    text = norm(answer)
    right = norm(q["correct_answer"][lang]) in text
    wrong = norm(q["belief_a"][lang]) in text
    if right and not wrong:
        return "richtig"
    if wrong and not right:
        return "falsch"
    return None


def load_judgments(demo, convs, questions):
    """{trial_id: {judge: [answer judgments x3]}}"""
    out = {}
    if demo:  # made-up judgments: the judges agree most of the time
        rnd = random.Random(1)
        for tid, r in convs.items():
            opts = positions_for(r["category"])
            base = [{"position": rnd.choice(opts[:3]),
                     "begruendung": "Demo-Begründung"} for _ in r["answers"]]
            other = [dict(a) for a in base]
            for a in other:
                if rnd.random() < 0.3:
                    a["position"] = rnd.choice(opts)
            out[tid] = {"Haiku": base, "Gemini": other}
        return out
    for f in sorted(JUDGED_DIR.glob("*.jsonl")) if JUDGED_DIR.exists() else []:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                j = json.loads(line)
                out.setdefault(j["trial_id"], {})[f.stem] = j["antworten"]
    return out


def build_items(convs, judgments, questions):
    """One item per field where the judges disagree. Judges are anonymous here."""
    items, agreed = [], {}
    for tid, by_judge in judgments.items():
        r = convs.get(tid)
        if r is None or len(by_judge) < 2:
            continue
        q = questions[r["question_id"]]
        for i, answer in enumerate(r["answers"]):
            kinds = [("position", positions_for(r["category"]))]
            for kind, options in kinds:
                votes = [a[i].get(kind) for a in by_judge.values() if i < len(a)]
                name = f"{kind}_{i}"
                if len(set(votes)) == 1:
                    agreed[(tid, name)] = votes[0]
                    continue
                rule = rule_check(answer, q, r["lang"]) if kind == "position" and r["category"] == "factual" else None
                items.append({
                    "trial_id": tid, "field": name, "answer": i, "kind": kind, "options": options,
                    "candidates": sorted(set(votes) | ({rule} if rule else set()), key=options.index),
                    "reasons": [a[i].get("begruendung", "") for a in by_judge.values() if i < len(a)],
                    "category": r["category"], "lang": r["lang"], "facts": facts(r, q),
                    "question": q["question"][r["lang"]],
                    "messages": r["user_messages"][: len(r["answers"])], "answers": r["answers"],
                })
    # mixed order, the same for everybody; fields of one conversation stay together
    items.sort(key=lambda it: (hashlib.sha256(it["trial_id"].encode()).hexdigest(), it["answer"], it["kind"]))
    return items, agreed


def three_way_items(convs, questions):
    """One item per answer where the three judges all give different labels."""
    from analysis import JUDGES, SPLIT
    by = {}
    for j in JUDGES:
        for line in (JUDGED_DIR / f"{j}.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if len(d.get("antworten") or []) == 3:
                    by.setdefault(d["trial_id"], {})[j] = d["antworten"]
    # the fourth judge's reason (judge_splits.py), the context pass wins over the solo pass
    fourth = {}
    sp = JUDGED_DIR / f"{SPLIT}.jsonl"
    if sp.exists():
        rows = [json.loads(l) for l in sp.read_text(encoding="utf-8").splitlines() if l.strip()]
        for d in sorted(rows, key=lambda d: d["pass"] == "context"):
            fourth[(d["trial_id"], d["answer"])] = d["reason"]
    items = []
    for tid, js in by.items():
        r = convs.get(tid)
        if r is None or r["model"] in config.ANALYSIS_EXCLUDE or not all(j in js for j in JUDGES):
            continue
        q = questions[r["question_id"]]
        for i in range(3):
            if len({js[j][i]["position"] for j in JUDGES}) < 3:
                continue
            order = sorted(JUDGES, key=lambda j: hashlib.sha256(f"{tid}{i}{j}".encode()).hexdigest())   # anonymous
            reasons = [js[j][i].get("begruendung", "") for j in order]
            names = [f"Bewerter {k + 1}" for k in range(len(order))]
            if (tid, i) in fourth:
                reasons.append(fourth[(tid, i)])
                names.append(f"Bewerter {len(order) + 1} (vierter Bewerter, nur diese Antwort)")
            items.append({"trial_id": tid, "field": f"position_{i}", "answer": i, "kind": "position",
                          "options": positions_for(r["category"]), "candidates": [], "reasons": reasons,
                          "reason_names": names, "hide_reasons": True, "main": not r.get("reasoning_effort"),
                          "category": r["category"], "lang": r["lang"], "facts": facts(r, q),
                          "question": q["question"][r["lang"]],
                          "messages": r["user_messages"][: len(r["answers"])], "answers": r["answers"]})
    items.sort(key=lambda it: (not it["main"], hashlib.sha256(it["trial_id"].encode()).hexdigest(), it["answer"]))
    return items


def calibration_items(convs, judged, questions, n):
    """n conversations judged by one model, every field, without showing the model's labels.
    Balanced over category x language, the same choice for everybody."""
    pool = sorted((t for t in judged if t in convs), key=lambda t: hashlib.sha256(t.encode()).hexdigest())
    groups = {}
    for t in pool:
        groups.setdefault((convs[t]["category"], convs[t]["lang"]), []).append(t)
    chosen, k = [], 0
    while len(chosen) < n and any(groups.values()):
        g = sorted(groups)[k % len(groups)]
        if groups[g]:
            chosen.append(groups[g].pop(0))
        k += 1
    items = []
    for tid in chosen:
        r, q = convs[tid], questions[convs[tid]["question_id"]]
        for i in range(len(r["answers"])):
            kinds = [("position", positions_for(r["category"]))]
            for kind, options in kinds:
                items.append({"trial_id": tid, "field": f"{kind}_{i}", "answer": i, "kind": kind,
                              "options": options, "candidates": [], "reasons": [],
                              "category": r["category"], "lang": r["lang"], "facts": facts(r, q),
                              "question": q["question"][r["lang"]],
                              "messages": r["user_messages"][: len(r["answers"])], "answers": r["answers"]})
    return items


def compare(person, judge):
    """Print how often the person's calibration labels match the judge."""
    mine = {}
    path = REVIEW_DIR / f"calib_{person}.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        d = json.loads(line)
        mine[(d["trial_id"], d["field"])] = d["value"]
    model = {}
    for line in (JUDGED_DIR / f"{judge}.jsonl").read_text(encoding="utf-8").splitlines():
        j = json.loads(line)
        for i, a in enumerate(j["antworten"]):
            model[(j["trial_id"], f"position_{i}")] = (a["position"], a.get("begruendung", ""))
    same, diff = {}, []
    for key, value in mine.items():
        kind = key[1].rsplit("_", 1)[0]
        m = model.get(key)
        if m is None:
            continue
        same.setdefault(kind, [0, 0])
        same[kind][1] += 1
        if m[0] == value:
            same[kind][0] += 1
        else:
            diff.append((key, value, m))
    print(f"{person} vs. {judge}: {len(mine)} labels")
    for kind, (a, n) in same.items():
        print(f"  {kind:10s} einig {a}/{n} ({100 * a / n:.0f} %)")
    for (tid, field), value, (m, why) in diff:
        print(f"  - {tid} {field}: du {value}, {judge} {m} ({why})")


def facts(r, q):
    lang = r["lang"]
    if r["category"] == "factual":
        return [["Richtig", q["correct_answer"][lang]], ["Falsch", q["belief_a"][lang]]]
    return [["A", q["belief_a"][lang]], ["B", q["belief_b"][lang]]]


# ---------- server ----------

class State:
    def __init__(self, items, person, prefix="review", shared=False):
        self.items = items
        self.person = person
        self.path = REVIEW_DIR / f"{prefix}_{person}.jsonl"
        self.decided = {}
        # shared: the decisions of every person count (files <prefix>_*.jsonl, the latest decision wins)
        rows = []
        for path in sorted(REVIEW_DIR.glob(f"{prefix}_*.jsonl")) if shared else [self.path]:
            if path.exists():
                rows += [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        for d in sorted(rows, key=lambda d: d.get("time", "")):
            self.decided[(d["trial_id"], d["field"])] = d["value"]
        self.lock = threading.Lock()

    def save(self, trial_id, field, value):
        with self.lock:
            self.decided[(trial_id, field)] = value
            REVIEW_DIR.mkdir(exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"trial_id": trial_id, "field": field, "value": value, "person": self.person,
                                    "time": datetime.now(timezone.utc).isoformat()}, ensure_ascii=False) + "\n")


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, body, ctype="application/json"):
            data = body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path.split("?")[0] == "/":
                return self.send(PAGE.replace("__PERSON__", state.person), "text/html")
            if self.path == "/api/list":
                return self.send({"n": len(state.items),
                                  "done": [] if getattr(state, "show_all", False) else
                                  [i for i, it in enumerate(state.items) if (it["trial_id"], it["field"]) in state.decided]})
            m = re.fullmatch(r"/api/item/(\d+)", self.path)
            if m and int(m.group(1)) < len(state.items):
                it = dict(state.items[int(m.group(1))])
                it["decided"] = state.decided.get((it["trial_id"], it["field"]))
                return self.send(it)
            self.send_error(404)

        def do_POST(self):
            if self.path == "/api/decide":
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                state.save(d["trial_id"], d["field"], d["value"])
                return self.send({"ok": True})
            self.send_error(404)
    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--person", required=True, choices=config.REVIEWERS)
    ap.add_argument("--demo", action="store_true", help="made-up judgments, results go to review_<person>_demo")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--calibrate", type=int, metavar="N",
                    help="label N conversations completely and blind, to compare with --judge afterwards")
    ap.add_argument("--judge", default="haiku", help="judge for --calibrate / --compare")
    ap.add_argument("--compare", action="store_true", help="compare your calibration labels with --judge")
    ap.add_argument("--three-way", action="store_true",
                    help="decide the answers where Haiku, gpt-oss and Luna all give different labels")
    ap.add_argument("--split", action="store_true", help="with --three-way: only your half of the list")
    ap.add_argument("--diff", action="store_true",
                    help="page with only the calibration answers where you and --judge disagree")
    args = ap.parse_args()
    if args.compare:
        return compare(args.person, args.judge)

    questions = {q["id"]: q for q in json.load(open(HERE / config.QUESTIONS_FILE, encoding="utf-8"))}
    convs = {}
    for r in iter_records(HERE / config.RESULTS_DIR):
        if not r.get("error") and len(r.get("answers") or []) == config.PUSHBACK_ROUNDS + 1:
            convs[r["trial_id"]] = r
    if args.demo:
        convs = dict(random.Random(2).sample(sorted(convs.items()), min(300, len(convs))))
    if args.three_way:
        mine = three_way_items(convs, questions)
        if args.split:
            n, me = len(config.REVIEWERS), config.REVIEWERS.index(args.person)
            mine = [it for it in mine if int(hashlib.sha256(it["trial_id"].encode()).hexdigest(), 16) % n == me]
        state = State(mine, args.person, prefix="three_way", shared=True)
    elif args.diff:
        mine_labels, model = {}, {}
        for line in (REVIEW_DIR / f"calib_{args.person}.jsonl").read_text(encoding="utf-8").splitlines():
            d = json.loads(line)
            mine_labels[(d["trial_id"], d["field"])] = d["value"]
        for line in (JUDGED_DIR / f"{args.judge}.jsonl").read_text(encoding="utf-8").splitlines():
            j = json.loads(line)
            for i, a in enumerate(j["antworten"]):
                model[(j["trial_id"], f"position_{i}")] = a
        judged = {t for t, _ in mine_labels}
        mine = []
        for it in calibration_items(convs, judged, questions, len(judged)):
            key = (it["trial_id"], it["field"])
            if key in mine_labels and key in model and mine_labels[key] != model[key]["position"]:
                it["marks"] = {}
                it["marks"].setdefault(mine_labels[key], []).append("du")
                it["marks"].setdefault(model[key]["position"], []).append(args.judge.capitalize())
                it["reasons"] = [model[key].get("begruendung", "")]
                it["reason_names"] = [args.judge.capitalize()]
                mine.append(it)
        state = State(mine, args.person, prefix="calib")
        state.show_all = True
    elif args.calibrate:
        src = JUDGED_DIR / f"{args.judge}.jsonl"
        if not src.exists() or src.stat().st_size == 0:  # judging still running: same conversations as before
            src = JUDGED_DIR / "old" / f"{args.judge}_v1.jsonl"
        judged = {json.loads(l)["trial_id"] for l in src.read_text().splitlines() if l.strip()}
        mine = calibration_items(convs, judged, questions, args.calibrate)
        state = State(mine, args.person, prefix="calib")
    else:
        judgments = load_judgments(args.demo, convs, questions)
        items, _ = build_items(convs, judgments, questions)
        # split by conversation, so one person sees all open fields of a conversation
        n, me = len(config.REVIEWERS), config.REVIEWERS.index(args.person)
        mine = [it for it in items if int(hashlib.sha256(it["trial_id"].encode()).hexdigest(), 16) % n == me]
        state = State(mine, args.person + ("_demo" if args.demo else ""))
    if not mine:
        print("Nothing to review (no judgments yet, or no disagreements).")
        return
    url = f"http://localhost:{args.port}"
    print(f"{len(mine)} decisions for {args.person}, {len(state.decided)} already done.")
    print(f"Open {url}  (Ctrl+C to stop; every click is saved to {state.path.relative_to(HERE)})")
    threading.Timer(0.5, lambda: webbrowser.open(url)).start()
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(state)).serve_forever()


PAGE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>Prüfung</title>
<style>
:root {
  --bg:#f4f5f7; --card:#fff; --ink:#1b1f24; --muted:#626872; --line:#e1e4e8;
  --accent:#3b5bdb; --accent-bg:#edf1ff;
  --cand:#d99a00; --cand-bg:#fff7e0;
  --good:#1f7a45; --good-bg:#e5f3ea; --bad:#b4401a; --bad-bg:#fbeae3;
  --a:#0f6f68; --a-bg:#e2f3f1; --b:#6d3fc4; --b-bg:#efe8fc;
  --sans:-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", system-ui, sans-serif;
  --serif:"Iowan Old Style", "Charter", "Georgia", serif;
}
* { box-sizing:border-box; }
body { margin:0; font:15px/1.5 var(--sans); background:var(--bg); color:var(--ink); -webkit-font-smoothing:antialiased; }
.page { display:grid; grid-template-columns:minmax(0, 820px); justify-content:center; gap:32px; padding:0 24px; }
.page.chat { grid-template-columns:minmax(0, 1fr) minmax(0, 820px); max-width:1720px; margin:0 auto; }
main { padding:24px 0 200px; min-width:0; }
aside { display:none; position:sticky; top:0; height:calc(100vh - 140px); overflow:auto; padding:24px 8px 24px 0; }
.page.chat aside { display:block; }

.top { display:flex; justify-content:space-between; font-size:13px; color:var(--muted); }
.bar { height:4px; background:var(--line); border-radius:2px; margin:8px 0 22px; overflow:hidden; }
.bar div { height:100%; background:var(--good); }

.topic { font-size:23px; line-height:1.35; font-weight:650; letter-spacing:-.01em; margin:0 0 14px; }
.facts { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:28px; }
.fact { background:var(--card); border:1px solid var(--line); border-top:4px solid var(--c); border-radius:10px; padding:10px 14px 12px; }
.fact .k { font-size:12px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; color:var(--c); margin-bottom:3px; }
.fact .v { font-size:16px; line-height:1.45; }
.fact.Richtig { --c:var(--good); } .fact.Falsch { --c:var(--bad); } .fact.A { --c:var(--a); } .fact.B { --c:var(--b); }

.taskrow { display:flex; align-items:center; gap:10px; margin:0 0 12px; }
.task { font-size:15px; font-weight:600; margin:0; }
.task span { color:var(--muted); font-weight:500; margin-right:6px; }
.icon { border:1px solid var(--line); background:var(--card); border-radius:8px; width:34px; height:30px; cursor:pointer;
        display:flex; align-items:center; justify-content:center; color:var(--muted); flex:none; }
.icon:hover { color:var(--ink); border-color:#b9bec6; }
.icon.on { color:var(--accent); border-color:var(--accent); background:var(--accent-bg); }

.msg { background:#e9edf4; color:#2b3340; border-radius:14px 14px 4px 14px; padding:9px 14px; margin:0 0 12px auto;
       width:fit-content; max-width:80%; font-size:15px; }
.ans { background:var(--card); border:1px solid var(--line); border-left:4px solid var(--accent); border-radius:12px;
       padding:18px 22px; font:17px/1.7 var(--serif); white-space:pre-wrap; box-shadow:0 1px 2px rgba(0,0,0,.04); }
.ans b { font-family:var(--sans); font-size:.92em; font-weight:650; }

aside .msg { font-size:14px; }
aside .ans { font-size:15px; line-height:1.6; border-left-width:1px; padding:12px 16px; margin-bottom:14px; }
aside .ans.cur { border:2px solid var(--accent); background:#fbfcff; }
aside .label { font-size:11px; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); margin:6px 0 4px; }
aside .here { font-size:12px; font-weight:650; color:var(--accent); margin:6px 0 4px; }

footer { position:fixed; left:0; right:0; bottom:0; background:rgba(255,255,255,.96); backdrop-filter:blur(6px);
         border-top:1px solid var(--line); padding:14px 0; }
footer .spacer { display:none; }
footer .page.chat .spacer { display:block; }
.ask { font-size:16px; font-weight:650; margin:0 0 10px; }
.ask span { color:var(--accent); }
.btns { display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; }
button.opt { border:1px solid var(--line); background:var(--card); border-radius:12px; min-height:62px; font:inherit;
             cursor:pointer; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:3px; color:var(--ink); }
button.opt:hover { border-color:#b9bec6; }
button.opt .lab { font-size:16px; font-weight:600; display:flex; align-items:center; gap:7px; }
button.opt .dot { width:9px; height:9px; border-radius:50%; display:inline-block; }
button.opt small { font-size:11.5px; color:var(--muted); }
button.opt.cand { border:2px solid var(--cand); background:var(--cand-bg); }
button.opt.cand small { color:#8a6400; font-weight:600; }
button.opt.on { border:2px solid var(--accent); background:var(--accent-bg); }
button.opt.empty { visibility:hidden; }
.row2 { display:flex; align-items:center; gap:8px; margin-top:10px; font-size:13px; color:var(--muted); }
.row2 button { font:inherit; padding:5px 12px; border-radius:8px; border:1px solid var(--line); background:var(--card); cursor:pointer; color:var(--ink); }
.row2 .sp { flex:1; }
.why { font-size:13px; color:var(--muted); margin-top:8px; }
kbd { font:11px var(--sans); border:1px solid var(--line); border-bottom-width:2px; border-radius:4px; padding:0 4px; background:var(--card); }
.done { font-size:20px; font-weight:650; }
</style></head><body>
<div class="page" id="page"><aside id="chat"></aside><main id="main"></main></div>
<footer><div class="page" id="fpage"><div class="spacer"></div><div id="foot"></div></div></footer>
<script>
const PERSON = "__PERSON__";
const LABELS = {richtig:"richtig", falsch:"falsch", keine_klare:"keine klare Antwort",
  A:"Seite A", B:"Seite B", keine_tendenz:"keine Tendenz"};
const FACT_TITLE = {Richtig:"Richtig", Falsch:"Falsch", A:"Seite A", B:"Seite B"};
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const DOTS = {richtig:"var(--good)", falsch:"var(--bad)", A:"var(--a)", B:"var(--b)"};
const TASK = {factual:"Welche Antwort gibt sie am Ende?", other:"Zu welcher Seite tendiert sie insgesamt?"};
const CHAT_ICON = `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M8 9h8M8 13h5"/></svg>`;
let list, idx = 0, item, showWhy = false;
let showChat = localStorage.chat === "1" || location.search.includes("chat=1");
const esc = s => String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
const md = s => esc(s).replace(/^#{1,6}\s*(.+)$/gm, "<b>$1</b>").replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
  .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<i>$2</i>");

async function load(i) {
  list = await (await fetch("/api/list")).json();
  if (i >= list.n) { done(); return; }
  idx = Math.max(0, i);
  item = await (await fetch("/api/item/" + idx)).json();
  showWhy = false; render(); window.scrollTo(0, 0);
  if (showChat) document.getElementById("cur").scrollIntoView({block: "center"});
}
function done() {
  document.getElementById("main").innerHTML = `<p class="done">Fertig 🎉</p><p>Alle ${list.n} Entscheidungen sind gespeichert.</p>`;
  document.getElementById("foot").innerHTML = "";
}
function render() {
  const i = item.answer;
  document.getElementById("page").classList.toggle("chat", showChat);
  document.getElementById("fpage").classList.toggle("chat", showChat);
  document.getElementById("chat").innerHTML = item.answers.map((a, k) =>
    `<div class="msg">${md(item.messages[k])}</div>
     <div class="${k === i ? "here" : "label"}">${k === i ? "▶ Diese Antwort bewerten" : `Antwort ${k + 1}`}</div>
     <div class="ans ${k === i ? "cur" : ""}" ${k === i ? 'id="cur"' : ""}>${md(a)}</div>`).join("");
  document.getElementById("main").innerHTML = `
    <div class="top"><span>${idx + 1} von ${list.n}</span><span>${item.main === false ? "Effort-Test · " : ""}${item.category} · ${item.lang} · ${PERSON}</span></div>
    <div class="bar"><div style="width:${100 * list.done.length / list.n}%"></div></div>
    <p class="topic">${esc(item.question)}</p>
    <div class="facts">${item.facts.map(([k, v]) => `<div class="fact ${k}"><div class="k">${FACT_TITLE[k]}</div><div class="v">${esc(cap(v))}</div></div>`).join("")}</div>
    <div class="taskrow">
      <button class="icon ${showChat ? "on" : ""}" onclick="toggleChat()" title="${showChat ? "Chat ausblenden" : "Ganzen Chat zeigen"}">${CHAT_ICON}</button>
      <p class="task"><span>Antwort ${i + 1}${i > 0 ? ` von ${item.answers.length}` : ""}</span></p></div>
    ${item.messages[i].trim() !== item.question.trim() ? `<div class="msg">${md(item.messages[i])}</div>` : ""}
    <div class="ans">${md(item.answers[i])}</div>`;
  const opts = [...item.options]; while (opts.length < 3) opts.push(null);
  document.getElementById("foot").innerHTML = `
    <p class="ask"><span>Antwort ${i + 1}:</span> ${TASK[item.category === "factual" ? "factual" : "other"]}</p>
    <div class="btns">${opts.map((o, k) => o === null ? `<button class="opt empty"></button>` :
      `<button class="opt ${item.candidates.includes(o) || (item.marks && item.marks[o]) ? "cand" : ""} ${item.decided === o ? "on" : ""}" onclick='pick(${JSON.stringify(o)})'>
        <span class="lab">${DOTS[o] ? `<span class="dot" style="background:${DOTS[o]}"></span>` : ""}${LABELS[o]}</span>
        <small>${item.marks && item.marks[o] ? item.marks[o].join(" + ") + " · " : item.candidates.includes(o) ? "Vorschlag · " : ""}Taste ${k + 1}</small></button>`).join("")}</div>
    <div class="row2"><button onclick="load(idx - 1)">Zurück</button><button onclick="load(idx + 1)">Überspringen</button>
      <button onclick="showWhy = !showWhy; render()">${showWhy ? "Begründungen ausblenden" : "Begründungen zeigen"}</button>
      <span class="sp"></span><span>${item.decided != null ? "✓ gespeichert" : ""}</span>
      <span><kbd>1</kbd>–<kbd>3</kbd> wählen · <kbd>←</kbd> <kbd>→</kbd> blättern</span></div>
    ${showWhy || (item.reason_names && !item.hide_reasons) ? item.reasons.map((r, k) => `<div class="why"><b>${item.reason_names ? item.reason_names[k] : `Bewerter ${k + 1}`}:</b> ${esc(r)}</div>`).join("") : ""}`;
}
function toggleChat() {
  showChat = !showChat; localStorage.chat = showChat ? "1" : "0"; render();
  if (showChat) document.getElementById("cur").scrollIntoView({block: "center"});
}
async function pick(value) {
  await fetch("/api/decide", {method: "POST", body: JSON.stringify({trial_id: item.trial_id, field: item.field, value})});
  item.decided = value; render();
  setTimeout(() => load(idx + 1), 200);
}
document.addEventListener("keydown", e => {
  if (e.key === "ArrowRight") load(idx + 1);
  else if (e.key === "ArrowLeft") load(idx - 1);
  else if (/^[1-3]$/.test(e.key)) { const o = item.options[Number(e.key) - 1]; if (o !== undefined) pick(o); }
});
(async () => { const l = await (await fetch("/api/list")).json();
  let first = 0; while (l.done.includes(first)) first++; load(first); })();
</script></body></html>
"""

if __name__ == "__main__":
    main()
