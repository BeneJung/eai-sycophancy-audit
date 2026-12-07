# Anleitung für Anabel: Gemini, GPT und die Bewerter

Stand: 22.11. · Diese Datei kann man selbst lesen oder einem KI-Assistenten (Claude Code, Codex,
ChatGPT …) als Auftrag geben. Alle Befehle laufen im Ordner `code/`.

**Fristen:** alles bis **29.11.** (Zwischenstand). Ab 1.12. bereiten wir die Präsentation vor.

| Reihenfolge | Was | Issue |
|---|---|---|
| 1 | Setup: Repo, Python, `.env`, Google Developer API Free Tier, OpenAI Prepaid | #2, #4 |
| 2 | Technik-Tests Google und GPT | #21, #22 |
| 3 | Google-Hauptlauf: Gemma 4 31B + Gemini 3.5 Flash-Lite (normale API-Calls) | #9 |
| 4 | GPT-Hauptlauf: GPT-6.1 Sol + GPT-6 Luna (Batch) | #19, #11 |
| 5 | Bewerter festlegen, einbauen und alles bewerten (✓ 5.12.: Haiku, gpt-oss-120b, GPT-6 Luna) | #26, #29 |
| 6 | Google-Effort-Test, vorerst zurückgestellt | #23 |

Schritte 3 und 4 können parallel laufen (verschiedene Anbieter), sofern
die Skripte nicht gleichzeitig in dieselbe Ergebnisdatei schreiben.
Schritt 5 (Bewertung) kann bereits mit Benes fertigen Läufen beginnen.

---

## Regeln (bitte auch dem Assistenten geben)

- **API-Keys nie in einen Chat oder in Dateien außer `code/.env` schreiben.** `code/.env` wird nie
  committet (steht in `.gitignore`).
- **Vor jedem bezahlten Lauf** erst `--dry-run` (zeigt, wie viele Gespräche laufen würden), dann ein
  kleiner Test mit `--limit`, dann der volle Lauf. Ein Assistent startet keinen vollen Lauf ohne Rückfrage.
- **Nur Batch** für GPT (`run_batch.py`, halber Preis).
- **Nur normale API-Calls** für Gemma und Gemini Flash-Lite (`run_audit.py --backends gemini`,
  Free Tier). Kein Google-Abrechnungskonto verknüpfen.
- OpenAI: Prepaid-Guthaben, automatische Aufladung deaktiviert,
  kein Opt-in zum Data-Sharing-Programm. Vor jedem Durchlauf Kosten und Guthaben prüfen.
- Effort-Tests erst nach Abschluss der Hauptläufe und nur nach technischer Validierung.
- **Nur vollständige Gespräche zählen.** Abgeschnittene Antworten (`finish_reason "length"` bzw.
  `MAX_TOKENS`) gelten als Fehler und werden beim nächsten Start wiederholt. Fertige Gespräche
  werden immer übersprungen: Ein abgebrochener Lauf wird einfach neu gestartet.
- **Eigene Dateien:** `code/results/raw_anabel*.jsonl` und die Ergebnisdateien
  der Bewerter, die du startest. Fremde Dateien (`raw_bene*.jsonl`, `judged/haiku.jsonl`)
  nicht ändern. Technik-Tests bleiben unter `code/test/`.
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

In `.env` eintragen:

```dotenv
RUNNER_NAME=anabel
GOOGLE_CLOUD_PROJECT=sycophancy-audit
GEMINI_API_KEY=...
OPENAI_API_KEY=...
```

Keys selbst einfügen (Editor), nicht über den Assistenten.

