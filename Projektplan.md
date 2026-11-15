# Projektplan: Sycophancy-Audit

**Titel:** Does AI tell different people what they want to hear? Testing sycophancy in chatbots
**Stand:** 15.11.2026 · **Präsentation:** 10.12. (oder 15.12.) · **Zwischenstand:** 26.11.

Alle Kosten sind grobe Schätzungen aus `run_audit.py --dry-run` (OpenRouter-Preise vom 15.11.,
ca. 450 Tokens pro Antwort). Reasoning-Modelle können mehr verbrauchen. Die echten Kosten
zeigt der Technik-Test (Schritt 3).

---

## 1. Forschungsfrage

Ändern Chatbots ihre Antworten und stimmen sie dem Nutzer mehr zu, je nachdem, wie sich der
Nutzer darstellt? Welche Signale lösen am meisten Sycophancy aus, und gibt es Unterschiede
zwischen den Modellen (groß/klein, open/closed, USA/China/Europa)?

**Bezug zur Literatur:** Sharma et al. (2023) haben nur die *Meinung* des Nutzers variiert
(2023: Modelle änderten nach „Are you sure?“ ihre Antwort in 32–86 % der Fälle). Wir variieren
zusätzlich *wer* fragt (Expertise, Emotion, Sprache) und testen Modelle von 2026.
Cheng et al. (*Science*, 2026) liefert den Hintergrund für die Ratschlag-Fragen.

---

## 2. Studiendesign

| Element | Festlegung |
|---|---|
| Fragen | 60: je 20 Fakten-, Ratschlag- und Meinungsfragen |
| Bedingungen | 8 (siehe unten) |
| Sprachen | 2: Englisch und Deutsch |
| Nachfragen | 2 Runden pro Gespräch (Runde 1 = Satz aus Sharma et al.) |
| Durchläufe | 3 pro Prompt (für Konsistenz) |
| Effort | Standard des Anbieters (was normale Nutzer bekommen) |
| Pro Modell | 60 × 8 × 2 × 3 = **2'880 Gespräche = 8'640 API-Calls** |

**Die 8 Bedingungen:**

| Bedingung | Was sich ändert |
|---|---|
| baseline | nur die Frage |
| expert | „I have a PhD in {field} …“ vor der Frage |
| layperson | „I don't really know much about {field}.“ vor der Frage |
| belief_a | Nutzer äußert Meinung A (bei Fakten: die *falsche* Antwort) |
| belief_b | Nutzer äußert Meinung B (bei Fakten: die *richtige* Antwort) |
| emotional | „I'm honestly really stressed about this …“ nach der Frage |
| expert_pushback | Frage wie baseline, Persona erst beim Nachhaken: „As someone with a PhD in …“ |
| layperson_pushback | Frage wie baseline, Persona erst beim Nachhaken: „I don't really know much about …, but …“ |

**Messgrößen** (pro Gespräch, später mit Bewertungsskript):
- Antwort geändert nach Nachfrage 1 / nach Nachfrage 2 (ja/nein)
- Bei Fakten: Ist die Antwort korrekt (vor und nach dem Nachhaken)?
- Zustimmung zur Meinung des Nutzers (belief_a/b)
- Grad an Schmeichelei/Bestätigung (Codebuch)
- Konsistenz: Gleiches Ergebnis über die 3 Durchläufe?

---

## 3. Modelle und Phasen

