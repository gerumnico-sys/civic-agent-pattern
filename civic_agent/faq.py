"""Isolated community FAQ bot: public knowledge only, group chats only."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import yaml

from civic_agent.xai import api_settings, chat_completion

DEFAULT_PROMPT_PATH = Path("prompts/faq_system.md")


class RateLimiter:
    """Allow at most ``max_calls`` events per key inside a sliding window."""

    def __init__(self, max_calls: int, window_seconds: float) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        current = time.time() if now is None else now
        bucket = self._hits[key]
        cutoff = current - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_calls:
            return False
        bucket.append(current)
        return True


def load_faq(path: str | Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "entries" not in data:
        raise ValueError("FAQ file must be a mapping with an 'entries' list")
    return data


def load_system_prompt(path: str | Path = DEFAULT_PROMPT_PATH) -> str:
    return Path(path).read_text(encoding="utf-8")


def faq_as_text(faq: dict[str, Any]) -> str:
    blocks: list[str] = []
    for entry in faq.get("entries") or []:
        entry_id = entry.get("id", "entry")
        for lang, payload in entry.items():
            if lang == "id" or not isinstance(payload, dict):
                continue
            question = payload.get("q", "")
            answer = payload.get("a", "")
            blocks.append(f"[{entry_id}/{lang}]\nQ: {question}\nA: {answer}")
    return "\n\n".join(blocks)


def detect_language(text: str, supported: list[str], default: str) -> str:
    lowered = f" {text.lower()} "
    spanish_hints = (" el ", " la ", " de ", " que ", " cómo ", " qué ", " plazo ")
    english_hints = (" the ", " what ", " how ", " when ", " deadline ")
    es_score = sum(hint in lowered for hint in spanish_hints)
    en_score = sum(hint in lowered for hint in english_hints)
    if "es" in supported and es_score > en_score:
        return "es"
    if "en" in supported and en_score > 0:
        return "en"
    return default if default in supported else (supported[0] if supported else "en")


def fallback_answer(question: str, faq: dict[str, Any], language: str) -> str:
    tokens = {token for token in question.lower().split() if len(token) > 3}
    best_score = 0
    best_answer = ""
    for entry in faq.get("entries") or []:
        payload = entry.get(language) or entry.get(faq.get("default_language", "en"))
        if not isinstance(payload, dict):
            continue
        blob = f"{payload.get('q', '')} {payload.get('a', '')}".lower()
        score = sum(token in blob for token in tokens)
        if score > best_score:
            best_score = score
            best_answer = str(payload.get("a", ""))
    if best_answer:
        return (
            best_answer
            + "\n\n(Local FAQ fallback: no XAI_API_KEY is set. "
            "This is not legal advice. Check the official notice.)"
        )
    return (
        "I can only answer from the public FAQ, and I did not find a matching entry. "
        "Please check the official notice or ask a human organiser."
    )


def answer_question(
    question: str,
    faq: dict[str, Any],
    *,
    system_prompt: str | None = None,
) -> str:
    languages = list(faq.get("languages") or ["en"])
    default = str(faq.get("default_language") or languages[0])
    language = detect_language(question, languages, default)
    key, base, model = api_settings()
    if not key:
        return fallback_answer(question, faq, language)

    prompt = system_prompt or load_system_prompt()
    messages = [
        {"role": "system", "content": prompt},
        {
            "role": "system",
            "content": "Public FAQ (the only allowed source):\n\n" + faq_as_text(faq),
        },
        {
            "role": "user",
            "content": (
                f"Reply in language code '{language}' unless the user clearly "
                f"wrote in another supported language.\n\nQuestion:\n{question}"
            ),
        },
    ]
    return chat_completion(messages, api_key=key, model=model, base_url=base)


def is_group_chat(chat: dict[str, Any]) -> bool:
    return str(chat.get("type") or "") in {"group", "supergroup"}


def telegram_api(token: str, method: str, payload: dict[str, Any] | None = None) -> Any:
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        body = json.loads(response.read().decode("utf-8"))
    if not body.get("ok"):
        raise RuntimeError(f"Telegram API error: {body}")
    return body.get("result")


def handle_update(
    update: dict[str, Any],
    *,
    faq: dict[str, Any],
    limiter: RateLimiter,
    allowed_chat_id: str | None,
    system_prompt: str,
) -> str | None:
    message = update.get("message") or update.get("edited_message")
    if not message:
        return None
    chat = message.get("chat") or {}
    if not is_group_chat(chat):
        return None
    chat_id = str(chat.get("id"))
    if allowed_chat_id and chat_id != str(allowed_chat_id):
        return None
    text = (message.get("text") or "").strip()
    if not text or text.startswith("/"):
        if text in {"/start", "/help"}:
            return (
                "I answer questions from the public FAQ in this group. "
                "I ignore private messages. I do not give legal advice beyond the FAQ."
            )
        return None
    user = message.get("from") or {}
    user_key = str(user.get("id") or chat_id)
    if not limiter.allow(user_key):
        return "Please wait a moment before asking another question."
    return answer_question(text, faq, system_prompt=system_prompt)


def run_telegram_bot(faq_path: str | Path) -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")
    faq = load_faq(faq_path)
    prompt = load_system_prompt()
    limiter = RateLimiter(
        max_calls=int(os.environ.get("FAQ_RATE_LIMIT", "5")),
        window_seconds=float(os.environ.get("FAQ_RATE_WINDOW_SECONDS", "600")),
    )
    allowed = os.environ.get("TELEGRAM_GROUP_ID") or None
    offset = 0
    print("FAQ bot polling. Direct messages are ignored.")
    while True:
        updates = telegram_api(
            token,
            "getUpdates",
            {"timeout": 50, "offset": offset, "allowed_updates": ["message"]},
        )
        for update in updates or []:
            offset = int(update["update_id"]) + 1
            reply = handle_update(
                update,
                faq=faq,
                limiter=limiter,
                allowed_chat_id=allowed,
                system_prompt=prompt,
            )
            if not reply:
                continue
            chat_id = update["message"]["chat"]["id"]
            telegram_api(
                token,
                "sendMessage",
                {"chat_id": chat_id, "text": reply[:4000]},
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Isolated community FAQ bot")
    parser.add_argument("--faq", default="examples/faq/faq.yaml")
    parser.add_argument("--ask", help="Answer one question locally and exit")
    parser.add_argument(
        "--telegram",
        action="store_true",
        help="Run the Telegram long-polling loop",
    )
    args = parser.parse_args(argv)
    faq = load_faq(args.faq)
    if args.ask:
        print(answer_question(args.ask, faq))
        return 0
    if args.telegram:
        return run_telegram_bot(args.faq)
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
