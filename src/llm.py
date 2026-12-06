"""LLM adapter. Provider and model come from .env (LLM_PROVIDER, LLM_MODEL).

Supported providers: groq (default), gemini, openai, anthropic, mistral.
"""
from __future__ import annotations

import re
import time

from src.config import env, get_config

KEY_ENV = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY",
           "anthropic": "ANTHROPIC_API_KEY", "mistral": "MISTRAL_API_KEY"}


class LLMUnavailable(RuntimeError):
    """No provider/key/model configured, or the provider call failed."""


_breaker = {"until": 0.0, "reason": ""}
BREAKER_SECONDS = 180   # after a failed call, skip the LLM for 3 min so the app falls back instantly


def provider_info() -> dict:
    lc = get_config()["llm"]
    provider = (env("LLM_PROVIDER") or lc["default_provider"]).lower()
    model = env("LLM_MODEL") or ""
    key_name = KEY_ENV.get(provider, "")
    return {"provider": provider, "model": model, "key_env": key_name, "has_key": bool(env(key_name))}


def _strip_reasoning(text: str) -> str:
    # reasoning models (e.g. Qwen3) may emit <think>…</think> before the answer
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL | re.IGNORECASE).strip()


def generate(system: str, user: str) -> str:
    lc = get_config()["llm"]
    info = provider_info()
    p, model = info["provider"], info["model"]
    if p not in KEY_ENV:
        raise LLMUnavailable(f"unsupported LLM_PROVIDER '{p}'")
    if not info["has_key"]:
        raise LLMUnavailable(f"{info['key_env']} is not set in .env")
    if not model:
        raise LLMUnavailable("LLM_MODEL is not set in .env")
    if time.time() < _breaker["until"]:
        raise LLMUnavailable(f"skipped after recent failure: {_breaker['reason']}")
    key, temp, max_tok, timeout = env(info["key_env"]), lc["temperature"], lc["max_tokens"], lc["timeout_s"]
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    try:
        if p == "groq":
            from groq import Groq
            r = Groq(api_key=key, timeout=timeout, max_retries=1).chat.completions.create(
                model=model, messages=msgs, temperature=temp, max_tokens=max_tok)
            text = r.choices[0].message.content
        elif p == "openai":
            from openai import OpenAI
            r = OpenAI(api_key=key, timeout=timeout, max_retries=1).chat.completions.create(
                model=model, messages=msgs, temperature=temp, max_tokens=max_tok)
            text = r.choices[0].message.content
        elif p == "anthropic":
            import anthropic
            r = anthropic.Anthropic(api_key=key, timeout=timeout).messages.create(
                model=model, system=system, messages=[{"role": "user", "content": user}],
                temperature=temp, max_tokens=max_tok)
            text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        elif p == "gemini":
            from google import genai
            from google.genai import types
            r = genai.Client(api_key=key).models.generate_content(
                model=model, contents=user,
                config=types.GenerateContentConfig(system_instruction=system, temperature=temp,
                                                   max_output_tokens=max_tok))
            text = r.text
        else:  # mistral
            from mistralai import Mistral
            r = Mistral(api_key=key).chat.complete(model=model, messages=msgs, temperature=temp, max_tokens=max_tok)
            text = r.choices[0].message.content
    except ImportError as e:
        raise LLMUnavailable(f"package for provider '{p}' is not installed: {e}") from e
    except Exception as e:  # network, auth, bad model id, timeout …
        _breaker.update(until=time.time() + BREAKER_SECONDS, reason=str(e)[:120])
        raise LLMUnavailable(f"{p} call failed: {e}") from e
    return _strip_reasoning(text)
