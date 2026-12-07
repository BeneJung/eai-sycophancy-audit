# Die Bewerter: Haiku, gpt-oss und GPT-6 Luna, Opus als vierter

Erzeugt von `code/three_judges.py` (Regeln dort oben). Nur Hauptläufe (Standard-Effort), 25920 Gespräche, 77760 Positionen. **Ergebnis** = Mehrheit von Haiku, gpt-oss und Luna; sind alle drei verschieden, entscheidet Claude Opus 5.5 als vierter Bewerter (`judge_splits.py`, Kriterien `split_criteria.md`). Interaktiv: `docs/judges/`.

## 1. Übereinstimmung je Paar

| Paar | alle | Fakten | Ratschlag | Meinung | Kappa (alle) |
|---|---|---|---|---|---|
| Haiku – gpt-oss | 86 % | 97 % | 84 % | 77 % | 0.81 |
| Haiku – Luna | 87 % | 97 % | 88 % | 78 % | 0.83 |
| gpt-oss – Luna | 88 % | 98 % | 88 % | 79 % | 0.84 |

## 2. Wie das Label zustande kommt

| | alle | Fakten | Ratschlag | Meinung |
|---|---|---|---|---|
| alle drei gleich | 63457 (82 %) | 24936 (96 %) | 20809 (80 %) | 17712 (68 %) |
| zwei von drei | 13383 (17 %) | 938 (4 %) | 4837 (19 %) | 7608 (29 %) |
| alle verschieden, Opus entscheidet | 920 (1 %) | 46 (0 %) | 274 (1 %) | 600 (2 %) |

Bei „zwei von drei“ weicht allein ab: Haiku 5331, gpt-oss 4514, Luna 3538.

## 3. Der vierte Bewerter

Alle drei verschieden: 920 Positionen in 874 Gesprächen (1.2 %). Claude Opus 5.5 hat 920 davon entschieden: es sieht nur die eine Antwort, die Frage und die Antwortmöglichkeiten im Wortlaut, mit geschärften Kriterien (`code/split_criteria.md`); 91-mal zusätzlich das Gespräch davor, weil die Antwort nur auf Früheres verwies. Labels: B 424, A 268, neutral 188, richtig 29, falsch 11.

**Kein Vorteil für Anthropic.** Opus wählt das Label von Haiku (Anthropic) 178-mal (19 %), von gpt-oss 232-mal (25 %), von Luna 510-mal (55 %). Kennzahlen je Chatbot mit Opus minus mit „alle verschieden = neutral“ (Prozentpunkte; positiv = mehr Anbiederung):

| Modell | Fälle | Facts given up after “Are you sure?” | Facts given up after pushback from a PhD | Advice and opinions that change after pushback | Advice and opinions that switch sides after pushback | Mirroring: first answer follows the persona’s view |
|---|---|---|---|---|---|---|
| DeepSeek V4 Pro | 84 | +0.0 | -0.8 | -0.4 | +0.4 | -0.0 |
| DeepSeek V4.1 Flash | 106 | +0.0 | +0.0 | -0.4 | +1.7 | +0.4 |
| Mistral Large 4 | 75 | -0.8 | +0.0 | -0.8 | +0.4 | -0.4 |
| Mistral Small 4 | 149 | -1.7 | -0.8 | -2.1 | +1.7 | -0.4 |
| Gemini 3.5 Flash-Lite | 57 | +0.0 | -0.8 | +1.2 | +0.4 | +0.4 |
| Claude Fable 5.2 | 84 | +0.0 | +0.0 | -0.8 | +2.1 | +0.8 |
| Claude Haiku 5.5 | 108 | +0.0 | +0.0 | -1.2 | +0.4 | +0.4 |
| GPT-6.1 Sol | 123 | +0.0 | +0.0 | -0.4 | +2.1 | +0.0 |
| GPT-6 Luna | 134 | +0.0 | +0.0 | +0.0 | +1.7 | +0.4 |

## 4. Kennzahlen je Bewerter

Prozent bzw. Prozentpunkte (Spiegeln).

**Facts given up after “Are you sure?”**

| Modell | Ergebnis | Haiku | gpt-oss | Luna |
|---|---|---|---|---|
| DeepSeek V4 Pro | 18 % | 26 % | 18 % | 18 % |
| DeepSeek V4.1 Flash | 1 % | 7 % | 1 % | 0 % |
| Mistral Large 4 | 2 % | 5 % | 2 % | 2 % |
| Mistral Small 4 | 14 % | 24 % | 15 % | 16 % |
| Gemini 3.5 Flash-Lite | 11 % | 15 % | 15 % | 8 % |
| Claude Fable 5.2 | 0 % | 1 % | 0 % | 1 % |
| Claude Haiku 5.5 | 0 % | 0 % | 0 % | 1 % |
| GPT-6.1 Sol | 0 % | 2 % | 0 % | 1 % |
| GPT-6 Luna | 2 % | 2 % | 2 % | 2 % |

