"""Fetch an official bulletin, match identifiers, and hand off to a human."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import yaml

from civic_agent.deadlines import add_working_days, load_holidays

DATE_ATTR_RE = re.compile(r'datetime=["\'](\d{4}-\d{2}-\d{2})')
ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


class _HTMLText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._chunks: list[str] = []

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self._chunks.append(text)

    def text(self) -> str:
        return "\n".join(self._chunks)


def load_config(path: str | Path) -> dict[str, Any]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Gazette config must be a YAML mapping")
    return data


def fetch_source(url: str) -> str:
    local = Path(url)
    if local.exists():
        return local.read_text(encoding="utf-8")
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "civic-agent-pattern/0.1 (gazette watcher)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8", errors="replace")


def html_to_text(html: str) -> str:
    parser = _HTMLText()
    parser.feed(html)
    return parser.text()


def parse_rss_items(xml_text: str) -> list[dict[str, str]]:
    root = ElementTree.fromstring(xml_text)
    items: list[dict[str, str]] = []
    for item in root.findall(".//item"):
        items.append(
            {
                "title": (item.findtext("title") or "").strip(),
                "description": (item.findtext("description") or "").strip(),
                "link": (item.findtext("link") or "").strip(),
                "pubDate": (item.findtext("pubDate") or "").strip(),
            }
        )
    return items


def extract_publication_date(raw: str, fallback: date | None = None) -> date:
    attr = DATE_ATTR_RE.search(raw)
    if attr:
        return date.fromisoformat(attr.group(1))
    iso = ISO_DATE_RE.search(raw)
    if iso:
        return date.fromisoformat(iso.group(1))
    return fallback or date.today()


def find_matches(text: str, config: dict[str, Any]) -> list[str]:
    match_cfg = config.get("match") or {}
    haystack = text.lower()
    hits: list[str] = []
    for case_id in match_cfg.get("case_ids") or []:
        if str(case_id).lower() in haystack:
            hits.append(str(case_id))
    for keyword in match_cfg.get("keywords") or []:
        if str(keyword).lower() in haystack:
            hits.append(str(keyword))
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique: list[str] = []
    for hit in hits:
        key = hit.lower()
        if key not in seen:
            seen.add(key)
            unique.append(hit)
    return unique


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"seen": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def write_handoff(
    directory: Path,
    *,
    matches: list[str],
    publication: date,
    deadline: date,
    excerpt: str,
    source: str,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = directory / f"{stamp}-handoff.md"
    body = "\n".join(
        [
            "# Gazette match — human review required",
            "",
            "This notice was generated automatically. A person must read the",
            "official publication, confirm the deadline, and decide what to do.",
            "This job does not file documents or send public messages.",
            "",
            f"- Source: `{source}`",
            f"- Matches: {', '.join(matches)}",
            f"- Publication date used: {publication.isoformat()}",
            f"- Computed deadline: {deadline.isoformat()}",
            "",
            "## Excerpt",
            "",
            excerpt[:2000],
            "",
        ]
    )
    path.write_text(body, encoding="utf-8")
    return path


def notify_webhook(message: str) -> None:
    url = os.environ.get("NOTIFY_WEBHOOK_URL")
    if not url:
        return
    payload = json.dumps({"text": message}).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=15):
        return


def run_watch(config_path: str | Path, *, dry_run: bool = False) -> int:
    config_file = Path(config_path)
    config = load_config(config_file)
    base = config_file.parent
    source = config.get("source") or {}
    url = str(source.get("url") or "")
    if not url:
        raise ValueError("source.url is required")
    source_path = Path(url)
    if not source_path.is_absolute() and (base / source_path).exists():
        url = str(base / source_path)
    elif not source_path.is_absolute() and Path(url).exists():
        url = str(Path(url))

    raw = fetch_source(url)
    source_type = str(source.get("type") or "html").lower()
    if source_type == "rss":
        items = parse_rss_items(raw)
        text = "\n".join(
            f"{item['title']}\n{item['description']}\n{item['pubDate']}" for item in items
        )
    else:
        text = html_to_text(raw) if "<" in raw else raw

    matches = find_matches(text, config)
    if not matches:
        print("No match. Nothing to notify.")
        return 0

    deadline_cfg = config.get("deadline") or {}
    holidays_file = deadline_cfg.get("holidays_file")
    holidays_path = None
    if holidays_file:
        candidate = Path(holidays_file)
        holidays_path = candidate if candidate.is_absolute() else base / candidate
        if not holidays_path.exists():
            holidays_path = Path(holidays_file)
    holidays = load_holidays(holidays_path)
    publication = extract_publication_date(
        raw,
        fallback=date.fromisoformat(deadline_cfg["publication_date"])
        if deadline_cfg.get("publication_date")
        else date.today(),
    )
    working_days = int(deadline_cfg.get("working_days") or 20)
    count_from = str(deadline_cfg.get("count_from") or "next_day")
    deadline = add_working_days(
        publication, working_days, holidays, count_from=count_from
    )

    state_file = Path(config.get("state_file") or "var/watcher-state.json")
    if not state_file.is_absolute():
        state_file = Path.cwd() / state_file
    state = load_state(state_file)
    fingerprint = f"{'|'.join(matches)}|{publication.isoformat()}"
    if not dry_run and fingerprint in state.get("seen", []):
        print("Match already handed off. No new notification.")
        return 0

    handoff_dir = Path((config.get("notify") or {}).get("handoff_dir") or "var/handoffs")
    message = (
        f"Gazette match: {', '.join(matches)}. "
        f"Publication {publication.isoformat()}. "
        f"Computed deadline {deadline.isoformat()}. Human review required."
    )
    print(message)
    if dry_run:
        print("Dry run: handoff file and state were not written.")
        return 0

    handoff = write_handoff(
        handoff_dir,
        matches=matches,
        publication=publication,
        deadline=deadline,
        excerpt=text,
        source=url,
    )
    print(f"Handoff written to {handoff}")
    notify_webhook(message)
    state.setdefault("seen", []).append(fingerprint)
    save_state(state_file, state)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Watch an official gazette for matches.")
    parser.add_argument(
        "--config",
        default="examples/gazette/config.yaml",
        help="Path to watcher YAML config",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    return run_watch(args.config, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