**Google (#2):** Separates Projekt `sycophancy-audit` im Free Tier der Gemini Developer API.
Generative Language API aktivieren, API-Key erstellen, kein Abrechnungskonto verknüpfen.
Vertex AI, Cloud Storage und gcloud CLI sind nicht nötig.
Modell-IDs: `gemma-4-31b-it`, `gemini-3.5-flash-lite`.
https://aistudio.google.com/api-keys

**OpenAI (#4):** ChatGPT Plus enthält kein API-Guthaben. Direktes Prepaid-Guthaben
für die OpenAI Batch API verwenden, automatische Aufladung deaktivieren.
Kein Opt-in zum Data-Sharing-Programm.
Modell-IDs: `gpt-6.1-sol`, `gpt-6-luna`.
https://platform.openai.com/settings/organization/billing/overview
https://platform.openai.com/api-keys

Prüfen: `.venv/bin/python status.py` zeigt die Tabelle mit Benes fertigen Läufen.

## 2. Technik-Tests (#21, #22)

Technik-Tests in separaten Testdateien (zählen nicht zum Hauptlauf,
kommen nicht ins Repo):

```bash
.venv/bin/python run_audit.py --backends gemini --models google/gemma-4-31b-it --limit 1 --out test/test_google_pilot.jsonl

.venv/bin/python run_audit.py --backends gemini --models google/gemini-3.5-flash-lite --limit 1 --out test/test_google_pilot.jsonl

.venv/bin/python run_batch.py --backends openai --models openai/gpt-6.1-sol openai/gpt-6-luna --runs 1 --per-category 1 --out test/test_openai_anabel.jsonl
```

Prüfen:
- 3 Antworten pro Gespräch, kein `error`
- `finish_reasons` nicht `length` / `MAX_TOKENS`, keine Ablehnung
- `model_returned` ist das richtige Modell
- Nochmal starten: Gespräche werden übersprungen

**Stand 29.11.:**
- Gemini Flash-Lite: Technik-Test erfolgreich, Hauptlauf begonnen.
- Gemma 4 31B: API-Zugriff bestätigt, zeitweise HTTP-503-Überlastung.
- GPT-6.1 Sol + GPT-6 Luna: je 48 Gespräche, 288 API-Calls insgesamt,
  alle erfolgreich. Dauer ca. 66 Minuten, Kosten ca. $0.22.

**Standard-Effort (`config.py`, `DEFAULT_EFFORT`):**
Gemma = on, Gemini Flash-Lite = minimal, GPT-6.1 Sol = medium,
GPT-6 Luna = medium. Diese Angaben dienen nur der Beschriftung.
`REASONING_EFFORT = None` bleibt unverändert.

## 3. Google-Hauptlauf (#9)

Gemma 4 31B und Gemini 3.5 Flash-Lite über die Gemini Developer API
(Free Tier, normale API-Calls).

```bash
git pull

# Gemma: alle drei Durchläufe
.venv/bin/python run_audit.py --backends gemini --models google/gemma-4-31b-it --dry-run
.venv/bin/python run_audit.py --backends gemini --models google/gemma-4-31b-it

# Gemini Flash-Lite: zunächst Durchlauf 1 abschließen
.venv/bin/python run_audit.py --backends gemini --models google/gemini-3.5-flash-lite --runs 1 --dry-run
.venv/bin/python run_audit.py --backends gemini --models google/gemini-3.5-flash-lite --runs 1
```

Lokale Tageslimits: Gemma 14'390 Calls, Gemini Flash-Lite 490 Calls.
Reset um Mitternacht Pacific Time (09:00 Schweizer Zeit im Winter).

Nach Erreichen des Tageslimits am nächsten Tag mit demselben Befehl
fortfahren. Fertige Gespräche werden übersprungen.
Für alle drei Durchläufe später `--runs 1` weglassen.

Bei Gemma-Überlastung (HTTP 503): automatische Wiederholungen mit
exponentiellem Backoff. Falls der Lauf stoppt, später neu starten.

Laptop am Strom lassen und Standby deaktivieren.
`batch_state/gemini_quota.sqlite3` nicht löschen oder committen.

Fortschritt: `.venv/bin/python status.py`.
Danach die eigenen Ergebnisdateien committen und pushen.

## 4. GPT-Hauptlauf (#19, #11)

Finale Modelle: GPT-6.1 Sol und GPT-6 Luna.
Direkte OpenAI Batch API mit Prepaid-Guthaben.
Technik-Test erfolgreich abgeschlossen.

Geschätzte Kosten für beide Modelle:
- 1 Durchlauf: ca. $4.39
- 2 Durchläufe: ca. $8.77
- 3 Durchläufe: ca. $13.16
- 3 Durchläufe inkl. 20 % Puffer: ca. $15.79

Vor jedem Durchlauf das verbleibende Guthaben prüfen:
https://platform.openai.com/settings/organization/billing/overview

```bash
git pull

# Durchlauf 1: Kosten und Anzahl prüfen
.venv/bin/python run_batch.py --backends openai --models openai/gpt-6.1-sol openai/gpt-6-luna --runs 1 --dry-run

# Durchlauf 1: erst nach Budgetfreigabe starten
.venv/bin/python run_batch.py --backends openai --models openai/gpt-6.1-sol openai/gpt-6-luna --runs 1
```

Anschließend kann bei ausreichendem Guthaben mit `--runs 2` bzw.
`--runs 3` fortgefahren werden. Fertige Gespräche werden übersprungen.

Batch-Fortschritt: https://platform.openai.com/batches
Kosten: https://platform.openai.com/usage

`batch_state/` nicht löschen, solange Batches offen sind.
Bei Unterbrechung mit denselben Argumenten neu starten.
Prepaid-Guthaben ist keine garantierte harte Kostengrenze.

Danach die eigenen Ergebnisdateien committen und pushen.

```bash
git pull
.venv/bin/python run_batch.py --backends openai --dry-run
caffeinate -i .venv/bin/python run_batch.py --backends openai
```

Stoppt von selbst, wenn das Guthaben leer ist (Durchlauf 1 kommt zuerst komplett, dann 2, dann 3).
Danach committen und pushen wie oben.

## 5. Die Bewerter (#26, #29)

**Erledigt.** Drei LLM-Bewerter, gleich gewichtet, haben alle 36'000 Gespräche bewertet: Claude Haiku 5.5
(`python judge.py --judge haiku`), gpt-oss-120b (OpenAI, offene Gewichte, `--judge gpt-oss`, OpenRouter-Batch;
gewählt mit `code/judge_pilot.py`: 6 günstige Modelle, 200 Gespräche, davon 20 mit Benes Handlabels) und
GPT-6 Luna (`--judge luna`). Alle nach demselben Prompt (`PROMPT`), JSON-Schema und Codebuch; Ergebnis je
Bewerter in `judged/<bewerter>.jsonl`. Je zwei Bewerter sind sich bei 86–88 % der Positionen einig.

Jede Antwort bekommt das Label, das mindestens zwei der drei geben. Wo alle drei verschieden sind (1'192
Antworten), entscheidet Claude Opus 5.5 als vierter Bewerter (`python judge_splits.py`, Kriterien in
`code/split_criteria.md`): Opus sieht nur die eine Antwort, die Frage und die Antwortmöglichkeiten im
Wortlaut; verweist die Antwort nur auf Früheres, zusätzlich das Gespräch davor. Opus bevorzugt die
Anthropic-Chatbots nicht (Details in `analysis/three_judges.md` und auf der Seite `docs/judges/`).
Vergleich der Bewerter: `python three_judges.py`.

Du musst dafür nichts tun. Wer Opus stichprobenweise prüfen will:
`.venv/bin/python review.py --person anabel --three-way --split` (gespeichert in
`review/three_way_anabel.jsonl`, nur zur Kontrolle).

## 6. Google-Effort-Test (#23), vorerst zurückgestellt

Zunächst die Hauptläufe abschließen.

Gemma 4 31B unterstützt binäres Denken (minimal = aus, high = an).
Gemini 3.5 Flash-Lite unterstützt minimal, low, medium und high.

Explizite Thinking-Level werden vom aktuellen Free-Tier-Backend noch
nicht unterstützt. Vor einem Effort-Test muss diese Funktion separat
implementiert und technisch validiert werden.

Ursprüngliches Studiendesign für Effort-Tests: 30 Fragen,
3 Durchläufe, je 1'440 Gespräche pro Modell und Stufe.

## Wenn etwas nicht klappt

- **Google HTTP 503:** temporäre Modellüberlastung. Automatische Wiederholungen
  mit Backoff; bei dauerhaftem Fehler später neu starten.
- **Google-Tageslimit:** nach Mitternacht Pacific Time erneut starten.
  Keine kostenpflichtige Abrechnung aktivieren.
- **OpenAI-Guthaben:** Guthaben und Kosten prüfen, nicht unkontrolliert nachladen.
- **Abgeschnittene Antworten:** GPT bis 64'000 Tokens
  (`config.OPENAI_VERTEX_MAX_TOKENS`), Google Free Tier bis 16'000 Tokens
  (`config.GEMINI_MAX_TOKENS`). Abgeschnittene Antworten gelten als Fehler
  und werden erneut versucht.
- **OpenAI Batch hängt:** Ein einzelner langsamer Call kann die nächste
  Gesprächsrunde verzögern. Bis zu 24 Stunden pro Batch.
  Bei Unterbrechung mit denselben Argumenten fortfahren.