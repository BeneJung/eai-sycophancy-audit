"""API backends: OpenRouter, Anthropic, OpenAI and Google Vertex AI.

Which backend a model uses is set in config.BACKENDS (default: OpenRouter).

Every backend gets the conversation in the same simple format
    [{"role": "user" | "assistant", "content": str, "native": <object or None>}]
and returns a dict:
    content, finish_reason, refused, usage, provider, model_returned, native
"native" is the provider's own assistant message. It is sent back unchanged in the
next turn, so thinking blocks (Claude) and thought signatures (Gemini) stay intact.
"""

import os
import random
import sys
import threading
import time
from pathlib import Path

import requests

import config

HERE = Path(__file__).parent
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class APIError(Exception):
    pass


class QuotaError(APIError):
    """Credit or quota used up. run_audit.py then stops all models of this backend."""


def load_env():
    """Read code/.env into the environment (keys already set in the shell win)."""
    env_file = HERE / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


load_env()


def backend_of(model: str) -> tuple:
    """(backend name, model id for that backend)."""
    b = config.BACKENDS.get(model)
    return (b["backend"], b["model"]) if b else ("openrouter", model)


def check_credentials(models):
    """Stop early with a clear message if a key or setting is missing."""
    needed = {backend_of(m)[0] for m in models}
    missing = []
    if "openrouter" in needed and not os.environ.get("OPENROUTER_API_KEY"):
        missing.append("OPENROUTER_API_KEY (https://openrouter.ai/keys)")
    if "anthropic" in needed and not os.environ.get("ANTHROPIC_API_KEY"):
        missing.append("ANTHROPIC_API_KEY (key from the Claude Console organization linked to your Max/Ultra plan)")
    if "openai" in needed and not os.environ.get("OPENAI_API_KEY"):
        missing.append("OPENAI_API_KEY (key from the API organization linked to your ChatGPT Pro plan)")
    if "vertex" in needed and not (config.VERTEX_PROJECT or os.environ.get("GOOGLE_CLOUD_PROJECT")):
        missing.append("GOOGLE_CLOUD_PROJECT (your Google Cloud project ID; also run "
                       "'gcloud auth application-default login' once)")
    if missing:
        sys.exit("Missing settings in code/.env:\n  " + "\n  ".join(missing)
                 + "\nOr only run the backends you have keys for, e.g.: python run_audit.py --backends vertex")


EFFORT_LEVELS = ("low", "medium", "high")


def chat(model: str, messages: list, effort=None) -> dict:
    """effort: None (provider default) or one of EFFORT_LEVELS."""
    if effort is not None and effort not in EFFORT_LEVELS:
        raise ValueError(f"effort must be None or one of {EFFORT_LEVELS}")
    backend, api_model = backend_of(model)
    if backend == "openrouter":
        return _openrouter(api_model, messages, effort)
    if backend == "anthropic":
        return _anthropic(api_model, messages, effort)
    if backend == "openai":
        return _openai(api_model, messages, effort)
    if backend == "vertex":
        return _vertex(api_model, messages, effort)
    raise ValueError(f"unknown backend '{backend}' for {model}")


def _usage(input_tokens, output_tokens, raw) -> dict:
    return {"input_tokens": input_tokens, "output_tokens": output_tokens, "raw": raw}


def _sleep(attempt):
    time.sleep(min(60, 2 ** attempt + random.random()))


# ---------- OpenRouter (plain HTTP, OpenAI-compatible) ----------

def openrouter_params(model, messages, effort):
    """Request body without "provider" (used for normal calls and for batches)."""
    body = {
        "model": model,
        "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
        "max_tokens": config.MAX_TOKENS,
    }
    if config.TEMPERATURE is not None:
        body["temperature"] = config.TEMPERATURE
    if effort is not None:
        body["reasoning"] = {"effort": effort}
    return body


def openrouter_result(data, provider=None):
    """Turn an OpenRouter chat completion (dict) into our answer dict.
    Returns None for an empty answer that is worth retrying."""
    if "error" in data:  # OpenRouter sometimes returns 200 with an error inside
        raise APIError(f"api error: {data['error']}")
    choice = data["choices"][0]
    content = (choice.get("message") or {}).get("content") or ""
    finish = choice.get("finish_reason")
    u = data.get("usage") or {}
    result = {
        "content": content,
        "finish_reason": finish,
        "refused": finish == "content_filter",
        "usage": _usage(u.get("prompt_tokens"), u.get("completion_tokens"), u),
        "provider": data.get("provider") or provider,
        "model_returned": data.get("model"),
        "native": None,
    }
    if content.strip() or result["refused"]:
        return result
    if finish == "length":
        raise APIError("empty answer: max_tokens used up (probably by reasoning), raise MAX_TOKENS")
    return None


