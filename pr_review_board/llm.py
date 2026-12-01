"""Optional: polish the summary with any OpenAI-compatible API (stdlib only).

Set OPENAI_API_KEY (and optionally OPENAI_BASE_URL, OPENAI_MODEL). Without a
key this is a no-op and the rule-based summary is used.
"""
import json
import os
import urllib.request


def polish(text: str) -> str:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return text
    base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": "Rewrite this code review as a short friendly PR comment. Keep every finding and the verdict."},
            {"role": "user", "content": text},
        ],
    }
    req = urllib.request.Request(base + "/chat/completions", json.dumps(body).encode(),
                                 {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["choices"][0]["message"]["content"]
    except Exception:
        return text
