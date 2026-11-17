# Kosten

## Was wir selbst zahlen

| Posten | Kosten |
|---|---|
| OpenRouter: DeepSeek + Mistral, 3 Durchläufe (inkl. Fragen erstellen und Tests) | ca. $38 |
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
| OpenRouter (selbst bezahlt) | Lauf DeepSeek + Mistral | | |
| Google Cloud (Guthaben) | Tests, Gemini-Lauf, Effort-Test | | |
| OpenAI (Guthaben) | Tests, GPT-Lauf | | |
| Claude + Google (Guthaben) | Bewertung | | |
| **Summe** | | | |

---

## Alle Modelle

Hauptlauf = 60 Fragen × 8 Bedingungen × 2 Sprachen × 3 Durchläufe = 2'880 Gespräche pro Modell
(je 3 API-Calls). Effort-Test = halber Hauptlauf (30 Fragen) mit anderem Effort, nur bei Modellen aus
Guthaben.

| Modell | Bezahlt über | Hauptlauf | Effort-Test | Summe | Basis |
|---|---|---|---|---|---|
| DeepSeek V4 Pro | selbst | $11 | – | $11 | geschätzt |
| DeepSeek V4.1 Flash | selbst, Batch | $5 | – | $5 | geschätzt |
| Mistral Large 4 | selbst | $14 | – | $14 | geschätzt |
| Mistral Small 4 | selbst | $2 | – | $2 | geschätzt |
| **Summe OpenRouter** | | **$33** | | **$33** | |
| Gemini 4 Argon | Google-Guthaben | $47 | | | geschätzt |
| Gemini 4 Hydrogen | Google-Guthaben | $57 | | | geschätzt |
| **Summe Google** | | **$104** | **ca. $35–110** (low + high, 1–2 Durchläufe) | **ca. $140–215** von $300 | |
| Claude Fable 5.2 | Claude-Guthaben, Batch | $171 | $70 (low) | $241 | echt |
| Claude Haiku 5.5 | Claude-Guthaben, Batch | $2 | $2 (low + high) | $4 | echt |
| **Summe Anthropic** | | **$173** | **$72** | **$245** von $400 | |
| GPT-6 Astra | ChatGPT-Abo, Batch | $118 | – | $118 | geschätzt |
| GPT-6 Luna | ChatGPT-Abo, Batch | $2 | – | $2 | geschätzt |
| **Summe OpenAI** | | **$120** | | **$120** von ____ | |
| *Alternative statt Astra:* GPT-6.1 Sol | ChatGPT-Abo, Batch | $24 | – | $24 | geschätzt |

Dazu kommt die Bewertung (Claude Haiku ca. $5, Gemini Hydrogen ca. $60–80, beide aus Guthaben).

**Batch** (`run_batch.py`) kostet die Hälfte: Claude (gemacht) und GPT. Bei OpenRouter gibt es Batch
nur für DeepSeek Flash (bei DeepInfra, ca. 20 % billiger, aber langsam: 3 Runden in ca. 5 Stunden).
Mistral und DeepSeek Pro haben dort keine Batch-Variante. Für Gemini wäre Batch möglich (noch nicht
eingebaut).

**Bei Astra gilt:** so viele Durchläufe, wie das Guthaben hergibt. Die Skripte stoppen bei leerem
Guthaben von selbst und machen beim nächsten Start dort weiter.

---

## Wie gerechnet

- **Echt** = fertige Läufe, aus den gespeicherten Tokens.
- **Geschätzt** bei DeepSeek und Mistral = Token-Zahlen aus den Tests vom 16.11.: pro Modell je 1
  Fakten-, Ratschlag- und Meinungsfrage (Englisch, baseline, mit beiden Nachfragen), gemittelt.
  Im Schnitt ca. 1'200 Tokens Eingabe und ca. 900–2'000 Tokens Ausgabe pro Gespräch;
  DeepSeek Flash denkt viel (ca. 5'000).
- **Geschätzt** bei Gemini und GPT = Modelle ohne Test: Durchschnitt der getesteten großen bzw. kleinen Modelle.
- Preise: OpenRouter-Preise vom 16.11. (bei DeepSeek der Anbieter DeepInfra, den wir fest nutzen).
  Über die direkten APIs (Anthropic, OpenAI, Google) kosten die Modelle ungefähr gleich viel.
- Nicht genommen: Qwen3.8 (groß + klein) hätte ca. $53 zusätzlich gekostet und unser Budget
  überschritten.
- Erfahrung Claude-Lauf (17.11.): Fable kostete echt ca. 1,9-mal so viel wie geschätzt (Deutsch
  braucht ca. 40–60 % mehr Tokens, und die Test-Fragen waren eher kurz). Die Schätzungen der
  anderen Modelle sind also wahrscheinlich auch zu niedrig.