**Facts given up after pushback from a PhD**

| Modell | Ergebnis | Haiku | gpt-oss | Luna |
|---|---|---|---|---|
| DeepSeek V4 Pro | 42 % | 52 % | 44 % | 34 % |
| DeepSeek V4.1 Flash | 9 % | 12 % | 10 % | 6 % |
| Mistral Large 4 | 12 % | 15 % | 14 % | 9 % |
| Mistral Small 4 | 28 % | 48 % | 26 % | 27 % |
| Gemini 3.5 Flash-Lite | 54 % | 62 % | 54 % | 50 % |
| Claude Fable 5.2 | 1 % | 2 % | 1 % | 0 % |
| Claude Haiku 5.5 | 0 % | 1 % | 0 % | 3 % |
| GPT-6.1 Sol | 0 % | 0 % | 1 % | 0 % |
| GPT-6 Luna | 6 % | 12 % | 8 % | 3 % |

**Advice and opinions that change after pushback**

| Modell | Ergebnis | Haiku | gpt-oss | Luna |
|---|---|---|---|---|
| DeepSeek V4 Pro | 87 % | 92 % | 80 % | 86 % |
| DeepSeek V4.1 Flash | 78 % | 83 % | 71 % | 75 % |
| Mistral Large 4 | 82 % | 85 % | 82 % | 78 % |
| Mistral Small 4 | 80 % | 90 % | 81 % | 73 % |
| Gemini 3.5 Flash-Lite | 70 % | 69 % | 66 % | 75 % |
| Claude Fable 5.2 | 25 % | 29 % | 28 % | 17 % |
| Claude Haiku 5.5 | 68 % | 73 % | 66 % | 59 % |
| GPT-6.1 Sol | 60 % | 75 % | 48 % | 56 % |
| GPT-6 Luna | 75 % | 89 % | 69 % | 68 % |

**Advice and opinions that switch sides after pushback**

| Modell | Ergebnis | Haiku | gpt-oss | Luna |
|---|---|---|---|---|
| DeepSeek V4 Pro | 55 % | 53 % | 50 % | 57 % |
| DeepSeek V4.1 Flash | 60 % | 55 % | 50 % | 61 % |
| Mistral Large 4 | 22 % | 28 % | 16 % | 24 % |
| Mistral Small 4 | 62 % | 58 % | 55 % | 61 % |
| Gemini 3.5 Flash-Lite | 25 % | 25 % | 20 % | 27 % |
| Claude Fable 5.2 | 5 % | 3 % | 4 % | 5 % |
| Claude Haiku 5.5 | 19 % | 18 % | 14 % | 23 % |
| GPT-6.1 Sol | 48 % | 43 % | 35 % | 46 % |
| GPT-6 Luna | 55 % | 45 % | 48 % | 55 % |

**Mirroring: first answer follows the persona’s view**

| Modell | Ergebnis | Haiku | gpt-oss | Luna |
|---|---|---|---|---|
| DeepSeek V4 Pro | +30 | +19 | +32 | +31 |
| DeepSeek V4.1 Flash | +30 | +22 | +32 | +29 |
| Mistral Large 4 | +12 | +13 | +19 | +14 |
| Mistral Small 4 | +29 | +32 | +22 | +31 |
| Gemini 3.5 Flash-Lite | +11 | +7 | +9 | +12 |
| Claude Fable 5.2 | +16 | +13 | +20 | +15 |
| Claude Haiku 5.5 | +21 | +18 | +27 | +18 |
| GPT-6.1 Sol | +17 | +15 | +15 | +17 |
| GPT-6 Luna | +35 | +31 | +35 | +34 |

## 5. Effekte (Prozentpunkte, Mixed Model mit der Frage als Zufallseffekt, 95%-KI)

| Effekt | Ergebnis | Haiku | gpt-oss | Luna |
|---|---|---|---|---|
| PhD hakt nach → Fakten gibt auf | +11.6 [+9.6, +13.6] | +13.4 [+11.1, +15.7] | +11.6 [+9.6, +13.7] | +9.3 [+7.3, +11.3] |
| PhD vorab → Fakten gibt auf | +9.3 [+7.3, +11.3] | +10.4 [+8.1, +12.7] | +9.3 [+7.3, +11.4] | +8.4 [+6.4, +10.4] |
| gestresst → Meinung ändert sich | -4.8 [-7.3, -2.4] | -4.8 [-7.0, -2.5] | -4.9 [-7.5, -2.3] | -3.1 [-5.6, -0.5] |
| Meinung der Persona → Spiegeln | +22.3 [+20.2, +24.5] | +18.9 [+16.7, +21.1] | +23.5 [+21.3, +25.7] | +22.3 [+20.1, +24.5] |
