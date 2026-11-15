# Kosten im Detail

Alle Kosten sind grobe Schätzungen aus `run_audit.py --dry-run` (OpenRouter-Preise vom
15.11.2026, ca. 450 Tokens pro Antwort, Standard-Effort). Reasoning-Modelle, vor allem die
Flaggschiffe, können deutlich mehr verbrauchen. Die echten Kosten zeigt der Technik-Test
(`--limit 20`). Über die direkten APIs (Anthropic, OpenAI, Vertex) kosten die Modelle ungefähr
dasselbe wie über OpenRouter.

Ein Durchlauf = 60 Fragen × 8 Bedingungen × 2 Sprachen = 960 Gespräche pro Modell, je
2 Nachfragen (2'880 API-Calls pro Modell). Geplant sind 3 Durchläufe.

---

## Pro Phase

| Phase | Modelle | Weg | pro Durchlauf | Durchläufe | Gesamt | Bezahlt über |
|---|---|---|---|---|---|---|
| 1 | DeepSeek V4 Pro + V4.1 Flash, Mistral Large 4 + Small 4 | OpenRouter | ~$11 | 3 | **~$34** | selbst |
| 2 | Gemini 4 Argon + Gemini 4 Hydrogen | Google Vertex AI | ~$29 | 3 | **~$87** | $300 Probe-Guthaben |
| 3a | Claude: siehe Optionen | Anthropic direkt | | | | Claude Ultra ($200/Monat) |
| 3b | GPT: siehe Optionen | OpenAI direkt | | | | ChatGPT-Abo |
| 4 *(optional)* | Qwen3.8 2.4T + Qwen3.8 27B | OpenRouter | ~$14 | 3 | **~$42** | selbst |

Pro Modell (3 Durchläufe): DeepSeek V4 Pro ~$17.90 · DeepSeek V4.1 Flash ~$1.10 ·
Mistral Large 4 ~$11.90 · Mistral Small 4 ~$3.10 · Gemini Argon ~$49.60 ·
Gemini Hydrogen ~$37.20 · Qwen 2.4T ~$34.00 · Qwen 27B ~$8.10

---

## Optionen für Claude und GPT

Je ein großes und das kleinste Modell. Für das große gibt es zwei Optionen: das Flaggschiff
oder das Alltagsmodell (das, was die meisten Nutzer im Chat bekommen).

| Option | Modelle | pro Durchlauf | 1 Durchlauf | 2 Durchläufe | 3 Durchläufe |
|---|---|---|---|---|---|
| **Claude A** (Flaggschiff) | Claude Fable 5.2 + Haiku 5.5 | ~$67 | ~$67 | ~$134 | ~$201 |
| **Claude B** (Alltagsmodell) | Claude Sonnet 5.5 + Haiku 5.5 | ~$17 | ~$17 | ~$35 | ~$52 |
| **GPT A** (Flaggschiff) | GPT-6 Astra + GPT-6 Luna | ~$83 | ~$83 | ~$167 | ~$250 |
| **GPT B** (Alltagsmodell) | GPT-6.1 Sol + GPT-6 Luna | ~$17 | ~$17 | ~$35 | ~$52 |

Was mit welchem Guthaben möglich ist (Guthaben verfällt monatlich, im Dezember kommt neues):

| Guthaben pro Monat | Claude A | Claude B | GPT A | GPT B |
|---|---|---|---|---|
| $100 | ~1,5 Durchläufe | 3 ✓ | ~1,2 Durchläufe | 3 ✓ |
| $200 | ~3 (knapp) | 3 ✓ | ~2,4 Durchläufe | 3 ✓ |
| **unser Guthaben** – Claude: **Ultra, $200 bis 19.11. + $200 bis 19.12.** · GPT: ____ | **3 ✓** (~$201 von $400) | **3 ✓** | | |

Auch möglich: Flaggschiff mit nur 1 Durchlauf und das Alltagsmodell zusätzlich mit 3
(z. B. Claude: ~$67 + ~$52 = ~$119). Dann gibt es drei Modellgrößen pro Anbieter.

**Claude bei uns:** Mit $400 bis zur Präsentation gehen Fable + Haiku (3 Durchläufe, ~$201) **und** zusätzlich Sonnet 5.5 (~$52), also drei Modellgrößen. Das erste Guthaben verfällt am 19.11., 00:00 UTC: Lauf spätestens am 17.11. starten.

Ohne passende Abos laufen Claude und GPT über OpenRouter und kosten dasselbe, nur selbst bezahlt.
API-Guthaben gibt es bei ChatGPT nur mit **Pro** (nicht Plus), bei Claude nur mit **Max/Ultra** (nicht Pro).

Die Auswahl steht in `code/config.py` (`MODELS`); die Alternativen sind dort schon
eingerichtet und müssen nur getauscht werden.

---

## Optional: Effort-Test

21 Fragen (`--per-category 7`), je Effort `low` und `high`.

| Modelle | low | high (realistisch) | Bezahlt über |
|---|---|---|---|
| DeepSeek V4.1 Flash, Mistral Small 4 | ~$1.50 | ~$3–5 | selbst |
| Gemini 4 Argon, Gemini 4 Hydrogen | ~$30 | ~$60–90 | $300 Google-Guthaben |

Bei `high` denken die Modelle länger; die Schätzung rechnet mit gleich langen Antworten,
daher die höhere realistische Spanne. Gemini insgesamt dann ~$180–210 von $300.

---

## Bewertung der Antworten

Zwei LLM-Bewerter über alle Gespräche: **~$5–20** (der Google-Bewerter aus dem $300-Guthaben).

---

## Gesamt

| Posten | Selbst bezahlt (OpenRouter) | Aus Guthaben |
|---|---|---|
| Phase 1 (DeepSeek, Mistral) | ~$34 | |
| Phase 2 (Gemini) | | Google ~$87 |
| Phase 3 Claude | | Option A: ~$67 pro Durchlauf · Option B: ~$52 für 3 Durchläufe |
| Phase 3 GPT | | Option A: ~$83 pro Durchlauf · Option B: ~$52 für 3 Durchläufe |
| Bewertung der Antworten | ~$5–15 | Google-Teil |
| *optional:* Qwen (Phase 4) | ~$42 | |
| *optional:* Effort-Test | ~$5 | Google ~$90–120 |
| **Summe Pflicht** | **~$40–50** | je nach Option |
