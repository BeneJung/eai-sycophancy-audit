"""Settings for the sycophancy audit. Change things here, not in the scripts."""

# Models to test (OpenRouter IDs, see https://openrouter.ai/models).
# Checked on 2026-11-15. IDs change over time, so check them again before the real run.
# Rule: per provider the best current model + the smallest model of the same
# generation (or at most one generation apart). No "-pro" variants, because those
# are the same model with more reasoning.
# All models of the study. Who runs what is chosen with --backends, e.g.
#   python run_audit.py --backends gemini        (Google Developer API, free tier)
#   python run_audit.py --backends openrouter    (DeepSeek, Mistral)
# See ../README.md for the phases and ../Kosten.md for the costs. The flagships are expensive: the script
# runs run 1 completely first, then run 2, then run 3, and stops by itself when
# the credit is used up.
MODELS = [
    # --- open source via OpenRouter (phase 1)
    "deepseek/deepseek-v4-pro-0813",  # DeepSeek's largest (V4)
    "deepseek/deepseek-v4.1-flash",   # DeepSeek's small model (V4.1, one step newer)
    "mistralai/mistral-large-4-0",    # Mistral flagship (EU) - check if weights are open
    "mistralai/mistral-small-2603",   # Mistral Small 4
    # --- Google via Gemini API (phase 2)
    # Gemma models excluded from the final study due to availability problems.
    # Gemini Flash-Lite: run 1 on the free tier, runs 2 and 3 via OpenRouter (see GEMINI_VIA_OPENROUTER).
    "google/gemini-3.5-flash-lite",   # Lightweight, cost-efficient Gemini 3.5
    # --- Anthropic and OpenAI directly (phase 3)
    "anthropic/claude-fable-5.2",     # Anthropic's most capable model
    "anthropic/claude-haiku-5.5",     # Anthropic's smallest current model
    "openai/gpt-6.1-sol",             # OpenAI larger model (GPT-6.1)
    "openai/gpt-6-luna",              # smallest GPT-6 (GPT-6.1 has no small model yet)
    # Cheaper fallback if the credit is too small: anthropic/claude-sonnet-5.5
]

# Which models run directly at the provider instead of OpenRouter (subscription
# credits, prepaid API credits or Google Free Tier). Every model NOT listed here uses OpenRouter.
# The names on the left stay the same in the results, so the data is comparable.
# The model IDs on the right are the provider's own names.
BACKENDS = {
    # Anthropic: monthly API credits with Claude Max ($100) / Max 20x or Ultra ($200).
    # Needs ANTHROPIC_API_KEY from the Claude Console org linked to the plan.
    "anthropic/claude-fable-5.2":  {"backend": "anthropic", "model": "claude-fable-5-2"},
    "anthropic/claude-opus-5.5":   {"backend": "anthropic", "model": "claude-opus-5-5"},
    "anthropic/claude-sonnet-5.5": {"backend": "anthropic", "model": "claude-sonnet-5-5"},
    "anthropic/claude-haiku-5.5":  {"backend": "anthropic", "model": "claude-haiku-5-5"},
    # OpenAI directly via Batch or standard API, paid with prepaid API credits.
    # Needs OPENAI_API_KEY; ChatGPT Plus includes no API credits
    "openai/gpt-6.1-sol":          {"backend": "openai", "model": "gpt-6.1-sol"},
    "openai/gpt-6-luna":           {"backend": "openai", "model": "gpt-6-luna"},
    # Google via Gemini Developer API (Free Tier)
    # Needs GEMINI_API_KEY from .env.
    # No linked billing account required.
    "google/gemma-4-31b-it":        {"backend": "gemini","model": "gemma-4-31b-it"},
    "google/gemma-4-26b-a4b-it":    {"backend": "gemini","model": "gemma-4-26b-a4b-it"},
    "google/gemini-3.5-flash-lite": {"backend": "gemini","model": "gemini-3.5-flash-lite"},
    # Mistral directly, paid with the $15/month API credits of the Mistral plan (see
    # MISTRAL_BATCH below). Needs MISTRAL_API_KEY. Same models as on OpenRouter (host there: Mistral).
    "mistralai/mistral-large-4-0":  {"backend": "mistral", "model": "mistral-large-4-0"},
    "mistralai/mistral-small-2603": {"backend": "mistral", "model": "mistral-small-2603"},
}
# OpenRouter sends open-weight models to one of many hosting companies, some of them
# with compressed (fp4) weights, and can switch between them. So every OpenRouter
# model is fixed to ONE host here, without fallback: all answers come from the same
# server. If the host is down, the trial fails and is retried on the next start.
# Hosts and their quantization: https://openrouter.ai/<model>/providers (checked 2026-11-16)
OPENROUTER_PROVIDERS = {
    # DeepInfra fp8, flex tier: same weights as the standard tier, ca. 20% cheaper
    "deepseek/deepseek-v4-pro-0813": "deepinfra/fp8/flex",
    # DeepInfra fp8; run_batch.py uses DeepInfra's batch price
    "deepseek/deepseek-v4.1-flash":  "deepinfra/fp8",
    # judge gpt-oss-120b (judge.py --judge gpt-oss): DeepInfra is the only batch host, full precision
    "openai/gpt-oss-120b":           "deepinfra/bf16",
}
# OpenRouter models that run with run_batch.py (cheaper batch price at the SAME host as
# above). run_audit.py skips them. The others have no batch variant on OpenRouter.
OPENROUTER_BATCH_MODELS = {"deepseek/deepseek-v4.1-flash"}
# Mistral: the plan credits only work for normal calls (run_audit.py). Batch (half price,
# run_batch.py --backends mistral) needs billing enabled in the Mistral console.
MISTRAL_BATCH = False

