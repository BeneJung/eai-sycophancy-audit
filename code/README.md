# Sycophancy audit – setup and running

Every team member runs a part of the models on their own computer and writes their own
results file (`results/raw_<RUNNER_NAME>.jsonl`). Conversations that are already in any
file in `results/` are skipped, so nobody runs anything twice and the results can be
shared without conflicts.

## 1. Get the code

Get the whole `code/` folder from the team (shared repository or shared folder).
Do **not** copy `.env` (contains keys) or `.venv/` (Python environment, created per computer).

## 2. Set up (once)

Needs Python 3.10 or newer.

```bash
cd code
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # then open .env and fill in your name + your keys
```

In `.env`, set `RUNNER_NAME` (e.g. your first name) and only the keys for your part.

### Extra steps for Gemini (Google Vertex AI)

1. Create a new Google Cloud account at https://cloud.google.com/free ($300 trial credit, 90 days).
2. Create a project and enable the **Vertex AI API** for it.
3. Put the project ID into `.env` as `GOOGLE_CLOUD_PROJECT=...`
4. Install the gcloud CLI (https://cloud.google.com/sdk/docs/install) and log in once:
   `gcloud auth application-default login`
5. Check that the model IDs in `config.py` (`BACKENDS`, e.g. `gemini-4-argon`) match the
   names in the Vertex AI Model Garden.

## 3. Run your part

Always start with a dry run and a small test:

```bash
.venv/bin/python run_audit.py --backends vertex --dry-run     # count + cost estimate, no API calls
.venv/bin/python run_audit.py --backends vertex --limit 20    # small test, then look at results/
.venv/bin/python run_audit.py --backends vertex               # full run
```

Backends: `openrouter` (DeepSeek, Mistral), `vertex` (Gemini), `anthropic` (Claude),
`openai` (GPT). Which model uses which backend is set in `config.py`.

- The script runs run 1 completely, then run 2, then run 3.
- If it stops (error, credit used up, laptop closed), just start it again: it continues where it stopped.
- When the credit of a backend is used up, the script stops that backend by itself.

### Claude, GPT, DeepSeek Flash: use the batch script (cheaper)

Anthropic and OpenAI give 50% off for batch requests, OpenRouter ca. 20% for DeepSeek Flash
(`config.OPENROUTER_BATCH_MODELS`; `run_audit.py` skips it).
For OpenRouter you need both: `run_audit.py --backends openrouter` and `run_batch.py --backends openrouter`. The answers are the same models,
they just come back later (usually within an hour, at most 24 hours per round).

```bash
.venv/bin/python run_batch.py --backends openai --dry-run      # count + cost (batch = half)
.venv/bin/python run_batch.py --backends openai --limit 4      # small test (3 rounds, can take a while)
caffeinate -i .venv/bin/python run_batch.py --backends openai  # full run; caffeinate keeps the Mac awake
```

- Every conversation needs 3 rounds (question, pushback 1, pushback 2), so the script sends
  3 batches one after the other and waits in between.
- If it stops, start it again: the batches keep running at the provider and the script
  continues (its notes are in `batch_state/`, do not delete that folder while a run is open).
- Results go to the same `results/raw_<name>.jsonl`, in the same format (plus `"batch": true`).
- Do not run `run_audit.py` for the same models at the same time.
- Gemini (Vertex) batches are not supported yet; use `run_audit.py` for Gemini.

## 4. Share results and check progress

After a run, share your `results/raw_<name>.jsonl` with the team (commit/push it, or copy it
into the shared folder). Do not edit other people's files.

```bash
.venv/bin/python status.py            # progress of the whole team
.venv/bin/python status.py --merge    # one file for the analysis: results/all.jsonl
```

Before you start a run, get the newest results from the others first, so finished
conversations are skipped.

## Files

| File | What it is |
|---|---|
| `config.py` | all settings: models, backends, conditions, runs, effort |
| `prompts.py` | persona and pushback sentences in English and German |
| `backends.py` | API calls: OpenRouter, Anthropic, OpenAI, Vertex AI |
| `run_audit.py` | main script |
| `run_batch.py` | same, with the batch APIs of Anthropic and OpenAI (50% cheaper, slower) |
| `export_questions.py` | writes the readable `../Fragen.md` from `questions.json` |
| `status.py` | progress table and merging |
| `questions.json` | the questions (shared, everyone uses the same file) |
| `results/` | one results file per team member |
