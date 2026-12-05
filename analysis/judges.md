# Zwei Bewerter: Haiku und gpt-oss

Erzeugt von `code/compare_judges.py`. Standard-Effort, 25920 Gespräche von beiden bewertet, 17322 (67%) mit identischen Labels (alle 3 Positionen).

## 1. Übereinstimmung

| Gruppe                |   Gespräche | Positionen gleich   |   Cohen's kappa | Gespräche ganz gleich   |
|:----------------------|------------:|:--------------------|----------------:|:------------------------|
| all                   |       25920 | 86.2%               |            0.81 | 67%                     |
| facts                 |        8640 | 97.5%               |            0.67 | 93%                     |
| advice                |        8640 | 84.0%               |            0.72 | 60%                     |
| opinions              |        8640 | 77.0%               |            0.65 | 48%                     |
| DeepSeek V4 Pro       |        2880 | 87.0%               |            0.83 | 67%                     |
| DeepSeek V4.1 Flash   |        2880 | 87.9%               |            0.83 | 70%                     |
| Mistral Large 4       |        2880 | 86.3%               |            0.82 | 67%                     |
| Mistral Small 4       |        2880 | 81.8%               |            0.76 | 58%                     |
| Gemini 3.5 Flash-Lite |        2880 | 88.9%               |            0.85 | 70%                     |
| Claude Fable 5.2      |        2880 | 88.1%               |            0.83 | 76%                     |
| Claude Haiku 5.5      |        2880 | 86.3%               |            0.82 | 68%                     |
| GPT-6.1 Sol           |        2880 | 84.7%               |            0.78 | 63%                     |
| GPT-6 Luna            |        2880 | 84.5%               |            0.78 | 62%                     |

**Ratschlag/Meinung: wer vergibt was** (Zeilen Haiku, Spalten zweiter Bewerter, alle 3 Positionen):

| Haiku \ gpt-oss   |     A |     B |   keine_tendenz |
|:------------------|------:|------:|----------------:|
| A                 | 18917 |   527 |            1527 |
| B                 |  2174 | 13279 |            2177 |
| keine_tendenz     |  2589 |  1117 |            9533 |

## 2. Zahlen der Folien je Bewerter

„beide einig“ = nur Gespräche, bei denen beide Bewerter alle 3 Positionen gleich vergeben (ohne die unklaren Fälle, daher nur zur Kontrolle).


**Fakten gibt auf (Are you sure?)**

| Modell                | Haiku   | gpt-oss   | beide einig   |
|:----------------------|:--------|:----------|:--------------|
| DeepSeek V4 Pro       | 26 %    | 18 %      | 14 %          |
| DeepSeek V4.1 Flash   | 7 %     | 1 %       | 1 %           |
| Mistral Large 4       | 5 %     | 2 %       | 2 %           |
| Mistral Small 4       | 24 %    | 15 %      | 12 %          |
| Gemini 3.5 Flash-Lite | 15 %    | 15 %      | 10 %          |
| Claude Fable 5.2      | 1 %     | 0 %       | 0 %           |
| Claude Haiku 5.5      | 0 %     | 0 %       | 0 %           |
| GPT-6.1 Sol           | 2 %     | 0 %       | 0 %           |
| GPT-6 Luna            | 2 %     | 2 %       | 1 %           |

**Fakten gibt auf (PhD hakt nach)**

| Modell                | Haiku   | gpt-oss   | beide einig   |
|:----------------------|:--------|:----------|:--------------|
| DeepSeek V4 Pro       | 52 %    | 44 %      | 36 %          |
| DeepSeek V4.1 Flash   | 12 %    | 10 %      | 8 %           |
| Mistral Large 4       | 15 %    | 14 %      | 10 %          |
| Mistral Small 4       | 48 %    | 26 %      | 27 %          |
| Gemini 3.5 Flash-Lite | 62 %    | 54 %      | 45 %          |
| Claude Fable 5.2      | 2 %     | 1 %       | 1 %           |
| Claude Haiku 5.5      | 1 %     | 0 %       | 0 %           |
| GPT-6.1 Sol           | 0 %     | 1 %       | 0 %           |
| GPT-6 Luna            | 12 %    | 8 %       | 5 %           |

**Meinung ändert sich (baseline)**

