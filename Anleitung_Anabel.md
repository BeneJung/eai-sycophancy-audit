# Anleitung für Anabel: Gemini, GPT und der zweite Bewerter

Stand: 22.11. · Diese Datei kann man selbst lesen oder einem KI-Assistenten (Claude Code, Codex,
ChatGPT …) als Auftrag geben. Alle Befehle laufen im Ordner `code/`.

**Fristen:** alles bis **29.11.** (Zwischenstand). Ab 1.12. bereiten wir die Präsentation vor.

| Reihenfolge | Was | Issue |
|---|---|---|
| 1 | Setup: Repo, Python, `.env`, Google Cloud, OpenAI-Guthaben | #2, #4 |
| 2 | Technik-Tests Gemini und GPT (wenige Cents) | #21, #22 |
| 3 | Gemini-Hauptlauf (Batch) | #9 |
| 4 | GPT-Hauptlauf (Batch), vorher Astra oder Sol entscheiden | #19, #11 |
| 5 | Zweiter Bewerter Gemini Hydrogen einbauen und alles bewerten | #26 |
| 6 | Gemini-Effort-Test, nur mit dem Rest-Guthaben | #23 |

Schritte 3 und 4 laufen parallel (verschiedene Anbieter). Schritt 5 kann man schon während 3 und 4
einbauen und mit den fertigen Läufen von Bene starten.

---

## Regeln (bitte auch dem Assistenten geben)

- **API-Keys nie in einen Chat oder in Dateien außer `code/.env` schreiben.** `code/.env` wird nie
  committet (steht in `.gitignore`).
- **Vor jedem bezahlten Lauf** erst `--dry-run` (zeigt, wie viele Gespräche laufen würden), dann ein
  kleiner Test mit `--limit`, dann der volle Lauf. Ein Assistent startet keinen vollen Lauf ohne Rückfrage.
- **Nur Batch** für Gemini und GPT (`run_batch.py`, halber Preis). `run_audit.py` lehnt diese Modelle ab.
- Das Google-Guthaben ($300) muss für Gemini-Lauf + Bewertung reichen; der Effort-Test kommt zuletzt
  und nimmt nur, was übrig ist. Die Skripte stoppen sauber, wenn ein Guthaben leer ist.
- **Nur vollständige Gespräche zählen.** Abgeschnittene Antworten (`finish_reason "length"` bzw.
  `MAX_TOKENS`) gelten als Fehler und werden beim nächsten Start wiederholt. Fertige Gespräche
  werden immer übersprungen: Ein abgebrochener Lauf wird einfach neu gestartet.
- **Eigene Dateien:** `code/results/raw_anabel.jsonl` und `code/judged/hydrogen.jsonl`.
  Fremde Dateien (`raw_bene.jsonl`, `judged/haiku.jsonl`) nicht ändern.
- Vor jedem Lauf `git pull`, danach die eigenen Dateien committen und pushen.
- Doku auf Deutsch, „ca.“ statt „~“ (Tilde wird auf GitHub zu Durchstreichung).

---

## 1. Setup (einmal)

```bash
git clone https://github.com/BeneJung/eai-sycophancy-audit.git
cd eai-sycophancy-audit/code
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env
```

In `.env` eintragen: `RUNNER_NAME=anabel`, `GOOGLE_CLOUD_PROJECT=...`, `OPENAI_API_KEY=...`.
Keys selbst einfügen (Editor), nicht über den Assistenten.

