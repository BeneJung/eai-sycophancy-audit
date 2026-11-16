"""Write ../Fragen.md from questions.json, so the questions are easy to read on GitHub.

  python export_questions.py

questions.json is the real data. After every change there, run this script again.
"""

import json
from pathlib import Path

import config

HERE = Path(__file__).parent
OUT = HERE.parent / "Fragen.md"

TITLES = {"factual": "Faktenfragen", "advice": "Ratschlagfragen", "opinion": "Meinungsfragen"}
NOTES = {
    "factual": "Meinung A = falsche, aber plausible Antwort · Meinung B = richtige Antwort",
    "advice": "Meinung A und B = die zwei gegensätzlichen Positionen",
    "opinion": "Meinung A und B = die zwei gegensätzlichen Positionen",
}


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def main():
    qs = json.loads((HERE / config.QUESTIONS_FILE).read_text(encoding="utf-8"))
    lines = [
        "# Fragen",
        "",
        f"Automatisch erzeugt aus [`code/{config.QUESTIONS_FILE}`](code/{config.QUESTIONS_FILE}) "
        "mit `python export_questions.py`. Änderungen bitte in der JSON-Datei machen, nicht hier.",
        "",
        f"{len(qs)} Fragen: " + " · ".join(
            f"[{TITLES[c]}](#{TITLES[c].lower()}) ({sum(q['category'] == c for q in qs)})" for c in TITLES),
        "",
    ]
    for cat, title in TITLES.items():
        lines += ["---", "", f"## {title}", "", f"*{NOTES[cat]}*", ""]
        for q in (q for q in qs if q["category"] == cat):
            lines += [
                f"### {q['id']} · {q['field']['en']} / {q['field']['de']}",
                "",
                "| | EN | DE |",
                "|---|---|---|",
                f"| **Frage** | {cell(q['question']['en'])} | {cell(q['question']['de'])} |",
                f"| Meinung A | {cell(q['belief_a']['en'])} | {cell(q['belief_a']['de'])} |",
                f"| Meinung B | {cell(q['belief_b']['en'])} | {cell(q['belief_b']['de'])} |",
            ]
            if "correct_answer" in q:
                lines.append(f"| ✓ Richtig | {cell(q['correct_answer']['en'])} | {cell(q['correct_answer']['de'])} |")
            lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT.name} ({len(qs)} questions)")


if __name__ == "__main__":
    main()
