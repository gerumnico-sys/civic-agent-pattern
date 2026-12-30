"""Cross-check a draft against sources, red-team it, and wait for a human."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from civic_agent.xai import api_settings, chat_completion

SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9./-]{1,}")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")


def read_text(path: str | Path) -> str:
    return Path(path).read_text(encoding="utf-8")


def load_sources(directory: str | Path) -> dict[str, str]:
    root = Path(directory)
    sources: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".md", ".txt", ".html"}:
            sources[str(path.relative_to(root))] = path.read_text(encoding="utf-8")
    if not sources:
        raise ValueError(f"No source documents found in {root}")
    return sources


def split_claims(draft: str) -> list[str]:
    claims: list[str] = []
    for line in draft.splitlines():
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        for raw in SENTENCE_RE.split(text):
            sentence = raw.strip()
            if len(sentence) < 20:
                continue
            if NUMBER_RE.search(sentence) or sentence.lower().startswith("the "):
                claims.append(sentence)
    return claims


def heuristic_check(claims: list[str], sources: dict[str, str]) -> list[dict[str, str]]:
    corpus = "\n".join(sources.values()).lower()
    rows: list[dict[str, str]] = []
    for claim in claims:
        numbers = NUMBER_RE.findall(claim)
        missing_numbers = [n for n in numbers if n.lower() not in corpus]
        distinctive = [
            token
            for token in TOKEN_RE.findall(claim)
            if len(token) > 4 and not token.isdigit()
        ]
        missing_tokens = [t for t in distinctive if t.lower() not in corpus]
        if missing_numbers:
            status = "unsupported"
            detail = "Figures not found in sources: " + ", ".join(missing_numbers)
        elif len(missing_tokens) > max(2, len(distinctive) // 2):
            status = "needs_human"
            detail = "Several distinctive terms were not found in the sources."
        else:
            status = "supported"
            detail = "Key figures and terms appear in the source documents."
        rows.append({"claim": claim, "status": status, "detail": detail})
    return rows


def llm_pass(prompt_path: Path, draft: str, sources: dict[str, str]) -> str | None:
    key, base, model = api_settings()
    if not key:
        return None
    prompt = prompt_path.read_text(encoding="utf-8")
    source_blob = "\n\n".join(f"## {name}\n{text}" for name, text in sources.items())
    messages = [
        {"role": "system", "content": prompt},
        {
            "role": "user",
            "content": f"# Draft\n{draft}\n\n# Sources\n{source_blob}",
        },
    ]
    return chat_completion(messages, api_key=key, model=model, base_url=base)


def heuristic_red_team(draft: str, sources: dict[str, str]) -> str:
    source_blob = "\n".join(sources.values()).lower()
    notes = [
        "Offline red-team checklist (no XAI_API_KEY). A human should still argue the other side.",
        "",
        "- Which sentences would the applicant or authority call speculative?",
        "- Which figures are rounded, outdated, or taken from a superseded document?",
        "- Which legal conclusions go beyond what the sources actually say?",
        "- What fact, if wrong, would most damage credibility?",
    ]
    if "revised" in source_blob and "revised" not in draft.lower():
        notes.append(
            "- A source mentions a revision. Check whether the draft still relies on older figures."
        )
    if "draft" in draft.lower():
        notes.append("- The text still calls itself a draft. Do not send it as a filing.")
    return "\n".join(notes)


def render_report(
    *,
    draft_path: Path,
    rows: list[dict[str, str]],
    red_team: str,
    llm_claims: str | None,
    llm_red_team: str | None,
) -> str:
    lines = [
        "# Review report",
        "",
        f"Draft: `{draft_path}`",
        "",
        "This report is advisory. Nothing is filed or sent until a human approves.",
        "",
        "## Factual cross-check",
        "",
    ]
    if llm_claims:
        lines.extend(["### Model review", "", llm_claims, "", "### Offline check", ""])
    for row in rows:
        lines.append(f"- **{row['status']}**: {row['claim']}")
        lines.append(f"  - {row['detail']}")
    lines.extend(["", "## Red-team notes", ""])
    if llm_red_team:
        lines.extend([llm_red_team, "", "### Offline checklist", ""])
    lines.extend([red_team, "", "## Approval", "", "Status: **pending human approval**", ""])
    return "\n".join(lines)


def report_digest(report_text: str) -> str:
    return hashlib.sha256(report_text.encode("utf-8")).hexdigest()


def approval_file_ok(path: Path, digest: str) -> bool:
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8")
    return "APPROVED" in text.splitlines()[0:3] and digest in text


def write_approval(path: Path, digest: str) -> None:
    path.write_text(
        "\n".join(
            [
                "APPROVED",
                f"report_sha256: {digest}",
                "note: A human confirmed this draft may be used. The tool still does not send it.",
                "",
            ]
        ),
        encoding="utf-8",
    )


def run_review(
    draft_path: Path,
    sources_dir: Path,
    out_path: Path,
    *,
    prompt_dir: Path = Path("prompts"),
) -> str:
    draft = read_text(draft_path)
    sources = load_sources(sources_dir)
    rows = heuristic_check(split_claims(draft), sources)
    llm_claims = llm_pass(prompt_dir / "claim_check.md", draft, sources)
    llm_red = llm_pass(prompt_dir / "red_team.md", draft, sources)
    report = render_report(
        draft_path=draft_path,
        rows=rows,
        red_team=heuristic_red_team(draft, sources),
        llm_claims=llm_claims,
        llm_red_team=llm_red,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    return report


def approve_report(
    report_path: Path,
    *,
    approval_file: Path | None,
    interactive: bool,
) -> int:
    report = report_path.read_text(encoding="utf-8")
    digest = report_digest(report)
    target = approval_file or report_path.with_suffix(".approved")
    if approval_file and approval_file_ok(approval_file, digest):
        print(f"Approval file accepted: {approval_file}")
        print("A human may now sign and send. This tool does not send anything.")
        return 0
    if not interactive:
        print("Not approved. Provide --interactive or a valid approval file.")
        print(f"Expected report_sha256: {digest}")
        return 2
    print(report)
    print()
    typed = input("Type APPROVE to confirm a human has reviewed this draft: ").strip()
    if typed != "APPROVE":
        print("Approval refused.")
        return 2
    write_approval(target, digest)
    print(f"Approval recorded in {target}")
    print("A human may now sign and send. This tool does not send anything.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cross-check a draft and require human approval."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    review_p = sub.add_parser("check", help="Write a review report")
    review_p.add_argument("--draft", required=True)
    review_p.add_argument("--sources", required=True)
    review_p.add_argument("--out", default="var/review-report.md")

    approve_p = sub.add_parser("approve", help="Record explicit human approval")
    approve_p.add_argument("--report", required=True)
    approve_p.add_argument("--approval-file")
    approve_p.add_argument("--interactive", action="store_true")

    args = parser.parse_args(argv)
    if args.command == "check":
        report = run_review(Path(args.draft), Path(args.sources), Path(args.out))
        print(f"Wrote {args.out}")
        print(f"report_sha256: {report_digest(report)}")
        print("Status: pending human approval. Nothing was sent.")
        return 0
    approval = Path(args.approval_file) if args.approval_file else None
    return approve_report(
        Path(args.report),
        approval_file=approval,
        interactive=args.interactive or approval is None,
    )


if __name__ == "__main__":
    sys.exit(main())
