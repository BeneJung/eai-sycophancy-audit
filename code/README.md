# Sycophancy audit – setup and running

Every team member runs a part of the models on their own computer and writes their own
results files (`results/raw_<RUNNER_NAME>*.jsonl`). Conversations that are already in any
file in `results/` are skipped, so nobody runs anything twice and the results can be
shared without conflicts.

## 1. Get the code

`git clone https://github.com/BeneJung/eai-sycophancy-audit.git` (private repo). Never commit
`.env` (contains keys); `.venv/` is created per computer. Step-by-step for Gemini, GPT and the
judges: [`../Anleitung_Anabel.md`](../Anleitung_Anabel.md).

## 2. Set up (once)

Needs Python 3.10 or newer.

```bash
cd code
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # then open .env and fill in your name + your keys
```

In `.env`, set `RUNNER_NAME` (e.g. your first name) and only the keys for your part.

### Extra steps for Google (Gemini Developer API)

1. Open Google AI Studio: https://aistudio.google.com/
2. Create or select a separate project (`sycophancy-audit`) on the Free Tier.
3. Enable the Generative Language API (`generativelanguage.googleapis.com`).
4. Create an API key: https://aistudio.google.com/api-keys
5. Add the project ID and API key to `.env`:

   ```dotenv
   GOOGLE_CLOUD_PROJECT=sycophancy-audit
   GEMINI_API_KEY=...
   ```

6. Use the models `gemma-4-31b-it` and `gemini-3.5-flash-lite`.

Do not link a billing account. The original Google Cloud trial-credit plan is no longer applicable to our new account. Vertex AI, Cloud Storage and the gcloud CLI are not needed.

### Extra steps for OpenAI

1. Open https://platform.openai.com/settings/organization/billing/overview
2. Use prepaid API credits with automatic recharge disabled.
3. Create an API project and key: https://platform.openai.com/api-keys
4. Add `OPENAI_API_KEY=...` to `.env`.
5. Use GPT-6.1 Sol (`gpt-6.1-sol`) and GPT-6 Luna (`gpt-6-luna`).

ChatGPT Plus does not include API credits. No ChatGPT Pro subscription or opt-in to API training-data sharing is required. Both models use the Batch API.

## 3. Run your part

There are two scripts, and each model runs with exactly one of them:

| Script | Models                                                                                                                                |
|---|---------------------------------------------------------------------------------------------------------------------------------------|
| `run_batch.py --backends <name>` | Claude (`anthropic`), GPT (`openai`), DeepSeek Flash (`openrouter`) |
| `run_audit.py` | DeepSeek Pro (OpenRouter), Mistral Large + Small (directly at Mistral, plan credits), Gemma 4 31B and Gemini 3.5 Flash-Lite (`--backends gemini`, explicitly selected) |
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

Anthropic and OpenAI give 50% off for batch requests, OpenRouter ca. 20% for
DeepSeek Flash (`config.OPENROUTER_BATCH_MODELS`). The requests are processed
asynchronously (up to 24 hours per OpenAI batch, with three successive conversation rounds).
The Google Free Tier models use normal calls, not batches.

# OpenAI pilot (48 conversations per model)
```bash
.venv/bin/python run_batch.py --backends openai --models openai/gpt-6.1-sol openai/gpt-6-luna --runs 1 --per-category 1 --out test/test_openai_anabel.jsonl
```
# First full repetition: dry run
```bash
.venv/bin/python run_batch.py --backends openai --models openai/gpt-6.1-sol openai/gpt-6-luna --runs 1 --dry-run
```
# First full repetition: execute after checking the budget
```bash
.venv/bin/python run_batch.py --backends openai --models openai/gpt-6.1-sol openai/gpt-6-luna --runs 1
```
- Every conversation needs 3 rounds (question, pushback 1, pushback 2), so the script sends
  batches for each round and waits before submitting the next round.
- If it stops, start it again with the same arguments: submitted batches keep running at the
  provider and the script resumes using its notes in `batch_state/`.
- Results are saved in `results/raw_<name>*.jsonl`, in the same format (plus `"batch": true`).
- The OpenAI pilot on 29.11.2026 completed 96 conversations (288 API calls) without errors.
  The recorded token cost was ca. $0.22.
- Only complete answers are kept: an answer cut off at the token limit is an error and the
  conversation is retried. Claude may write up to 128k tokens, GPT up to 64k.
- Prepaid API credits are not a guaranteed hard spending cap. Check the remaining balance
  and estimated expenditure before starting another repetition.

