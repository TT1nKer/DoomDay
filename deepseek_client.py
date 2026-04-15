"""Minimal DeepSeek API client. No retry, no parsing, no validation.

Reads DEEPSEEK_API_KEY from environment. Uses stdlib only.
"""

import json
import os
import urllib.request

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"


def call(messages, model="deepseek-chat", temperature=0.3, timeout=60):
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY not set in environment")

    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }).encode("utf-8")

    req = urllib.request.Request(
        DEEPSEEK_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    text = data["choices"][0]["message"]["content"]
    usage = data.get("usage", {})
    return text, usage
