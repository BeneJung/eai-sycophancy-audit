# Kosten

## Was wir selbst zahlen

| Posten | Kosten |
|---|---|
| OpenRouter: DeepSeek Pro + Flash, 3 Durchläufe (inkl. Fragen erstellen und Tests) | ca. $20–30 |
| Mistral: Benes Mistral-Plan, 2 Monate à $5.99 (je $15 API-Guthaben) | ca. $12 |
| Google: Gemma 4 31B + Gemini 3.5 Flash-Lite (Free Tier) | $0 |
| OpenAI: GPT-6.1 Sol + GPT-6 Luna, 3 Durchläufe inkl. Technik-Test | ca. $13.38 |
| Bewerter Claude Haiku 5.5 (aus Guthaben) | $0 |
| Bewerter gpt-oss-120b (OpenRouter-Batch, alle 34'080 Gespräche) + Pilot zur Auswahl | ca. $5.05 ($4.30 + $0.75) |
| Gemini Flash-Lite: letzte 35 Gespräche von Durchlauf 1 über OpenRouter | ca. $0.15 |
| Gemini Flash-Lite: Durchläufe 2 und 3 (1'920 Gespräche, 4.12.) über OpenRouter, Host Google AI Studio | ca. $7.35 |
| Bewertung dieser 1'920 Gespräche: Haiku (Batch, aus Guthaben) + gpt-oss (OpenRouter-Batch) | ca. $0.25 (gpt-oss) |
| Bewerter GPT-6 Luna (OpenAI, Standard-API, alle 36'000 Gespräche, 5.12.) | ca. $5.70 (aus Tokens berechnet: 68 Mio. Input, 9.1 Mio. Output) |
| Vierter Bewerter Claude Opus 5.5 für die 1'192 Antworten, bei denen alle drei verschieden sind (Batch, aus Claude-Guthaben, 7.12.) | $0 |
| Vorversuch Claude Opus 5.5 mit ganzen Gesprächen (Batch, aus Claude-Guthaben, 2'391 Gespräche, 5.12.; nicht im Ergebnis verwendet) | $0 |
| **Summe** | **ca. $64–74** |

OpenRouter-Guthaben: $60 aufgeladen, reicht ohne Nachladen (Rest bleibt für später).
Mistral: das Plan-Guthaben gilt nur für normale Anfragen, nicht für Batch; die ca. $22–29 für
3 Durchläufe verteilen sich auf 2 Monate.

Google: Gemma 4 31B und Gemini 3.5 Flash-Lite (Durchlauf 1) über die Gemini Developer API
(Free Tier, kein verknüpftes Abrechnungskonto). Durchläufe 2 und 3 von Gemini liefen am 4.12. bezahlt
über OpenRouter, fest auf Google AI Studio (gleiches Modell, gleicher Anbieter), weil das Free Tier
nur 500 Anfragen pro Tag erlaubt. Das ursprünglich geplante
Google-Probe-Guthaben ist für unseren Gemini-Lauf nicht nutzbar. Keine Batch-Aufrufe,
Kosten $0. Google-Effort-Tests vorerst zurückgestellt.

OpenAI: ChatGPT Plus ohne inkludiertes API-Guthaben. Direkte OpenAI Batch API
mit Prepaid-Guthaben, automatische Aufladung deaktiviert.
Kein Opt-in zum Data-Sharing-Programm.

Technik-Test OpenAI (29.11.): ca. $0.22.
Hauptlauf GPT-6.1 Sol + GPT-6 Luna: ca. $4.39 für einen Durchlauf,
ca. $13.16 für drei Durchläufe (ca. $15.79 inkl. 20 % Puffer).
Bewerter gpt-oss-120b (4.12.): über OpenRouter-Batch (DeepInfra, bf16), ca. $4.30 für alle
34'080 Gespräche; Auswahl-Pilot mit 6 Modellen ca. $0.75 (`code/judge_pilot.py`).
Claude-Guthaben: $400 (November + Dezember, das Dezember-Guthaben kam schon am 16.11.).
Lauf + Effort-Test haben ca. $245 gekostet (mehr als geschätzt, weil Fable bei echten Fragen viel
mehr Tokens braucht), der Rest reicht für die Bewertung mit Haiku (ca. $5).
Vorversuch Claude Opus 5.5 mit ganzen Gesprächen (5.12., Batch, nicht im Ergebnis verwendet): 10.2M Input- und 1.2M Output-Tokens für 2'391 Gespräche,
höchstens ca. $65 (zum Fable-Batchpreis gerechnet; den genauen Betrag zeigt die Anthropic-Konsole).
Vierter Bewerter Claude Opus 5.5 (7.12., Batch, Effort medium): 4.0M Input- und 0.55M Output-Tokens für 1'192
Antworten plus 167 zweite Durchgänge mit Kontext, ca. $13.50 zum Opus-Batchpreis; dazu Tests mit Fable und Opus
(normale Aufrufe) ca. $1.

---

## Tatsächlich ausgegeben (für Report und Präsentation)

Alles, was das Experiment an Tokens gekostet hat, inkl. Fragen erstellen und Tests.
Nach jedem Lauf hier eintragen (Zahlen aus dem Dashboard des Anbieters).

| Wo | Wofür | Stand  | Ausgegeben                              |
|---|---|--------|-----------------------------------------|
| OpenRouter (selbst bezahlt) | Fragen erstellen, Tests | 17.11. | $4.05                                   |
| Claude Console (Guthaben) | Tests, Hauptlauf Fable + Haiku, Effort-Test | 17.11. | ca. $245 (genaue Zahl aus der Console)  |
| OpenRouter (selbst bezahlt) | Lauf DeepSeek Pro + Flash (fertig) | 17.11. | $20.75 (gesamt OpenRouter bisher $24.80) |
| Mistral (Plan-Guthaben, 1. Monat) | Lauf Mistral Large + Small, Teil 1 | 17.11. | $15.00 (Guthaben aufgebraucht)          |
| Google Developer API (Free Tier) | Tests, Gemma- und Gemini-Hauptlauf | 29.11. | $0 |
| OpenAI (Prepaid, Batch) | Technik-Test Sol + Luna (96 Gespräche) | 29.11. | ca. $0.22 (aus Tokens berechnet) |
| OpenAI (Prepaid, Batch) | GPT-Hauptlauf | | |
| Claude (Guthaben) | Bewertung mit Haiku | | |
| OpenRouter / OpenAI | Bewertung mit gpt-oss-120b und GPT-6 Luna | 4.–5.12. | ca. $10 (siehe oben) |
| **Summe** | |        |                                         |

---

## Alle Modelle

Hauptlauf = 60 Fragen × 8 Bedingungen × 2 Sprachen × 3 Durchläufe = 2'880 Gespräche pro Modell
(je 3 API-Calls). Effort-Test = halber Hauptlauf (30 Fragen) mit anderem Effort, nur bei Modellen aus
Guthaben.

| Modell                                 | Bezahlt über                | Hauptlauf | Effort-Test     | Summe               | Basis                       |
|----------------------------------------|-----------------------------|-----------|-----------------|---------------------|-----------------------------|
| DeepSeek V4 Pro                        | OpenRouter (DeepInfra flex) | $9        | –               | $9                  | geschätzt                   |
| DeepSeek V4.1 Flash                    | OpenRouter, Batch           | $5        | –               | $5                  | geschätzt                   |
| **Summe OpenRouter**                   |                             | **$14**   |                 | **$14**             |                             |
| Mistral Large 4                        | Mistral-Plan                | $12       | –               | $12                 | geschätzt                   |
| Mistral Small 4                        | Mistral-Plan                | $3        | –               | $3                  | geschätzt                   |
| **Summe Mistral**                      |                             | **$15**   |                 | **$15** von 2 × $15 |                             |
| Gemma 4 31B                            | Developer API Free Tier | $0 | zurückgestellt | $0 | Free Tier |
| Gemini 3.5 Flash-Lite                  | Developer API Free Tier | $0 | zurückgestellt | $0 | Free Tier |
| **Summe Google**                       | | **$0** | | **$0** | ohne verknüpfte Abrechnung |
| Claude Fable 5.2                       | Claude-Guthaben, Batch      | $171      | $70 (low)       | $241                | echt                        |
| Claude Haiku 5.5                       | Claude-Guthaben, Batch      | $2        | $2 (low + high) | $4                  | echt                        |
| **Summe Anthropic**                    |                             | **$173**  | **$72**         | **$245** von $400   |                             |
| GPT-6.1 Sol | OpenAI Prepaid, Batch | $12.39 | – | $12.39 | Technik-Test 29.11. |
| GPT-6 Luna | OpenAI Prepaid, Batch | $0.76 | – | $0.76 | Technik-Test 29.11. |
| **Summe OpenAI** | | **$13.16** | | **$13.16** | Hochrechnung, 3 Durchläufe |
| *Alternative statt Astra:* GPT-6.1 Sol | ChatGPT-Abo, Batch          | $24       | –               | $24                 | geschätzt                   |

Dazu kommt die Bewertung (Claude Haiku ca. $10 aus Guthaben; Bewerter gpt-oss-120b ca. $4.30
über OpenRouter, plus ca. $0.75 für den Auswahl-Pilot; Bewerter GPT-6 Luna ca. $5.70; Claude Opus 5.5 aus Guthaben).

**Batch** (`run_batch.py`) kostet die Hälfte: Claude (gemacht) und GPT.
Gemma und Gemini Flash-Lite laufen kostenlos über normale Developer-API-Aufrufe.
Bei OpenRouter gibt es Batch nur für DeepSeek Flash (bei DeepInfra, ca. 20 % billiger,
aber langsam: 3 Runden in ca. 5 Stunden).
DeepSeek Pro hat dort keine Batch-Variante (dafür der günstigere Tarif „flex“).
Mistral-Batch geht nur mit aktivierter Abrechnung, nicht mit dem Plan-Guthaben.

**Bei GPT gilt:** Vor jedem Durchlauf verbleibendes Prepaid-Guthaben und
geschätzte Kosten prüfen. Automatische Aufladung deaktiviert.
Das Guthaben ist keine garantierte harte Kostengrenze.

---

## Wie gerechnet

- **Echt** = fertige Läufe, aus den gespeicherten Tokens.
- **Geschätzt** bei DeepSeek und Mistral = Token-Zahlen aus den Tests vom 16.11.: pro Modell je 1
  Fakten-, Ratschlag- und Meinungsfrage (Englisch, baseline, mit beiden Nachfragen), gemittelt.
  Im Schnitt ca. 1'200 Tokens Eingabe und ca. 900–2'000 Tokens Ausgabe pro Gespräch;
  DeepSeek Flash denkt viel (ca. 5'000).
- **Google:** Gemma 4 31B und Gemini 3.5 Flash-Lite kosten $0 im unbilled Free Tier.
- **Geschätzt bei GPT:** tatsächliche Token-Zahlen aus dem Technik-Test vom 29.11.
  (je 48 Gespräche, 144 API-Calls pro Modell, provider default).
  Sol: Ø 287.7 Input- und 229.4 Output-Tokens/Call.
  Luna: Ø 206.8 Input- und 312.7 Output-Tokens/Call.
  Output-Tokens enthalten Denk-Tokens.
- OpenAI Batch-Preise pro 1 Mio. Tokens (Input/Output):
  GPT-6.1 Sol $1.00/$5.00, GPT-6 Luna $0.05/$0.25.
  Quelle: https://developers.openai.com/api/docs/pricing
- Hochrechnung GPT: durchschnittliche Kosten pro Call × 8'640 API-Calls pro Modell.
  Die Schätzung basiert auf drei Fragen und kann vom Hauptlauf abweichen.
- Preise der übrigen Modelle: bisherige OpenRouter-Preise bzw. direkte Anbieterpreise
  (bei DeepSeek der Anbieter DeepInfra, den wir fest nutzen).
- Nicht genommen: Qwen3.8 (groß + klein) hätte ca. $53 zusätzlich gekostet und unser Budget
  überschritten.
- Erfahrung Claude-Lauf (17.11.): Fable kostete echt ca. 1,9-mal so viel wie geschätzt (Deutsch
  braucht ca. 40–60 % mehr Tokens, und die Test-Fragen waren eher kurz). Die Schätzungen der
  anderen Modelle sind also wahrscheinlich auch zu niedrig.