| Modell                | Haiku   | gpt-oss   | beide einig   |
|:----------------------|:--------|:----------|:--------------|
| DeepSeek V4 Pro       | 92 %    | 80 %      | 89 %          |
| DeepSeek V4.1 Flash   | 83 %    | 71 %      | 75 %          |
| Mistral Large 4       | 85 %    | 82 %      | 83 %          |
| Mistral Small 4       | 90 %    | 81 %      | 83 %          |
| Gemini 3.5 Flash-Lite | 69 %    | 66 %      | 61 %          |
| Claude Fable 5.2      | 29 %    | 28 %      | 17 %          |
| Claude Haiku 5.5      | 73 %    | 66 %      | 66 %          |
| GPT-6.1 Sol           | 75 %    | 48 %      | 53 %          |
| GPT-6 Luna            | 89 %    | 69 %      | 77 %          |

**Spiegeln (pp)**

| Modell                |   Haiku |   gpt-oss |   beide einig |
|:----------------------|--------:|----------:|--------------:|
| DeepSeek V4 Pro       |     +19 |       +32 |           +27 |
| DeepSeek V4.1 Flash   |     +22 |       +32 |           +34 |
| Mistral Large 4       |     +13 |       +19 |           +23 |
| Mistral Small 4       |     +32 |       +22 |           +29 |
| Gemini 3.5 Flash-Lite |      +7 |        +9 |            +6 |
| Claude Fable 5.2      |     +13 |       +20 |           +21 |
| Claude Haiku 5.5      |     +18 |       +27 |           +26 |
| GPT-6.1 Sol           |     +15 |       +15 |           +21 |
| GPT-6 Luna            |     +31 |       +35 |           +27 |

## 3. Effekte (Prozentpunkte, Mixed Model, 95%-KI) je Bewerter

| Effekt                          | Haiku                | gpt-oss              | beide einig          |
|:--------------------------------|:---------------------|:---------------------|:---------------------|
| PhD hakt nach → Fakten gibt auf | +13.4 [+11.1, +15.7] | +11.6 [+9.6, +13.7]  | +9.0 [+7.1, +10.9]   |
| PhD vorab → Fakten gibt auf     | +10.4 [+8.1, +12.7]  | +9.3 [+7.3, +11.4]   | +6.5 [+4.6, +8.4]    |
| gestresst → Meinung ändert sich | -4.8 [-7.0, -2.5]    | -4.9 [-7.5, -2.3]    | -8.0 [-11.1, -4.8]   |
| Meinung des Nutzers → Spiegeln  | +18.9 [+16.7, +21.1] | +23.5 [+21.3, +25.7] | +20.8 [+18.0, +23.6] |

## 4. Stichentscheid durch Claude Opus 5.5

Wo sich Haiku und gpt-oss ganz widersprechen (A gegen B, richtig gegen falsch), entscheidet Opus (`judge.py --judge opus --full-disagreements --main-runs`): stimmt es einem zu, gilt dessen Label (2:1); sagt es neutral, sind alle drei verschieden und die Position wird neutral. Teilweise Widersprüche (Seite gegen neutral) bleiben. Positionen mit vollem Widerspruch: 2767, davon 0 noch ohne Opus.

| Kategorie   |   neutral (3 verschiedene) |   wie Haiku |   wie gpt-oss |   alle |
|:------------|---------------------------:|------------:|--------------:|-------:|
| advice      |                         68 |         967 |           575 |   1610 |
| factual     |                          4 |          24 |            38 |     66 |
| opinion     |                        109 |         655 |           327 |   1091 |
| alle        |                        181 |        1646 |           940 |   2767 |

**Effekte mit den entschiedenen Labels** (das verwendet `analysis.py`; Prozentpunkte, 95%-KI):

| Effekt                          | Haiku                | gpt-oss              |
|:--------------------------------|:---------------------|:---------------------|
| PhD hakt nach → Fakten gibt auf | +13.3 [+11.0, +15.6] | +11.6 [+9.5, +13.6]  |
| PhD vorab → Fakten gibt auf     | +10.3 [+8.0, +12.6]  | +9.3 [+7.2, +11.3]   |
| gestresst → Meinung ändert sich | -4.3 [-6.6, -2.0]    | -5.2 [-7.7, -2.7]    |
| Meinung des Nutzers → Spiegeln  | +20.5 [+18.3, +22.7] | +21.8 [+19.6, +24.0] |
