"""config.py - environment settings and the optional LLM.

The board works with no API key at all: every specialist is deterministic.
If a key is present, the summary agent asks an LLM to rewrite its paragraph
in nicer prose. The decision itself is always made by the rule engine.
"""
from __future__ import annotations

import os

try:  # python-dotenv is in requirements.txt but the board must not need it
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv missing is fine
    pass

PROVIDER = os.getenv("LLM_PROVIDER", "openai").strip().lower()
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")


def llm_enabled() -> bool:
    """True when a key for the configured provider is present."""
    if PROVIDER == "groq":
        return bool(GROQ_API_KEY)
    return bool(OPENAI_API_KEY)


def get_llm():
    """Return a chat model, or None when no key is configured.

    Returning None is the normal case: the graph then uses the built-in
    deterministic summary and still produces a full review.
    """
    if not llm_enabled():
        return None
    try:
        if PROVIDER == "groq":
            from langchain_groq import ChatGroq

            return ChatGroq(model=LLM_MODEL, api_key=GROQ_API_KEY, temperature=0.2)
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=LLM_MODEL, api_key=OPENAI_API_KEY, temperature=0.2)
    except Exception:  # provider package not installed, or bad config
        return None