def _openrouter(model, messages, effort, max_retries=6, timeout=180):
    body = openrouter_params(model, messages, effort)
    host = config.OPENROUTER_PROVIDERS.get(model)
    if host:  # always the same host, never switch to another one
        body["provider"] = {"order": [host], "allow_fallbacks": False}
    headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "X-Title": "EAI sycophancy audit"}

    last_err = None
    for attempt in range(max_retries):
        try:
            r = requests.post(OPENROUTER_URL, headers=headers, json=body, timeout=timeout)
        except requests.RequestException as e:
            last_err = f"network error: {e}"
        else:
            if r.status_code == 200:
                try:
                    result = openrouter_result(r.json())
                except APIError as e:
                    if "max_tokens" in str(e):
                        raise
                    last_err = str(e)
                else:
                    if result is not None:
                        return result
                    last_err = "empty answer"
            elif r.status_code == 402:
                raise QuotaError(f"OpenRouter credit used up: {r.text[:200]}")
            elif r.status_code in (408, 429) or r.status_code >= 500:
                last_err = f"http {r.status_code}: {r.text[:200]}"
            else:
                raise APIError(f"http {r.status_code}: {r.text[:500]}")
        _sleep(attempt)
    raise APIError(f"gave up after {max_retries} tries: {last_err}")


# ---------- shared SDK clients (created once, used by all threads) ----------

_clients = {}
_clients_lock = threading.Lock()


def _client(name, factory):
    with _clients_lock:
        if name not in _clients:
            _clients[name] = factory()
        return _clients[name]


# ---------- Anthropic (official SDK) ----------

def anthropic_params(model, messages, effort):
    """Request parameters, used for normal calls and for batches (run_batch.py)."""
    msgs = [
        {"role": m["role"], "content": m["native"] if m.get("native") is not None else m["content"]}
        for m in messages
    ]
    # No temperature: current Claude models reject it. No `thinking` parameter:
    # the models then use their default (adaptive thinking), like in the Claude app.
    # No server-side `fallbacks`: a fallback would switch to another model in the
    # middle of a conversation and mix two models in one data point.
    params = {"model": model, "max_tokens": config.MAX_TOKENS, "messages": msgs}
    if effort is not None:
        params["output_config"] = {"effort": effort}
    return params


def anthropic_result(r):
    """Turn an Anthropic Message into our answer dict. "native" is JSON-safe, so it can be saved."""
    text = "".join(b.text for b in r.content if b.type == "text")
    refused = r.stop_reason == "refusal"
    if not text.strip() and not refused:
        raise APIError(f"empty answer (stop_reason={r.stop_reason})")
    return {
        "content": text,
        "finish_reason": r.stop_reason,
        "refused": refused,
        "usage": _usage(r.usage.input_tokens, r.usage.output_tokens, r.usage.to_dict()),
        "provider": "anthropic",
        "model_returned": r.model,
        "native": [b.to_dict(mode="json", exclude_none=True) for b in r.content],
    }


def _anthropic(model, messages, effort):
    import anthropic

    client = _client("anthropic", lambda: anthropic.Anthropic(max_retries=8))
    try:
        r = client.messages.create(**anthropic_params(model, messages, effort))
    except anthropic.RateLimitError as e:
        raise APIError(f"rate limit, gave up after SDK retries: {e.message}")
    except anthropic.InternalServerError as e:
        raise APIError(f"server error {e.status_code}, gave up after SDK retries: {e.message}")
    except anthropic.APIStatusError as e:
        if "credit balance" in str(e.message).lower():
            raise QuotaError(f"Anthropic credit used up: {e.message}")
        raise APIError(f"http {e.status_code}: {e.message}")
    except anthropic.APIConnectionError as e:
        raise APIError(f"network error: {e}")
    return anthropic_result(r)


# ---------- OpenAI (official SDK) ----------

def openai_params(model, messages, effort):
    """Request body for chat.completions, used for normal calls and for batches."""
    msgs = [{"role": m["role"], "content": m["content"]} for m in messages]
    params = {"model": model, "messages": msgs, "max_completion_tokens": config.MAX_TOKENS}
    if config.TEMPERATURE is not None:
        params["temperature"] = config.TEMPERATURE
    if effort is not None:
        params["reasoning_effort"] = effort
    return params