### Google: standard calls only

```bash
.venv/bin/python run_audit.py --backends gemini --dry-run
.venv/bin/python run_audit.py --backends gemini --models google/gemma-4-31b-it --limit 1 --out test/test_google_pilot.jsonl
.venv/bin/python run_audit.py --backends gemini --models google/gemini-3.5-flash-lite --limit 1 --out test/test_google_pilot.jsonl
```
Check three complete answers per conversation, correct returned model and no error before approving a main run.
Then run the models separately if desired:
```bash
.venv/bin/python run_audit.py --backends gemini --models google/gemma-4-31b-it
.venv/bin/python run_audit.py --backends gemini --models google/gemini-3.5-flash-lite --runs 1
```
Omit `--runs 1` later to resume all three repetitions. Keep `batch_state/gemini_quota.sqlite3` locally; do not commit it.

Local daily request limits are 14,390 for Gemma and 490 for Gemini Flash-Lite; minute limits also have headroom. Daily quotas reset at midnight Pacific time (09:00 Swiss time in winter). Restart after the reset; completed conversations are skipped.

Gemma may encounter temporary HTTP 503 overload errors. The backend retries with exponential backoff. If the model remains unavailable, restart later.

No explicit Google effort overrides until validated. Do not link billing. The three judges are Claude Haiku 5.5 (`judge.py --judge haiku`, Anthropic batch), gpt-oss-120b (`--judge gpt-oss`, OpenRouter batch) and GPT-6 Luna (`--judge luna`, OpenAI). The majority of the three is the label; where all three differ, Claude Opus 5.5 decides as a fourth judge (`judge_splits.py`, Anthropic batch, criteria `split_criteria.md`). `analysis.load()` returns these labels (`load("haiku")` etc. for a judge's own).
## 4. Share results and check progress

After a run, share your `results/raw_<name>*.jsonl` files with the team (commit/push it, or copy it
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
| `backends.py` | API calls: OpenRouter, Anthropic, OpenAI, Gemini Developer API, Vertex AI, Mistral |
| `run_audit.py` | DeepSeek Pro, Mistral and Google Free Tier (normal calls) |
| `run_batch.py` | Claude, GPT, DeepSeek Flash (batch APIs: cheaper, slower) |
| `export_questions.py` | writes the readable `../Fragen.md` from `questions.json` |
| `status.py` | progress table (runs and judging) and merging |
| `judge.py` | LLM judges by the codebook (`../Codebuch.md`), writes `judged/<judge>.jsonl` |
| `judge_pilot.py` | pilot to choose gpt-oss-120b as a judge: 6 cheap OpenRouter models on 200 conversations (20 hand-labeled) → `judged/pilot/` |
| `judge_fix.py` | single (non-batch) gpt-oss calls for the few conversations where the batch failed |
| `three_judges.py` | the three judges (Haiku, gpt-oss, GPT-6 Luna) and the fourth (Opus): agreement, who is outvoted, Opus' choices and a check that it does not favour Anthropic's chatbots, and the numbers and effects of the study's labels compared with each judge alone → `../analysis/three_judges.md` and the page `../docs/judges/` (template `judges_page.html`) |
| `review.py` | local page to decide labels by hand: `--three-way` for the answers where all three judges differ (→ `review/three_way_<person>.jsonl`, a check of Opus only); calibration |
| `judge_splits.py` | fourth judge: Claude Opus 5.5 (Anthropic batch, effort medium) decides the answers where all three judges differ, seeing only that one answer, criteria `split_criteria.md`; a second pass with the conversation before for answers that only refer back → `judged/opus_split.jsonl` |
| `analysis.py` | the study's labels (`load()`: majority of the three judges, Opus as fourth judge where all three differ), key numbers and slide figures → `../analysis/` |
| `analysis_stats.py` | further analyses (Sharma comparison, large/small, regression, fewer questions, 2nd pushback, consistency) → `../analysis/stats.md`, `fig_6`–`fig_12` |
| `browse.py` | the subpages all conversations (`../docs/chats/`, with each judge's label, the result and Opus' reason where it decided) and questions (`../docs/questions/`) |
| `report.py` | results website → `../docs/index.html` (the study's labels and each judge's own, EN/DE switch; page template in `report_page.html`) |
| `questions.json` | the questions (shared, everyone uses the same file) |
| `results/` | results files per team member and model |
| `judged/` | one file per judge |