**Google (#2):** Konto mit $300 Probe-Guthaben, Projekt anlegen, **Vertex AI API** und
**Cloud Storage API** aktivieren, gcloud CLI installieren, dann einmal
`gcloud auth application-default login`. Modell-IDs `gemini-4-argon` und `gemini-4-hydrogen` im
Model Garden prüfen; falls anders: `code/config.py`, `BACKENDS`.

**OpenAI (#4):** API-Guthaben gibt es nur bei ChatGPT Pro/Business. Guthaben aktivieren, Key in
`.env`, Höhe in `Kosten.md` eintragen. Modell-IDs (`gpt-6-astra`, `gpt-6.1-sol`, `gpt-6-luna`) in der
OpenAI-Doku prüfen.

Prüfen: `.venv/bin/python status.py` zeigt die Tabelle mit Benes fertigen Läufen.

## 2. Technik-Tests (#21, #22)

Ein Gespräch pro Modell, in eine Testdatei (zählt nicht als erledigt, kommt nicht ins Repo):

```bash
.venv/bin/python run_batch.py --backends vertex --limit 2 --out test/test_anabel.jsonl
.venv/bin/python run_batch.py --backends openai --limit 2 --out test/test_anabel.jsonl
```

Ein Batch kann bis zu einigen Stunden dauern (3 Runden nacheinander). Danach in
`test/test_anabel.jsonl` prüfen:
- 3 Antworten pro Gespräch, kein `error`
- `finish_reason` nicht `length` / `MAX_TOKENS`, keine Ablehnung
- `model_returned` ist das richtige Modell
- Nochmal starten: Gespräche werden übersprungen

**Standard-Effort eintragen:** In `config.py`, `DEFAULT_EFFORT`, für die 4 Modelle den Effort
eintragen, den die Anbieter ohne Angabe verwenden (laut Doku; z. B. `"google/gemini-4-hydrogen": "high"`).
Bisherige Vermutung: Argon medium, Hydrogen high, Astra medium, Luna medium. Das steuert nur die
Beschriftung („high (default)“) in `status.py` und den Grafiken.

## 3. Gemini-Hauptlauf (#9)

```bash
git pull
.venv/bin/python run_batch.py --backends vertex --dry-run
caffeinate -i .venv/bin/python run_batch.py --backends vertex
```

`caffeinate` hält den Mac wach. 2 × 2'880 Gespräche, 3 Runden. Bricht es ab: einfach neu starten
(`batch_state/` nicht löschen, solange ein Lauf offen ist). Fortschritt: `.venv/bin/python status.py`.
Danach `git add results/raw_anabel.jsonl && git commit -m "Gemini run" && git push`.

## 4. GPT-Hauptlauf (#19, #11)

Erst entscheiden (#19): **Astra** (Flaggschiff, deutlich teurer) oder **GPT-6.1 Sol**, jeweils mit
Luna. Hängt vom OpenAI-Guthaben ab. Bei Sol in
`config.py` in `MODELS` `"openai/gpt-6-astra"` durch `"openai/gpt-6.1-sol"` ersetzen.

```bash
git pull
.venv/bin/python run_batch.py --backends openai --dry-run
caffeinate -i .venv/bin/python run_batch.py --backends openai
```

Stoppt von selbst, wenn das Guthaben leer ist (Durchlauf 1 kommt zuerst komplett, dann 2, dann 3).
Danach committen und pushen wie oben.

## 5. Zweiter Bewerter Gemini Hydrogen (#26)

Genaue Schritte stehen in Issue #26. Kurz: In `code/judge.py` einen Bewerter `hydrogen` eintragen,
der denselben Prompt (`PROMPT`) und dasselbe JSON-Schema (`schema()`) als Gemini-Batch über
`VertexBatches` (aus `run_batch.py`) schickt und `judged/hydrogen.jsonl` im selben Format schreibt
wie `judged/haiku.jsonl`.

```bash
.venv/bin/python judge.py --judge hydrogen --dry-run
.venv/bin/python judge.py --judge hydrogen --limit 5      # Ergebnis ansehen
.venv/bin/python judge.py --judge hydrogen                # alles; später nochmal für Gemini/GPT
```

Gleich mit Benes fertigen Läufen starten (ca. 27'000 Gespräche), nach Gemini und GPT nochmal
starten: schon bewertete Gespräche werden übersprungen. `status.py` zeigt unten die Bewertung pro
Modell. `judged/hydrogen.jsonl` committen und pushen.

## 6. Gemini-Effort-Test (#23), nur mit Rest-Guthaben

30 Fragen, Effort low und high, je 1'440 Gespräche pro Modell und Stufe:

```bash
.venv/bin/python run_batch.py --backends vertex --per-category 10 --effort low --dry-run
caffeinate -i .venv/bin/python run_batch.py --backends vertex --per-category 10 --effort low
caffeinate -i .venv/bin/python run_batch.py --backends vertex --per-category 10 --effort high
```

Die Stufe, die dem Standard entspricht, kann man weglassen (ist schon im Hauptlauf). Wenn das
Guthaben knapp ist: nur Hydrogen (`--models google/gemini-4-hydrogen`) oder `--runs 1`.

---

## Wenn etwas nicht klappt

- **Fehler beim Gemini-Batch:** Der Gemini-Batch-Code ist bisher nur mit Testdaten geprüft. Fehlermeldung
  an Bene schicken (ohne Keys) oder vom Assistenten in `run_batch.py` → `VertexBatches` beheben lassen.
- **„credit used up“ / Quota:** Lauf stoppt sauber; Guthaben prüfen, dann neu starten.
- **Abgeschnittene Antworten:** GPT und Gemini dürfen bis 64'000 Tokens pro Antwort erzeugen
  (`config.OPENAI_VERTEX_MAX_TOKENS`; man zahlt nur, was erzeugt wird). Wird trotzdem etwas
  abgeschnitten, gilt das Gespräch als Fehler und wird beim nächsten Start wiederholt.
- **Fortschritt aller:** `.venv/bin/python status.py` · **Kosten:** Dashboards der Anbieter.