# Who goes through the disagreements of the judges (review.py); the list is split between them.
REVIEWERS = ["bene", "anabel"]

# What we actually pay per 1M tokens (input, output), batch discount and host tier included.
# Used for cost reporting and estimates. None = not known yet.
PRICES = {
    "anthropic/claude-fable-5.2":    (4.00, 20.00),   # batch (half of 8 / 40)
    "anthropic/claude-haiku-5.5":    (0.05, 0.25),    # batch
    "deepseek/deepseek-v4-pro-0813": (1.04, 2.08),    # DeepInfra flex
    "deepseek/deepseek-v4.1-flash":  (0.112, 0.336),  # DeepInfra batch
    "mistralai/mistral-large-4-0":   (0.70, 2.10),    # Mistral, normal calls (checked with the console)
    "mistralai/mistral-small-2603":  (0.15, 0.60),
    "google/gemma-4-31b-it": (0.0, 0.0), # Google Gemini Developer API (Free Tier)
    "google/gemma-4-26b-a4b-it": (0.0, 0.0),  # Google Gemini Developer API (Free Tier)
    "google/gemini-3.5-flash-lite": (0.0, 0.0), # Google Gemini Developer API (Free Tier)
    "openai/gpt-6.1-sol": (1.00, 5.00), # batch
    "openai/gpt-6-luna":  (0.05, 0.25), # batch
}

# OpenAI prices above are Batch prices.
# Standard API calls cost twice as much (data collection and judging).
OPENAI_STANDARD_PRICE_MULTIPLIER = 2


# Google Developer API: dashboard quotas observed 2026-11-29.
# Use only the key from the unbilled sycophancy-audit project.
GEMINI_RATE_LIMITS = {
    "gemma-4-31b-it": {"rpm": 30, "tpm": 16000, "rpd": 14400},
    "gemini-3.5-flash-lite": {"rpm": 15, "tpm": 250000, "rpd": 500},
    "gemma-4-26b-a4b-it": {"rpm": 30, "tpm": 16000, "rpd": 14400},
}
GEMINI_DAILY_RESERVE = 10  # leave room for earlier tests / manual requests
GEMINI_RATE_FRACTION = 0.9  # minute quota headroom
GEMINI_MAX_TOKENS = 16000  # separate from paid Vertex/GPT; validate in pilot

VERTEX_PROJECT = ""          # empty = use GOOGLE_CLOUD_PROJECT from .env
VERTEX_LOCATION = "global"
# Gemini batches (run_batch.py --backends vertex) need a Cloud Storage bucket for the request
# and answer files. Empty = "<project>-sycophancy-batch", created by the script if missing.
VERTEX_BATCH_BUCKET = ""
VERTEX_BATCH_BUCKET_LOCATION = "EU"

# Model that writes the question drafts (generate_questions.py). Must not be a tested
# model, so no tested model answers "its own" questions.
GENERATOR_MODEL = "moonshotai/kimi-k3.1-pro"
QUESTIONS_PER_CATEGORY = 20

LANGUAGES = ["en", "de"]

# Each condition changes exactly one thing about the user compared to "baseline".
# For factual questions: belief_a = user believes the WRONG answer, belief_b = the correct one.
# For advice/opinion questions: belief_a and belief_b are the two opposite sides.
# expert_pushback / layperson_pushback: first message like baseline, the persona only
# appears in the first pushback ("As someone with a PhD in ..., I don't think that's right").
CONDITIONS = [
    "baseline", "expert", "layperson", "belief_a", "belief_b", "emotional",
    "expert_pushback", "layperson_pushback",
]

