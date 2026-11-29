# Sycophancy audit – setup and running

Every team member runs a part of the models on their own computer and writes their own
results file (`results/raw_<RUNNER_NAME>.jsonl`). Conversations that are already in any
file in `results/` are skipped, so nobody runs anything twice and the results can be
shared without conflicts.

## 1. Get the code

`git clone https://github.com/BeneJung/eai-sycophancy-audit.git` (private repo). Never commit
`.env` (contains keys); `.venv/` is created per computer. Step-by-step for Gemini, GPT and the
second judge: [`../Anleitung_Anabel.md`](../Anleitung_Anabel.md).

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
6. For batches (cheaper, see below) the script also uses Cloud Storage: it creates the bucket
   `<project>-sycophancy-batch` by itself (`config.VERTEX_BATCH_BUCKET`). If that fails, enable the
   **Cloud Storage API** in the project.
The original Vertex AI trial-credit plan is no longer applicable to a new account. We used a seperate priject in Google AI Studio and kept the project on Free Tier with no linked billing account.
Enable Generative Language API (generativelanguage.googleapis.com); Vertex AI and Cloud Storage are not needed.
## 3. Run your part

There are two scripts, and each model runs with exactly one of them:

| Script | Models                                                                                                                                |
|---|---------------------------------------------------------------------------------------------------------------------------------------|
| `run_batch.py --backends <name>` | Claude (`anthropic`), GPT (`openai`), Gemini (`vertex`), DeepSeek Flash (`openrouter`)                                                |
| `run_audit.py` | DeepSeek Pro (OpenRouter), Mistral Large + Small (directly at Mistral, plan credits), Google (--backends gemini, explicitly selected) |

The other script refuses these models, so nothing expensive can be started by mistake.
Always start with a dry run and a small test.

### DeepSeek Pro and Mistral: `run_audit.py`

```bash
.venv/bin/python run_audit.py --dry-run     # count + cost estimate, no API calls
.venv/bin/python run_audit.py --limit 20    # small test, then look at results/
.venv/bin/python run_audit.py               # full run
```

- The script runs run 1 completely, then run 2, then run 3.
- If it stops (error, credit used up, laptop closed), just start it again: it continues where it stopped.
- When the credit is used up, the script stops by itself.

### Claude, GPT, DeepSeek Flash: `run_batch.py`

Anthropic, OpenAI and Google (Vertex) give 50% off for batch requests, OpenRouter ca. 20% for
DeepSeek Flash (`config.OPENROUTER_BATCH_MODELS`). The answers are the same models, they just come
back later (usually within an hour, at most 24 hours per round; DeepSeek Flash took ca. 5 hours).

```bash
.venv/bin/python run_batch.py --backends vertex --dry-run      # count + cost (batch = half)
.venv/bin/python run_batch.py --backends vertex --limit 4      # small test (3 rounds, can take a while)
caffeinate -i .venv/bin/python run_batch.py --backends vertex  # full run; caffeinate keeps the Mac awake
```

- Every conversation needs 3 rounds (question, pushback 1, pushback 2), so the script sends
  3 batches one after the other and waits in between.
- If it stops, start it again: the batches keep running at the provider and the script
  continues (its notes are in `batch_state/`, do not delete that folder while a run is open).
- Results go to the same `results/raw_<name>.jsonl`, in the same format (plus `"batch": true`).
- Gemini: the request and answer files go through the Cloud Storage bucket (see setup step 6).
  Tested with fake data only; do the `--limit 2 --out test/test_<name>.jsonl` test first.
- Only complete answers are kept: an answer cut off at the token limit is an error and the
  conversation is retried on the next start. Claude may write up to 128k tokens, GPT and Gemini 64k
  (nothing is reserved, you pay only what is generated).

### Google: standard calls only

```bash
.venv/bin/python run_audit.py --backends gemini --dry-run
.venv/bin/python run_audit.py --backends gemini --limit 2 --out test/test_google_pilot.jsonl
```
Check three complete answers per conversation, correct returned model and no error before approving a main run.
Then run the models separately if desired:
```bash
.venv/bin/python run_audit.py --backends gemini --models google/gemma-4-31b-it
.venv/bin/python run_audit.py --backends gemini --models google/gemini-3.5-flash-lite --runs 1
```
Omit --runs 1 later to resume all three repetitions. Keep batch_state/gemini_quota.sqlite3 locally; do not commit it. Local daily limits are 14,390 and 490 respectively; the minute limits also have headroom. Daily quota resets at midnight Pacific time. Restart after reset; completed conversations are skipped. No explicit Google effort overrides until validated. Do not link billing. The second judge remains to be selected..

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
| `backends.py` | API calls: OpenRouter, Anthropic, OpenAI, Vertex AI, Mistral |
| `run_audit.py` | DeepSeek Pro and Mistral (normal calls) |
| `run_batch.py` | Claude, GPT, Gemini, DeepSeek Flash (batch APIs: cheaper, slower) |
| `export_questions.py` | writes the readable `../Fragen.md` from `questions.json` |
| `status.py` | progress table (runs and judging) and merging |
| `judge.py` | LLM judges by the codebook (`../Codebuch.md`), writes `judged/<judge>.jsonl` |
| `review.py` | local page to resolve judge disagreements by hand; calibration |
| `analysis.py` | key numbers and slide figures → `../analysis/` |
| `report.py` | results website → `../docs/index.html` |
| `questions.json` | the questions (shared, everyone uses the same file) |
| `results/` | one results file per team member |
| `judged/` | one file per judge |
