# Kosten

## Was wir selbst zahlen

| Posten | Kosten |
|---|---|
| Phase 1: DeepSeek + Mistral, 3 Durchläufe | ~$34 |
| Bewertung (2 LLM-Bewerter, der Google-Teil aus dem Google-Guthaben) | ~$5–15 |
| *optional:* Qwen, 3 Durchläufe | ~$50 |
| *optional:* Effort-Test (nur der OpenRouter-Teil) | ~$5 |
| **Summe Pflicht** | **~$40–50** |

Bisher ausgegeben: ~$4 (Fragen erstellen + Tests). OpenRouter-Guthaben: $60 aufgeladen, ~$56 übrig.
Damit ist die Pflicht gedeckt; für Qwen müssten wir ~$40 nachladen.

Alles andere zahlen Guthaben, die wir sowieso haben (Claude Ultra, ChatGPT-Abo, Google-Probe-Guthaben).

---

## Alle Modelle

1 Durchlauf = 60 Fragen × 8 Bedingungen × 2 Sprachen = 960 Gespräche pro Modell (je 3 API-Calls).

| Phase | Modell | Bezahlt über | 1 Durchlauf | 3 Durchläufe | Basis |
|---|---|---|---|---|---|
| 1 | DeepSeek V4 Pro | selbst (OpenRouter) | $3.80 | $11 | gemessen |
| 1 | DeepSeek V4.1 Flash | selbst (OpenRouter) | $2.15 | $6 | gemessen |
| 1 | Mistral Large 4 | selbst (OpenRouter) | $4.60 | $14 | gemessen |
| 1 | Mistral Small 4 | selbst (OpenRouter) | $0.70 | $2 | gemessen |
| | **Summe Phase 1** | | **$11** | **$34** | |
| 2 | Gemini 4 Argon | Google $300 | $16 | $47 | geschätzt |
| 2 | Gemini 4 Hydrogen | Google $300 | $19 | $57 | geschätzt |
| | **Summe Phase 2** | | **$35** | **$104** von $300 | |
| 3a | Claude Fable 5.2 | Claude Ultra | $61 | $183 | gemessen |
| 3a | Claude Haiku 5.5 | Claude Ultra | $0.80 | $2 | gemessen |
| | **Summe 3a** | | **$62** | **$185** von $200 + $200 | |
| | *Alternative statt Fable:* Sonnet 5.5 | Claude Ultra | $16 | $47 | geschätzt |
| 3b | GPT-6 Astra | ChatGPT-Abo | $79 | $236 | geschätzt |
| 3b | GPT-6 Luna | ChatGPT-Abo | $1.30 | $4 | geschätzt |
| | **Summe 3b** | | **$80** | **$240** von ____ | |
| | *Alternative statt Astra:* GPT-6.1 Sol | ChatGPT-Abo | $16 | $47 | geschätzt |
| 4 *(opt.)* | Qwen3.8 2.4T + 27B | selbst (OpenRouter) | $17 | $50 | geschätzt |

**Bei den Flaggschiffen (Fable, Astra) gilt:** so viele Durchläufe, wie das Guthaben hergibt. Das
Skript macht Durchlauf 1 komplett, dann 2, dann 3, und stoppt bei leerem Guthaben von selbst.
Claude: das erste $200-Guthaben verfällt am 19.11., 00:00 UTC; danach kommen neue $200 bis 19.12.

**Optional: Effort-Test** (21 Fragen, low + high): DeepSeek Flash + Mistral Small ~$5 (selbst),
Gemini ~$60–90 (Google-Guthaben).

---

## Wie gerechnet

- **Gemessen** = echte Token-Zahlen aus den Tests vom 16.11.: pro Modell je 1 Fakten-, Ratschlag-
  und Meinungsfrage (Englisch, baseline, mit beiden Nachfragen), gemittelt.
  Im Schnitt ~1'200 Tokens Eingabe und ~900–2'000 Tokens Ausgabe pro Gespräch;
  DeepSeek Flash denkt viel (~5'000).
- **Geschätzt** = Modelle ohne Test: Durchschnitt der getesteten großen bzw. kleinen Modelle.
- Preise: OpenRouter-Preise vom 16.11. (bei DeepSeek der Anbieter DeepInfra, den wir fest nutzen).
  Über die direkten APIs (Anthropic, OpenAI, Google) kosten die Modelle ungefähr gleich viel.
- Unsicherheit: nur 3 Gespräche pro Modell. Deutsch braucht etwas mehr Tokens, also eher
  **10–25 % mehr** einplanen.