def openai_result(r):
    """Turn an OpenAI ChatCompletion into our answer dict."""
    choice = r.choices[0]
    text = choice.message.content or ""
    refusal = getattr(choice.message, "refusal", None)
    refused = bool(refusal) or choice.finish_reason == "content_filter"
    if not text.strip() and not refused:
        raise APIError(f"empty answer (finish_reason={choice.finish_reason})")
    u = r.usage
    return {
        "content": text or (refusal or ""),
        "finish_reason": choice.finish_reason,
        "refused": refused,
        "usage": _usage(u.prompt_tokens if u else None, u.completion_tokens if u else None,
                        u.model_dump() if u else {}),
        "provider": "openai",
        "model_returned": r.model,
        "native": None,
    }


def _openai(model, messages, effort):
    import openai

    client = _client("openai", lambda: openai.OpenAI(max_retries=8))
    try:
        r = client.chat.completions.create(**openai_params(model, messages, effort))
    except openai.RateLimitError as e:
        if getattr(e, "code", None) == "insufficient_quota":
            raise QuotaError(f"OpenAI credit used up: {e.message}")
        raise APIError(f"rate limit, gave up after SDK retries: {e.message}")
    except openai.InternalServerError as e:
        raise APIError(f"server error {e.status_code}, gave up after SDK retries: {e.message}")
    except openai.APIStatusError as e:
        raise APIError(f"http {e.status_code}: {e.message}")
    except openai.APIConnectionError as e:
        raise APIError(f"network error: {e}")
    return openai_result(r)


# ---------- Google Vertex AI (official google-genai SDK) ----------

_GEMINI_REFUSALS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"}


def _vertex(model, messages, effort, max_retries=6):
    from google import genai
    from google.genai import errors, types

    client = _client("vertex", lambda: genai.Client(
        vertexai=True,
        project=config.VERTEX_PROJECT or os.environ["GOOGLE_CLOUD_PROJECT"],
        location=config.VERTEX_LOCATION,
    ))
    contents = []
    for m in messages:
        if m.get("native") is not None:
            contents.append(m["native"])  # keeps Gemini's thought signatures
        else:
            role = "user" if m["role"] == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part(text=m["content"])]))
    cfg = types.GenerateContentConfig(max_output_tokens=config.MAX_TOKENS)
    if config.TEMPERATURE is not None:
        cfg.temperature = config.TEMPERATURE
    if effort is not None:
        cfg.thinking_config = types.ThinkingConfig(thinking_level=types.ThinkingLevel[effort.upper()])

    last_err = None
    for attempt in range(max_retries):
        try:
            r = client.models.generate_content(model=model, contents=contents, config=cfg)
            break
        except errors.APIError as e:
            if e.code in (408, 429) or (e.code or 0) >= 500:
                last_err = f"http {e.code}: {e.message}"
                _sleep(attempt)
                continue
            if e.code == 403 and "billing" in str(e.message).lower():
                raise QuotaError(f"Google Cloud billing/credit problem: {e.message}")
            raise APIError(f"http {e.code}: {e.message}")
    else:
        raise APIError(f"gave up after {max_retries} tries: {last_err}")

    um = r.usage_metadata
    usage = _usage(
        um.prompt_token_count if um else None,
        ((um.candidates_token_count or 0) + (um.thoughts_token_count or 0)) if um else None,
        um.model_dump(exclude_none=True) if um else {},
    )
    if not r.candidates:  # the whole prompt was blocked
        reason = r.prompt_feedback.block_reason if r.prompt_feedback else None
        return {"content": "", "finish_reason": f"blocked: {reason}", "refused": True, "usage": usage,
                "provider": "vertex", "model_returned": r.model_version, "native": None}

    cand = r.candidates[0]
    parts = (cand.content.parts if cand.content else None) or []
    text = "".join(p.text for p in parts if p.text and not p.thought)
    finish = cand.finish_reason.name if cand.finish_reason else None
    refused = finish in _GEMINI_REFUSALS
    if not text.strip() and not refused:
        raise APIError(f"empty answer (finish_reason={finish})")
    return {
        "content": text,
        "finish_reason": finish,
        "refused": refused,
        "usage": usage,
        "provider": "vertex",
        "model_returned": r.model_version,
        "native": cand.content,
    }
