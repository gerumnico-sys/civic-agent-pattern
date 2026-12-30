"""Scan text or a directory for emails, phone-like numbers, and denylist terms."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"
)
DATE_RE = re.compile(
    r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?\b"
)
PHONE_CANDIDATE_RE = re.compile(
    r"(?<!\w)(?:\+|00)?\d[\d\s().\-]{7,}\d(?!\w)"
)

SKIP_DIR_NAMES = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "var",
    "node_modules",
}
SKIP_FILE_NAMES = {".env"}
TEXT_SUFFIXES = {
    ".md",
    ".txt",
    ".py",
    ".yml",
    ".yaml",
    ".html",
    ".htm",
    ".css",
    ".js",
    ".json",
    ".toml",
    ".ini",
    ".cfg",
    ".example",
    ".svg",
    ".xml",
    ".rst",
}


@dataclass(frozen=True)
class Finding:
    path: str
    kind: str
    match: str
    line: int


def load_denylist(path: str | Path | None) -> list[str]:
    if not path:
        return []
    terms: list[str] = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        terms.append(line)
    return terms


def _digit_count(value: str) -> int:
    return sum(ch.isdigit() for ch in value)


def find_phones(text: str) -> list[str]:
    """Return phone-like matches, ignoring ISO dates and short numbers."""
    cleaned = DATE_RE.sub(" ", text)
    found: list[str] = []
    for match in PHONE_CANDIDATE_RE.finditer(cleaned):
        candidate = match.group(0)
        digits = _digit_count(candidate)
        if digits < 9 or digits > 15:
            continue
        found.append(candidate.strip())
    return found


def scan_text(
    text: str,
    denylist: list[str] | None = None,
    *,
    path: str = "<text>",
) -> list[Finding]:
    findings: list[Finding] = []
    lines = text.splitlines() or [text]
    for index, line in enumerate(lines, start=1):
        for match in EMAIL_RE.finditer(line):
            findings.append(Finding(path, "email", match.group(0), index))
        for phone in find_phones(line):
            findings.append(Finding(path, "phone", phone, index))
        lowered = line.lower()
        for term in denylist or []:
            if term.lower() in lowered:
                findings.append(Finding(path, "denylist", term, index))
    return findings


def _is_text_file(path: Path) -> bool:
    if path.name in SKIP_FILE_NAMES:
        return False
    if path.suffix.lower() in TEXT_SUFFIXES or path.name in {
        "LICENSE",
        "Makefile",
        ".gitignore",
        ".env.example",
    }:
        return True
    return path.suffix == "" and path.name.endswith("example")


def scan_path(
    root: str | Path,
    denylist: list[str] | None = None,
    *,
    skip_denylist_files: bool = True,
) -> list[Finding]:
    root_path = Path(root)
    findings: list[Finding] = []
    paths = [root_path] if root_path.is_file() else sorted(root_path.rglob("*"))
    for path in paths:
        if not path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        if skip_denylist_files and path.name == "denylist.txt":
            continue
        if not _is_text_file(path):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = str(path if root_path.is_file() else path.relative_to(root_path))
        findings.extend(scan_text(text, denylist, path=rel))
    return findings


def format_findings(findings: list[Finding]) -> str:
    if not findings:
        return "No personal-data patterns found."
    lines = [f"{len(findings)} finding(s):"]
    for item in findings:
        lines.append(f"  {item.path}:{item.line}: {item.kind}: {item.match}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scan files for emails, phone patterns, and denylist terms."
    )
    parser.add_argument("path", help="File or directory to scan")
    parser.add_argument(
        "--denylist",
        help="Optional denylist file (one term per line)",
    )
    parser.add_argument(
        "--repo",
        action="store_true",
        help="Scan a repository tree (skips denylist files and build output)",
    )
    args = parser.parse_args(argv)
    denylist = load_denylist(args.denylist)
    findings = scan_path(
        args.path,
        denylist,
        skip_denylist_files=True if args.repo or not args.denylist else False,
    )
    print(format_findings(findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
