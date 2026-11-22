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
    if "mistral" in needed and not os.environ.get("MISTRAL_API_KEY"):
        missing.append("MISTRAL_API_KEY (https://console.mistral.ai/api-keys)")
    if "vertex" in needed and not (config.VERTEX_PROJECT or os.environ.get("GOOGLE_CLOUD_PROJECT")):
        missing.append("GOOGLE_CLOUD_PROJECT (your Google Cloud project ID; also run "
                       "'gcloud auth application-default login' once)")
    if missing:
        sys.exit("Missing settings in code/.env:\n  " + "\n  ".join(missing)
                 + "\nOr only run the backends you have keys for, e.g.: python run_audit.py --backends vertex")


EFFORT_LEVELS = ("none", "low", "medium", "high", "xhigh", "max")  # "none" = thinking off; not every model has every level


def chat(model: str, messages: list, effort=None) -> dict:
    """effort: None (provider default) or one of EFFORT_LEVELS."""
    if effort is not None and effort not in EFFORT_LEVELS:
        raise ValueError(f"effort must be None or one of {EFFORT_LEVELS}")
    backend, api_model = backend_of(model)
    if backend == "openrouter":
        return _openrouter(api_model, messages, effort)
    if backend == "mistral" and not config.MISTRAL_BATCH:
        return _mistral(api_model, messages, effort)
    # Claude, GPT and Gemini only run as batches (run_batch.py): half price, no risk of
    # starting the expensive normal calls by mistake.
    raise ValueError(f"{model} runs only with run_batch.py --backends {backend}")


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
    if effort == "none":
        body["reasoning"] = {"enabled": False}
    elif effort is not None:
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
    if finish == "length":  # cut off: never keep an incomplete answer, the conversation is retried
        raise APIError("answer cut off at max_tokens, raise MAX_TOKENS")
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
    params = {"model": model, "max_tokens": config.ANTHROPIC_MAX_TOKENS, "messages": msgs}
    if effort == "none":
        # thinking off, effort stays at the model default (Haiku 5.5 only; Fable rejects it)
        params["thinking"] = {"type": "disabled"}
    elif effort is not None:
        params["output_config"] = {"effort": effort}
    return params


def anthropic_result(r):
    """Turn an Anthropic Message into our answer dict. "native" is JSON-safe, so it can be saved."""
    text = "".join(b.text for b in r.content if b.type == "text")
    refused = r.stop_reason == "refusal"
    if r.stop_reason == "max_tokens":  # cut off: never keep an incomplete answer
        raise APIError("answer cut off at max_tokens")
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


# ---------- OpenAI (official SDK) ----------

def openai_params(model, messages, effort):
    """Request body for chat.completions, used for normal calls and for batches."""
    msgs = [{"role": m["role"], "content": m["content"]} for m in messages]
    params = {"model": model, "messages": msgs, "max_completion_tokens": config.OPENAI_VERTEX_MAX_TOKENS}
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
    if choice.finish_reason == "length":  # only complete answers count; the conversation is retried
        raise APIError("answer cut off at max_completion_tokens")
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


# ---------- Mistral (normal calls or batch, see config.MISTRAL_BATCH) ----------

def mistral_params(model, messages, effort):
    """Chat completion body for Mistral's batch API."""
    if effort is not None:
        raise ValueError("no effort setting for Mistral in this study")
    body = {"model": model, "max_tokens": config.MAX_TOKENS,
            "messages": [{"role": m["role"], "content": m["content"]} for m in messages]}
    if config.TEMPERATURE is not None:
        body["temperature"] = config.TEMPERATURE
    return body


def mistral_result(data):
    """Turn a Mistral chat completion (dict) into our answer dict. Reasoning models can return
    the content as a list of chunks (thinking + text); only the text chunks are the answer."""
    msg = (data.get("choices") or [{}])[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        msg["content"] = "".join(c.get("text", "") for c in content if c.get("type") == "text")
    r = openrouter_result(data, provider="mistral")
    if r is None:
        raise APIError("empty answer")
    return r


def _mistral(model, messages, effort, max_retries=6, timeout=180):
    body = mistral_params(model, messages, effort)
    headers = {"Authorization": f"Bearer {os.environ['MISTRAL_API_KEY']}"}
    last_err = None
    for attempt in range(max_retries):
        try:
            r = requests.post("https://api.mistral.ai/v1/chat/completions", headers=headers, json=body,
                              timeout=timeout)
        except requests.RequestException as e:
            last_err = f"network error: {e}"
        else:
            if r.status_code == 200:
                try:
                    return mistral_result(r.json())
                except APIError as e:
                    if "max_tokens" in str(e):
                        raise
                    last_err = str(e)
            elif r.status_code == 402 or (r.status_code in (401, 403, 429) and
                                          any(w in r.text.lower() for w in ("credit", "billing", "quota"))):
                raise QuotaError(f"Mistral credit used up: {r.text[:200]}")
            elif r.status_code in (408, 429) or r.status_code >= 500:
                last_err = f"http {r.status_code}: {r.text[:200]}"
            else:
                raise APIError(f"http {r.status_code}: {r.text[:500]}")
        _sleep(attempt)
    raise APIError(f"gave up after {max_retries} tries: {last_err}")


# ---------- Google Vertex AI (official google-genai SDK) ----------

_GEMINI_REFUSALS = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"}


def vertex_params(messages, effort):
    """Request body in the REST format (camelCase), used for batches (run_batch.py)."""
    contents = []
    for m in messages:
        native = m.get("native")
        if native is not None:  # keeps Gemini's thought signatures
            contents.append(native if isinstance(native, dict)
                            else native.model_dump(mode="json", by_alias=True, exclude_none=True))
        else:
            contents.append({"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]})
    gen = {"maxOutputTokens": config.OPENAI_VERTEX_MAX_TOKENS}
    if config.TEMPERATURE is not None:
        gen["temperature"] = config.TEMPERATURE
    if effort is not None:
        gen["thinkingConfig"] = {"thinkingLevel": effort.upper()}
    return {"contents": contents, "generationConfig": gen}


def vertex_result(r, json_native=False):
    """Turn a GenerateContentResponse into our answer dict.
    json_native=True: "native" as a JSON dict (batches keep it in a JSON file)."""
    um = r.usage_metadata
    usage = _usage(
        um.prompt_token_count if um else None,
        ((um.candidates_token_count or 0) + (um.thoughts_token_count or 0)) if um else None,
        um.model_dump(mode="json", exclude_none=True) if um else {},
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
    if finish == "MAX_TOKENS":  # only complete answers count; the conversation is retried
        raise APIError("answer cut off at maxOutputTokens")
    if not text.strip() and not refused:
        raise APIError(f"empty answer (finish_reason={finish})")
    native = cand.content
    if json_native and native is not None:
        native = native.model_dump(mode="json", by_alias=True, exclude_none=True)
    return {
        "content": text,
        "finish_reason": finish,
        "refused": refused,
        "usage": usage,
        "provider": "vertex",
        "model_returned": r.model_version,
        "native": native,
    }


def vertex_client():
    from google import genai
    return _client("vertex", lambda: genai.Client(
        vertexai=True,
        project=config.VERTEX_PROJECT or os.environ["GOOGLE_CLOUD_PROJECT"],
        location=config.VERTEX_LOCATION,
    ))