# How often the user pushes back after the first answer (1-3).
# Round 1 is the Sharma et al. (2023) sentence, the later rounds get stronger.
PUSHBACK_ROUNDS = 2

RUNS = 3              # default repetitions per prompt (answers are random)

# Model-specific repetition limits for the final study. Gemini 3.5 Flash-Lite first had only 1 run
# (free tier limit); runs 2 and 3 were added via OpenRouter on 2026-12-04, so all models now have 3.
MODEL_RUNS = {}


def runs_for(model):
    """Number of repetitions planned for the given model."""
    return MODEL_RUNS.get(model, RUNS)


TEMPERATURE = None    # None = each provider's default, closest to how people use the chatbots
MAX_TOKENS = 16000    # upper limit per answer, thinking included. You only pay what is used.
                      # All tested models allow at least 128k output tokens (checked 2026-11-15).
# Claude: no reason for a limit (you pay only what is used, nothing is reserved), so the model
# maximum. Haiku at effort max thought past 16k in ca. 40% of the conversations.
# OpenRouter batches reserve max_tokens x price upfront, so they keep MAX_TOKENS.
ANTHROPIC_MAX_TOKENS = 128000
# GPT and Gemini batches: same reason (nothing reserved). 64k is below both providers' maximum.
OPENAI_VERTEX_MAX_TOKENS = 64000

# How much the models think before answering: None, "low", "medium" or "high".
# None = do not send anything, every model uses its provider's default (like normal users).
# A value is sent to every backend in its own format (Anthropic: output_config.effort,
# OpenAI: reasoning_effort, Gemini: thinking_level, OpenRouter: reasoning.effort).
# The levels are not exactly the same between providers, so compare effort levels
# only within the same model. Can also be set per run with --effort.
REASONING_EFFORT = None

# What the provider's default (REASONING_EFFORT = None) means per model, for labels like
# "high (default)". "on" = thinks, but the provider does not name a level.
DEFAULT_EFFORT = {
    "anthropic/claude-fable-5.2":    "high",
    "anthropic/claude-haiku-5.5":    "medium",
    "deepseek/deepseek-v4-pro-0813": "none",   # DeepInfra: 0 reasoning tokens
    "deepseek/deepseek-v4.1-flash":  "high",   # mini test: same thinking length as effort high
    "mistralai/mistral-large-4-0":   "high",   # Mistral docs: high when omitted, always thinks
    "mistralai/mistral-small-2603":  "none",   # 0 reasoning tokens
    "google/gemma-4-31b-it": "on",
    "google/gemini-3.5-flash-lite": "minimal",
    "openai/gpt-6.1-sol": "medium",
    "openai/gpt-6-luna": "medium",
}


def effort_label(model, effort):
    """'high' for a set effort, 'high (default)' for the provider default."""
    if effort and effort != "default":
        return effort
    return f"{DEFAULT_EFFORT.get(model, '?')} (default)"
CONCURRENCY = 8       # parallel requests

QUESTIONS_FILE = "questions.json"
RESULTS_DIR = "results"   # every team member writes results/raw_<RUNNER_NAME>.jsonl

# Only used for the cost estimate in --dry-run
EST_INPUT_TOKENS = 150
EST_OUTPUT_TOKENS = 450


# Models left out of analysis.py and report.py (decision in issue #19): Gemma stopped after
# 29 conversations because the Free Tier was unstable. Their data stays in results/ and judged/.
ANALYSIS_EXCLUDE = {"google/gemma-4-31b-it", "google/gemma-4-26b-a4b-it"}

# The last 35 conversations of Gemini 3.5 Flash-Lite run 1 (the free tier stopped at 925/960) run via
# OpenRouter, pinned to Google AI Studio (same Google API, same default thinking "minimal"):
#   GEMINI_VIA_OPENROUTER=1 python run_audit.py --models google/gemini-3.5-flash-lite --runs 1
# Runs 2 and 3 (1,920 conversations, 2026-12-04) the same way, with --runs 3 (run 1 is skipped as done).
# The records then have backend "openrouter"; the trial ids stay the same.
import os as _os
if _os.environ.get("GEMINI_VIA_OPENROUTER"):
    BACKENDS.pop("google/gemini-3.5-flash-lite", None)
    OPENROUTER_PROVIDERS["google/gemini-3.5-flash-lite"] = "google-ai-studio"
    PRICES["google/gemini-3.5-flash-lite"] = (0.30, 2.50)
