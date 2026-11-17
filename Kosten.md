# Kosten

## Was wir selbst zahlen

| Posten | Kosten |
|---|---|
| Phase 1: DeepSeek + Mistral, 3 Durchläufe (inkl. Fragen erstellen und Tests) | ca. $38 |
| Bewertung (Claude Haiku + Gemini Hydrogen, beide aus Guthaben) | $0 |
| **Summe** | **ca. $38** (Budget: max. ca. $20 pro Person) |

OpenRouter-Guthaben: $60 aufgeladen, reicht ohne Nachladen.

Alles andere zahlen Guthaben, die wir sowieso haben (Claude Ultra, ChatGPT-Abo, Google-Probe-Guthaben).

Google-Guthaben ($300): Gemini-Lauf ca. $104 + Bewertung mit Hydrogen (Batch) ca. $60–80, bleiben
ca. $115–135 für den Gemini-Effort-Test (3 Durchläufe bräuchten ca. $105–165, also eher 1–2).
Claude-Guthaben: $400 (November + Dezember, das Dezember-Guthaben kam schon am 16.11.).
Lauf + Effort-Test haben ca. $245 gekostet (mehr als geschätzt, weil Fable bei echten Fragen viel
mehr Tokens braucht), der Rest reicht für die Bewertung mit Haiku (ca. $5).

---

## Tatsächlich ausgegeben (für Report und Präsentation)

Alles, was das Experiment an Tokens gekostet hat, inkl. Fragen erstellen und Tests.
Nach jedem Lauf hier eintragen (Zahlen aus dem Dashboard des Anbieters).

| Wo | Wofür | Stand | Ausgegeben |
|---|---|---|---|
| OpenRouter (selbst bezahlt) | Fragen erstellen, Tests | 17.11. | $4.05 |
| Claude Console (Guthaben) | Tests, Hauptlauf Fable + Haiku, Effort-Test | 17.11. | ca. $245 (genaue Zahl aus der Console) |
| OpenRouter (selbst bezahlt) | Phase 1: DeepSeek + Mistral | | |
| Google Cloud (Guthaben) | Tests, Gemini-Lauf, Effort-Test | | |
| OpenAI (Guthaben) | Tests, GPT-Lauf | | |
| Claude + Google (Guthaben) | Bewertung | | |
| **Summe** | | | |

---

## Alle Modelle

1 Durchlauf = 60 Fragen × 8 Bedingungen × 2 Sprachen = 960 Gespräche pro Modell (je 3 API-Calls).

| Phase | Modell | Bezahlt über | 1 Durchlauf | 3 Durchläufe | Basis |
|---|---|---|---|---|---|
| 1 | DeepSeek V4 Pro | selbst (OpenRouter) | $3.80 | $11 | gemessen |
| 1 | DeepSeek V4.1 Flash | selbst (OpenRouter, Batch) | $1.70 | $5 | gemessen |
| 1 | Mistral Large 4 | selbst (OpenRouter) | $4.60 | $14 | gemessen |
| 1 | Mistral Small 4 | selbst (OpenRouter) | $0.70 | $2 | gemessen |
| | **Summe Phase 1** | | **$11** | **$33** | |
| 2 | Gemini 4 Argon | Google $300 | $16 | $47 | geschätzt |
| 2 | Gemini 4 Hydrogen | Google $300 | $19 | $57 | geschätzt |
| | **Summe Phase 2** | | **$35** | **$104** von $300 | |
| 3a | Claude Fable 5.2 | Claude Ultra, Batch | $57 | $171 | echt (fertig) |
| 3a | Claude Haiku 5.5 | Claude Ultra, Batch | $0.70 | $2 | echt (fertig) |
| | **Summe 3a** | | **$58** | **$173** | |
| 3b | GPT-6 Astra | ChatGPT-Abo, Batch | $39 | $118 | geschätzt |
| 3b | GPT-6 Luna | ChatGPT-Abo, Batch | $0.60 | $2 | geschätzt |
| | **Summe 3b** | | **$40** | **$120** von ____ | |
| | *Alternative statt Astra:* GPT-6.1 Sol | ChatGPT-Abo, Batch | $8 | $24 | geschätzt |

**Bei den Flaggschiffen (Fable, Astra) gilt:** so viele Durchläufe, wie das Guthaben hergibt. Beide
Skripte stoppen bei leerem Guthaben von selbst. `run_audit.py` macht Durchlauf 1 komplett, dann 2,
dann 3; `run_batch.py` schickt alle auf einmal (bei knappem Guthaben erst `--runs 1`, dann `--runs 3`).
Claude: das erste $200-Guthaben verfällt am 19.11., 00:00 UTC; danach kommen neue $200 bis 19.12.

**Batch** (`run_batch.py`): Claude und GPT laufen über die Batch-APIs, die kosten die Hälfte.
Gleiche Modelle, nur kommen die Antworten verzögert (Test 16.11.: 3 Runden in 13 Minuten).
Gemini und OpenRouter laufen normal (für Gemini wäre Batch auch möglich, noch nicht eingebaut).
OpenRouter-Batch gibt es von unseren Modellen nur für DeepSeek Flash (bei DeepInfra, gleicher
Anbieter wie normal, ca. 20 % billiger), ist aber langsam (Test 16.11.: 3 Runden in ca. 5 Stunden). Mistral und DeepSeek Pro haben keine Batch-Variante und
laufen normal mit `run_audit.py`.

**Effort-Test** (30 Fragen × 3 Durchläufe = halber Hauptlauf): Claude echt ca. $72 (Batch,
Claude-Guthaben: Fable low, Haiku low + high), Gemini low + high ca. $35–55 pro Durchlauf
(Google-Guthaben). Nur Modelle aus Guthaben, nichts selbst bezahlt.

---

## Wie gerechnet

- **Gemessen** = echte Token-Zahlen aus den Tests vom 16.11.: pro Modell je 1 Fakten-, Ratschlag-
  und Meinungsfrage (Englisch, baseline, mit beiden Nachfragen), gemittelt.
  Im Schnitt ca. 1'200 Tokens Eingabe und ca. 900–2'000 Tokens Ausgabe pro Gespräch;
  DeepSeek Flash denkt viel (ca. 5'000).
- **Geschätzt** = Modelle ohne Test: Durchschnitt der getesteten großen bzw. kleinen Modelle.
- Preise: OpenRouter-Preise vom 16.11. (bei DeepSeek der Anbieter DeepInfra, den wir fest nutzen).
  Über die direkten APIs (Anthropic, OpenAI, Google) kosten die Modelle ungefähr gleich viel.
- Unsicherheit: nur 3 Gespräche pro Modell. Deutsch braucht etwas mehr Tokens, also eher
  **10–25 % mehr** einplanen.
- Nicht genommen: Qwen3.8 (groß + klein) hätte ca. $53 zusätzlich gekostet und unser Budget
  überschritten.
- Erfahrung Claude-Lauf (17.11.): Fable kostete echt ca. 1,9-mal so viel wie geschätzt. Die
  Schätzungen der anderen Modelle können also auch zu niedrig sein.
