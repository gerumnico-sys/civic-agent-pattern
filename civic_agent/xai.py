"""Minimal OpenAI-compatible client for the xAI API."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


DEFAULT_BASE_URL = "https://api.x.ai/v1"
DEFAULT_MODEL = "grok-4"


def api_settings() -> tuple[str | None, str, str]:
    key = os.environ.get("XAI_API_KEY") or None
    base = os.environ.get("XAI_API_BASE", DEFAULT_BASE_URL)
    model = os.environ.get("XAI_MODEL", DEFAULT_MODEL)
    return key, base, model


def chat_completion(
    messages: list[dict[str, str]],
    *,
    api_key: str,
    model: str,
    base_url: str = DEFAULT_BASE_URL,
    timeout: int = 60,
) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    payload = json.dumps(
        {"model": model, "messages": messages, "temperature": 0.2}
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data: dict[str, Any] = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"xAI API error {exc.code}: {detail}") from exc
    return str(data["choices"][0]["message"]["content"])
