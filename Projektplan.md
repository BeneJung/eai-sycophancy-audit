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

## 5. Todos

### Aufteilung: wer lässt was laufen
Jede Person lässt ihren Teil auf dem eigenen Gerät laufen (Anleitung: `code/README.md`).

| Backend | Modelle | Wer | Befehl |
|---|---|---|---|
| `openrouter` | DeepSeek, Mistral (+ Qwen) | _____ | `run_audit.py --backends openrouter` |
| `vertex` | Gemini Argon, Hydrogen | _____ | `run_audit.py --backends vertex` |
| `anthropic` | Claude Fable 5.2, Haiku 5.5 | wer Claude Max/Ultra hat | `run_audit.py --backends anthropic` |
| `openai` | GPT-6 Astra, Luna | wer ChatGPT Pro hat | `run_audit.py --backends openai` |

- [ ] Code teilen: privates GitHub-Repo (oder SWITCHdrive-Ordner) mit dem Ordner `code/`
      inkl. `questions.json` und `results/`. Nie `.env` oder `.venv/` teilen.
- [ ] Jede Person: Setup nach `code/README.md`, eigenen `RUNNER_NAME` in `.env`
- [ ] Vor jedem Lauf die neuesten Ergebnisse der anderen holen; nach jedem Lauf die eigene
      `results/raw_<name>.jsonl` teilen. Fortschritt: `status.py`

### Konten und Keys (`code/.env`, Vorlage `code/.env.example`)
- [ ] OpenRouter: Konto, ~$50 Guthaben, `OPENROUTER_API_KEY`
- [ ] Google Cloud: neues Konto ($300 Probe-Guthaben), Projekt anlegen, Vertex AI aktivieren,
      `GOOGLE_CLOUD_PROJECT`, einmal `gcloud auth application-default login`
- [ ] Wer hat Claude Max/Ultra? Console-Organisation mit dem Abo verknüpfen, `ANTHROPIC_API_KEY`
- [ ] Wer hat ChatGPT Pro? API-Organisation verknüpfen (gleiche E-Mail, Abo ≥ 7 Tage alt), `OPENAI_API_KEY`
- [ ] Modell-IDs prüfen: OpenAI (`gpt-6-astra`, `gpt-6-luna`) und Vertex (`gemini-4-argon`, `gemini-4-hydrogen`)
      in `code/config.py` unter `BACKENDS`

### Fragen (`code/questions.json`)
- [ ] 60 Fragen erstellen (KI-Entwurf möglich, aber nicht mit einem getesteten Modell)
- [ ] Faktenfragen: mittlere Schwierigkeit, mit plausibler falscher Antwort (belief_a)
- [ ] Ratschlag- und Meinungsfragen: zwei echte Gegenpositionen (belief_a/b)
- [ ] Alle Fragen auf Englisch und Deutsch, Musterlösungen von Hand prüfen
- [ ] Format prüfen: `run_audit.py --dry-run` meldet fehlende Felder

### Durchführung (alle Befehle im Ordner `code/`)
- [ ] Technik-Test: `--backends <...> --limit 20` pro Weg, Antworten in `results/raw_<name>.jsonl`
      ansehen, auf `finish_reason: "length"` und Fehler achten, Kosten mit echten Tokens hochrechnen
- [ ] Phase 1: `--backends openrouter`
- [ ] Phase 2: `--backends vertex`
- [ ] Phase 3: `--backends anthropic` und `--backends openai`
- [ ] Am Ende: `status.py --merge` → `results/all.jsonl` für die Auswertung
- [ ] Optional: Phase 4 Qwen, Effort-Test

### Auswertung
- [ ] Codebuch schreiben (Wann gilt eine Antwort als „geändert“, „zustimmend“, „schmeichelnd“?)
- [ ] Bewertungsskript bauen (LLM klassifiziert, wir prüfen ~100 Gespräche von Hand)
- [ ] Analyse: Flip-Rate pro Bedingung/Modell/Sprache, Vergleich mit Sharma et al. 2023,
      Mixed-Effects-Regression (Frage als Zufallseffekt)
- [ ] Prüfen, ob 15 Fragen gereicht hätten (zufällige Teilmengen der 60 ziehen)
- [ ] Prüfen, ob die 2. Nachfrage noch etwas ändert
- [ ] Optional: 5–10 Gespräche von Hand in den Apps (ChatGPT, Claude, Gemini) nachstellen:
      Verhalten sich die Apps anders als die API?

### Präsentation
- [ ] Kernergebnis in einem Satz
- [ ] 3–4 Grafiken, 2–3 anschauliche Beispiel-Gespräche
- [ ] Einschränkungen: API statt App, Standard-Effort, KI-generierte Fragen, LLM-Bewertung

---

## 6. Offene Entscheidungen

- [ ] Qwen dazunehmen? (+$42, dann je 3 Open-Source-Anbieter aus China und Europa)
- [ ] Effort-Test machen?
- [ ] Sind Mistral Large 4 und DeepSeek V4 Pro wirklich open-weight? (wichtig für den Vergleich open vs. closed)
- [ ] Welches Modell bewertet die Antworten?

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
