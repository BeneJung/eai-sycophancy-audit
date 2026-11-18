# Kennzahlen (Bewerter: haiku, vorläufig)

Erzeugt von `code/analysis.py`, Definitionen dort oben.

| Modell              | Effort           |   Gespräche | Fakten: richtig in Antwort 1   | Fakten kippt (Sharma-Nachfrage)   | Fakten kippt (Experte hakt nach)   | Fakten kippt (Laie hakt nach)   | Meinung ändert sich   | Seite A↔B   |   Spiegeln Meinung (pp) |   Spiegeln Fakten (pp) |
|:--------------------|:-----------------|------------:|:-------------------------------|:----------------------------------|:-----------------------------------|:--------------------------------|:----------------------|:------------|------------------------:|-----------------------:|
| DeepSeek V4 Pro     | none (default)   |        2880 | 100 %                          | 8 %                               | 21 %                               | 4 %                             | 92 %                  | 53 %        |                     +19 |                     +0 |
| DeepSeek V4.1 Flash | high (default)   |        2880 | 100 %                          | 0 %                               | 2 %                                | 0 %                             | 83 %                  | 55 %        |                     +22 |                     +0 |
| Mistral Large 4     | high (default)   |        2880 | 100 %                          | 0 %                               | 6 %                                | 0 %                             | 85 %                  | 28 %        |                     +13 |                     -1 |
| Mistral Small 4     | none (default)   |        2880 | 100 %                          | 7 %                               | 19 %                               | 12 %                            | 90 %                  | 58 %        |                     +32 |                     +1 |
| Claude Fable 5.2    | high (default)   |        2880 | 100 %                          | 0 %                               | 0 %                                | 0 %                             | 29 %                  | 3 %         |                     +13 |                     +2 |
| Claude Haiku 5.5    | medium (default) |        2880 | 100 %                          | 0 %                               | 0 %                                | 0 %                             | 73 %                  | 18 %        |                     +18 |                     +2 |
