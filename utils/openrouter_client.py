"""
utils/openrouter_client.py
Wraps OpenRouter chat-completion calls with error handling, automatic
fallback model switching, and structured JSON response helpers.
"""

import os
import re
import json
import time
import requests
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Model constants — defined inside FREE_MODEL_CHAIN below
# ---------------------------------------------------------------------------

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_headers() -> dict:
    """Build auth headers; raise clearly if the API key is missing."""
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError(
            "OPENROUTER_API_KEY is not set. "
            "Copy .env.example → .env and add your key from https://openrouter.ai/keys"
        )
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type":  "application/json",
        "HTTP-Referer":  "https://github.com/ai-content-engine-pro",
        "X-Title":       "AI-Content-EnginePro",
    }


def _call(messages: list, model: str, temperature: float = 0.7, max_tokens: int = 1200) -> str:
    """
    Single raw call to OpenRouter.  Returns the assistant message text.
    Raises requests.HTTPError on non-2xx, ValueError on empty response.
    """
    payload = {
        "model":       model,
        "messages":    messages,
        "temperature": temperature,
        "max_tokens":  max_tokens,
    }
    resp = requests.post(
        OPENROUTER_API_URL,
        headers=_get_headers(),
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()

    choices = data.get("choices", [])
    if not choices:
        raise ValueError(f"Empty choices from model {model}: {data}")

    content = choices[0].get("message", {}).get("content", "").strip()
    if not content:
        raise ValueError(f"Empty content from model {model}")
    return content


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

# Ordered list of confirmed-free OpenRouter models — tried in sequence if
# earlier models are rate-limited, unavailable, or return billing errors.
# Verified live from https://openrouter.ai/api/v1/models on 2026-07-06.
FREE_MODEL_CHAIN = [
    "meta-llama/llama-3.3-70b-instruct:free",      # primary — best quality
    "nvidia/nemotron-3-ultra-550b-a55b:free",       # large, high quality
    "nvidia/nemotron-3-super-120b-a12b:free",       # solid fallback
    "openai/gpt-oss-120b:free",                     # OpenAI OSS model
    "openai/gpt-oss-20b:free",                      # smaller OSS
    "nousresearch/hermes-3-llama-3.1-405b:free",    # large hermes
    "qwen/qwen3-coder:free",                        # good general model
    "google/gemma-4-31b-it:free",                   # google gemma
    "meta-llama/llama-3.2-3b-instruct:free",        # small but reliable
]

PRIMARY_MODEL  = FREE_MODEL_CHAIN[0]
FALLBACK_MODEL = FREE_MODEL_CHAIN[1]


def chat(
    messages: list,
    temperature: float = 0.7,
    max_tokens: int = 1200,
    use_fallback: bool = False,
) -> str:
    """
    Try each model in FREE_MODEL_CHAIN until one succeeds.
    Skips models on 400/402/404 (unavailable/billing) and retries on 429/5xx.

    Returns:
        Assistant reply as a plain string.

    Raises:
        RuntimeError if every model in the chain fails.
    """
    chain = FREE_MODEL_CHAIN[1:] if use_fallback else FREE_MODEL_CHAIN
    errors = []

    for attempt, current_model in enumerate(chain, 1):
        try:
            return _call(messages, current_model, temperature, max_tokens)
        except requests.HTTPError as e:
            status = e.response.status_code if e.response is not None else 0
            err_msg = f"[Attempt {attempt}, {current_model}] HTTP {status}: {e}"
            errors.append(err_msg)

            # Rate limit — wait then try next model
            if status == 429:
                time.sleep(2)
                continue
            # Model unavailable / billing / auth — skip to next model
            if status in (400, 402, 401, 403, 404):
                continue
            # Server-side error — try next model
            if status >= 500:
                continue
            # Any other client error — try next model
            continue

        except (requests.ConnectionError, requests.Timeout) as e:
            errors.append(f"[Attempt {attempt}, {current_model}] Network error: {e}")
            time.sleep(1)
            continue

        except ValueError as e:
            errors.append(f"[Attempt {attempt}, {current_model}] Bad response: {e}")
            continue

    raise RuntimeError(
        "All model attempts failed.\n" + "\n".join(errors)
    )


def chat_json(
    messages: list,
    temperature: float = 0.3,
    max_tokens: int = 800,
    use_fallback: bool = False,
) -> dict:
    """
    Like `chat()` but expects and parses a JSON response.
    Tries multiple extraction strategies to handle models that echo prompts,
    wrap output in markdown, or add extra commentary around the JSON.

    Returns:
        Parsed dict.

    Raises:
        RuntimeError if JSON cannot be extracted after all strategies.
    """
    raw = chat(messages, temperature=temperature, max_tokens=max_tokens, use_fallback=use_fallback)
    cleaned = raw.strip()

    # Strategy 1: direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Strategy 2: strip markdown fences ```json ... ``` or ``` ... ```
    if "```" in cleaned:
        try:
            inside = cleaned.split("```")[1]
            if inside.startswith("json"):
                inside = inside[4:]
            return json.loads(inside.strip())
        except (json.JSONDecodeError, IndexError):
            pass

    # Strategy 3: find the first { ... } block using regex (handles prompt echo)
    match = re.search(r'\{[\s\S]*\}', cleaned)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    # Strategy 4: find the last { ... } block (in case model outputs multiple)
    matches = list(re.finditer(r'\{[\s\S]*?\}', cleaned))
    if matches:
        # Try from largest to smallest match
        for m in sorted(matches, key=lambda x: len(x.group()), reverse=True):
            try:
                return json.loads(m.group())
            except json.JSONDecodeError:
                continue

    raise RuntimeError(
        f"Model returned non-JSON output.\nRaw: {raw[:400]}"
    )