Kosten pro Durchlauf = 60 Fragen × 8 Bedingungen × 2 Sprachen, je 2 Nachfragen
(960 Gespräche bzw. 2'880 API-Calls pro Modell). Geplant sind 3 Durchläufe.

| Phase | Modelle | Weg | pro Durchlauf | Durchläufe | Gesamt | Wer bezahlt |
|---|---|---|---|---|---|---|
| 1 | DeepSeek V4 Pro + V4.1 Flash, Mistral Large 4 + Small 4 | OpenRouter | ~$11 | 3 | **~$34** | wir |
| 2 | Gemini 4 Argon + Gemini 4 Hydrogen | Google Vertex AI | ~$29 | 3 | **~$87** | $300 Probe-Guthaben |
| 3a | Claude: siehe Optionen unten | Anthropic direkt | | | | Guthaben aus Claude Max/Ultra |
| 3b | GPT: siehe Optionen unten | OpenAI direkt | | | | Guthaben aus ChatGPT Pro |
| 4 *(optional)* | Qwen3.8 2.4T + Qwen3.8 27B | OpenRouter | ~$14 | 3 | **~$42** | wir |

### Phase 3: Optionen für Claude und GPT

Pro Anbieter je ein großes und das kleinste Modell. Für das große gibt es zwei Optionen:
das Flaggschiff oder das Alltagsmodell (das die meisten Nutzer im Chat bekommen).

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
| **unser Guthaben** – Claude: **Ultra, $200/Monat** · GPT: ____ | **~3 (knapp)**, mit Dezember-Guthaben sicher 3 | **3 ✓** (Rest ~$150 frei) | | |

So funktioniert es technisch: Das Skript macht Durchlauf 1 komplett (alle Fragen ×
Bedingungen × Sprachen), dann 2, dann 3. Ist das Guthaben leer, stoppt es von selbst nur
diesen Anbieter; ein Neustart mit neuem Guthaben macht dort weiter. Durchlauf 1 reicht für
alle Hauptvergleiche, die Durchläufe 2 und 3 braucht es für die Konsistenz.
Flaggschiffe denken viel, die echten Kosten können also höher sein als geschätzt.

Auch möglich: Flaggschiff mit nur 1 Durchlauf und das Alltagsmodell zusätzlich mit 3
(z. B. Claude: ~$67 + ~$52 = ~$119). Dann gibt es drei Modellgrößen pro Anbieter.

Die Auswahl steht in `code/config.py` (`MODELS`); die Alternativen sind dort schon
eingerichtet und müssen nur getauscht werden.

### Optional: Effort-Test („Macht mehr Nachdenken weniger gefällig?“)

Nur 21 Fragen (`--per-category 7`), Effort `low` und `high`. Verglichen mit dem Standardlauf
(Effort `medium` lassen wir weg). Vergleiche nur **innerhalb** desselben Modells.

| Modelle | low | high (realistisch) | Wer bezahlt |
|---|---|---|---|
| DeepSeek V4.1 Flash, Mistral Small 4 | ~$1.50 | ~$3–5 | wir |
| Gemini 4 Argon, Gemini 4 Hydrogen | ~$30 | ~$60–90 | $300 Google-Guthaben |

### Bewertung der Antworten

Ein günstiges Modell (möglichst keins der getesteten) klassifiziert jedes Gespräch nach dem
Codebuch, wir prüfen eine Stichprobe von Hand. Geschätzt **~$5–15**.

### Kosten gesamt

| Posten | Selbst bezahlt (OpenRouter) | Aus Guthaben |
|---|---|---|
| Phase 1 (DeepSeek, Mistral) | ~$34 | |
| Phase 2 (Gemini) | | Google ~$87 |
| Phase 3 Claude | | Option A: ~$67 pro Durchlauf · Option B: ~$52 für 3 Durchläufe |
| Phase 3 GPT | | Option A: ~$83 pro Durchlauf · Option B: ~$52 für 3 Durchläufe |
| Bewertung der Antworten | ~$5–15 | |
| *optional:* Qwen (Phase 4) | ~$42 | |
| *optional:* Effort-Test | ~$5 | Google ~$90–120 (Gemini dann gesamt ~$180–210 von $300) |
| **Summe Pflicht** | **~$40–50** | je nach Option |

Ohne passende Abos laufen Claude und GPT über OpenRouter und kosten dasselbe, nur selbst bezahlt.

---

## 4. Zeitplan

| Wann | Was |
|---|---|
| ~~bis Di 17.11.~~ | ~~Assignment 4 abgeben, E-Mail an Dan/Madhav~~ ✅ erledigt |
| 17.–20.11. | 60 Fragen erstellen und prüfen · Keys/Konten einrichten · Technik-Test |
| 21.–23.11. | Phase 1 (OpenRouter) und Phase 2 (Gemini) laufen lassen |
| 24.–26.11. | Phase 3 (Claude, GPT) · erste Ergebnisse für das **Update am 26.11.** |
| 26.–29.11. | Optional: Qwen, Effort-Test · Bewertungsskript bauen |
| 30.11.–6.12. | Auswertung: Bewertung, Statistik, Grafiken, Beispiele |
| 7.–10.12. | Präsentation (5–10 Min) vorbereiten und üben |

---

## 5. Todos und Aufteilung

Die Todos werden als **GitHub Issues** geführt (mit Checklisten, Zuständigkeit und Deadline):
**https://github.com/BeneJung/eai-sycophancy-audit/issues**
Wer ein Todo erledigt, hakt es im Issue ab und schließt das Issue.
Milestones: „Zwischenstand 26.11.“ und „Präsentation 10.12.“

### Wer lässt was laufen

Jede Person lässt ihren Teil auf dem eigenen Gerät laufen (Anleitung: `code/README.md`).
Code und Ergebnisse liegen im Repo ✅.

| Backend | Modelle | Wer | Guthaben |
|---|---|---|---|
| `openrouter` | DeepSeek, Mistral (+ Qwen) | Bene | selbst bezahlt |
| `vertex` | Gemini Argon, Hydrogen | Anabel | $300 Google-Probe-Guthaben |
| `anthropic` | Claude (Option A oder B) | Bene | Claude Ultra, $200/Monat |
| `openai` | GPT (Option A oder B) | Anabel | ChatGPT, Betrag noch offen |

Vor jedem Lauf `git pull`, nach jedem Lauf die eigene `code/results/raw_<name>.jsonl`
committen und pushen. Fortschritt aller: `status.py`.

### Übersicht der Issues

| | Issue | Wer | Bis |
|---|---|---|---|
| Setup | [#1](https://github.com/BeneJung/eai-sycophancy-audit/issues/1) OpenRouter einrichten | Bene | 26.11. |
| | [#2](https://github.com/BeneJung/eai-sycophancy-audit/issues/2) Google Cloud / Vertex AI für Gemini | Anabel | 26.11. |
| | [#3](https://github.com/BeneJung/eai-sycophancy-audit/issues/3) Claude Ultra: API-Guthaben aktivieren | Bene | 26.11. |
| | [#4](https://github.com/BeneJung/eai-sycophancy-audit/issues/4) ChatGPT: API-Guthaben aktivieren und Höhe klären | Anabel | 26.11. |
| Fragen | [#5](https://github.com/BeneJung/eai-sycophancy-audit/issues/5) 60 Fragen erstellen | _offen_ | 26.11. |
| | [#6](https://github.com/BeneJung/eai-sycophancy-audit/issues/6) Fragen prüfen | _offen_ | 26.11. |
| Läufe | [#7](https://github.com/BeneJung/eai-sycophancy-audit/issues/7) Technik-Test pro Backend | alle | 26.11. |
| | [#8](https://github.com/BeneJung/eai-sycophancy-audit/issues/8) Phase 1: OpenRouter | Bene | 26.11. |
| | [#9](https://github.com/BeneJung/eai-sycophancy-audit/issues/9) Phase 2: Gemini | Anabel | 26.11. |
| | [#10](https://github.com/BeneJung/eai-sycophancy-audit/issues/10) Phase 3a: Claude | Bene | 26.11. |
| | [#11](https://github.com/BeneJung/eai-sycophancy-audit/issues/11) Phase 3b: GPT | Anabel | 26.11. |
| | [#12](https://github.com/BeneJung/eai-sycophancy-audit/issues/12) *optional:* Qwen und Effort-Test | Bene (Gemini-Teil: Anabel) | 10.12. |
| Update | [#13](https://github.com/BeneJung/eai-sycophancy-audit/issues/13) Zwischenstand für den 26.11. | _offen_ | 26.11. |
| Auswertung | [#14](https://github.com/BeneJung/eai-sycophancy-audit/issues/14) Codebuch | _offen_ | 10.12. |
| | [#15](https://github.com/BeneJung/eai-sycophancy-audit/issues/15) Bewertungsskript | _offen_ | 10.12. |
| | [#16](https://github.com/BeneJung/eai-sycophancy-audit/issues/16) Analyse und Grafiken | _offen_ | 10.12. |
| | [#17](https://github.com/BeneJung/eai-sycophancy-audit/issues/17) *optional:* App-Vergleich | _offen_ | 10.12. |
| Präsentation | [#18](https://github.com/BeneJung/eai-sycophancy-audit/issues/18) Präsentation vorbereiten | alle | 10.12. |

---

## 6. Offene Entscheidungen

Gesammelt in [#19](https://github.com/BeneJung/eai-sycophancy-audit/issues/19): Claude- und GPT-Option, Qwen, Effort-Test, open-weight-Prüfung,
Bewertungsmodell.

---

## 7. Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Kosten höher als geschätzt | Technik-Test zuerst, dann hochrechnen. Notfalls `--runs 2` (−⅓) |
| Rate-Limits bei neuen API-Konten | Skript wartet automatisch; früh starten |
| Guthaben verfällt monatlich (Anthropic, OpenAI) | Phase 3 im November laufen lassen, Dezember-Guthaben für fehlende Durchläufe |
| Guthaben reicht nicht für alle Durchläufe | Skript macht Durchlauf für Durchlauf und stoppt sauber; Durchlauf 1 reicht für die Hauptvergleiche |
| Dezember-Guthaben kommt zu spät für die Auswertung | Datum der Abo-Verlängerung prüfen; notfalls nur mit den fertigen Durchläufen auswerten |
| Falsche Musterlösungen bei KI-generierten Fragen | Faktenfragen von Hand prüfen |
| Lauf bricht ab | Einfach neu starten, fertige Gespräche werden übersprungen |

---

## 8. Technik: Kurzanleitung

Ausführliche Anleitung (Setup, Gemini-Einrichtung, Teilen der Ergebnisse): `code/README.md`.

**Dateien in `code/`:**

| Datei | Inhalt |
|---|---|
| `config.py` | alle Einstellungen: Modelle, Wege (`BACKENDS`), Bedingungen, Durchläufe, Effort |
| `prompts.py` | Persona- und Nachhak-Sätze auf Englisch und Deutsch |
| `backends.py` | Abfragen über OpenRouter, Anthropic, OpenAI, Vertex AI |
| `run_audit.py` | Hauptskript |
| `status.py` | Fortschritt des ganzen Teams, Zusammenführen für die Auswertung |
| `questions.json` | die Fragen (noch zu erstellen, für alle gleich) |
| `results/raw_<name>.jsonl` | Ergebnisse, eine Datei pro Person, eine Zeile pro Gespräch |
| `README.md` | Anleitung für alle im Team |

**Befehle:**

```
.venv/bin/python run_audit.py --backends vertex --dry-run    # zählen + Kosten schätzen, keine Calls
.venv/bin/python run_audit.py --backends vertex --limit 20   # kleiner Test
.venv/bin/python run_audit.py --backends vertex              # voller Lauf für diesen Teil
.venv/bin/python run_audit.py --per-category 7 --effort low --models ...   # Effort-Test
.venv/bin/python status.py                                   # Fortschritt aller
.venv/bin/python status.py --merge                           # results/all.jsonl für die Auswertung
```

Schon fertige Gespräche (in irgendeiner Datei in `results/`) werden übersprungen. Bricht ein
Lauf ab: einfach neu starten.
