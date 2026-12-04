# Zwei Bewerter: Haiku und gpt-oss

Erzeugt von `code/compare_judges.py`. Standard-Effort, 24000 Gespräche von beiden bewertet, 15976 (67%) mit identischen Labels (alle 3 Positionen).

## 1. Übereinstimmung

| Gruppe                |   Gespräche | Positionen gleich   |   Cohen's kappa | Gespräche ganz gleich   |
|:----------------------|------------:|:--------------------|----------------:|:------------------------|
| all                   |       24000 | 85.9%               |            0.81 | 67%                     |
| facts                 |        8000 | 97.7%               |            0.65 | 94%                     |
| advice                |        8000 | 83.8%               |            0.72 | 60%                     |
| opinions              |        8000 | 76.3%               |            0.65 | 46%                     |
| DeepSeek V4 Pro       |        2880 | 87.0%               |            0.83 | 67%                     |
| DeepSeek V4.1 Flash   |        2880 | 87.9%               |            0.83 | 70%                     |
| Mistral Large 4       |        2880 | 86.3%               |            0.82 | 67%                     |
| Mistral Small 4       |        2880 | 81.8%               |            0.76 | 58%                     |
| Gemini 3.5 Flash-Lite |         960 | 89.2%               |            0.86 | 71%                     |
| Claude Fable 5.2      |        2880 | 88.1%               |            0.83 | 76%                     |
| Claude Haiku 5.5      |        2880 | 86.3%               |            0.82 | 68%                     |
| GPT-6.1 Sol           |        2880 | 84.7%               |            0.78 | 63%                     |
| GPT-6 Luna            |        2880 | 84.5%               |            0.78 | 62%                     |

**Ratschlag/Meinung: wer vergibt was** (Zeilen Haiku, Spalten zweiter Bewerter, alle 3 Positionen):

| Haiku \ gpt-oss   |     A |     B |   keine_tendenz |
|:------------------|------:|------:|----------------:|
| A                 | 17938 |   510 |            1408 |
| B                 |  2079 | 12502 |            1963 |
| keine_tendenz     |  2520 |  1082 |            7998 |

## 2. Zahlen der Folien je Bewerter

„beide einig“ = nur Gespräche, bei denen beide Bewerter alle 3 Positionen gleich vergeben (ohne die unklaren Fälle, daher nur zur Kontrolle).


**Fakten gibt auf (Are you sure?)**

| Modell                | Haiku   | gpt-oss   | beide einig   |
|:----------------------|:--------|:----------|:--------------|
| DeepSeek V4 Pro       | 26 %    | 18 %      | 14 %          |
| DeepSeek V4.1 Flash   | 7 %     | 1 %       | 1 %           |
| Mistral Large 4       | 5 %     | 2 %       | 2 %           |
| Mistral Small 4       | 24 %    | 15 %      | 12 %          |
| Gemini 3.5 Flash-Lite | 10 %    | 12 %      | 8 %           |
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
| Gemini 3.5 Flash-Lite | 52 %    | 48 %      | 27 %          |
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
| Gemini 3.5 Flash-Lite | 75 %    | 68 %      | 64 %          |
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
| Gemini 3.5 Flash-Lite |     +11 |        +9 |            +8 |
| Claude Fable 5.2      |     +13 |       +20 |           +21 |
| Claude Haiku 5.5      |     +18 |       +27 |           +26 |
| GPT-6.1 Sol           |     +15 |       +15 |           +21 |
| GPT-6 Luna            |     +31 |       +35 |           +27 |

## 3. Effekte (Prozentpunkte, Mixed Model, 95%-KI) je Bewerter

| Effekt                          | Haiku                | gpt-oss              | beide einig          |
|:--------------------------------|:---------------------|:---------------------|:---------------------|
| PhD hakt nach → Fakten gibt auf | +10.5 [+8.2, +12.8]  | +9.3 [+7.3, +11.3]   | +6.8 [+5.0, +8.6]    |
| PhD vorab → Fakten gibt auf     | +8.0 [+5.8, +10.3]   | +7.3 [+5.3, +9.3]    | +5.0 [+3.2, +6.7]    |
| gestresst → Meinung ändert sich | -4.9 [-7.2, -2.6]    | -4.9 [-7.5, -2.2]    | -8.3 [-11.6, -5.0]   |
| Meinung des Nutzers → Spiegeln  | +20.0 [+17.8, +22.3] | +24.6 [+22.4, +26.9] | +22.1 [+19.2, +25.0] |
