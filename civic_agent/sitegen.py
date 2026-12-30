"""Build a bilingual static site from YAML content. No tracking, forms, or database."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

from civic_agent.anonymity import format_findings, load_denylist, scan_path


def load_pages(content_dir: Path) -> dict[str, list[dict[str, Any]]]:
    pages: dict[str, list[dict[str, Any]]] = {}
    for lang_dir in sorted(p for p in content_dir.iterdir() if p.is_dir()):
        lang_pages: list[dict[str, Any]] = []
        for path in sorted(lang_dir.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            data["slug"] = data.get("slug") or path.stem
            data["lang"] = lang_dir.name
            lang_pages.append(data)
        pages[lang_dir.name] = lang_pages
    return pages


def build_site(
    *,
    content_dir: Path,
    templates_dir: Path,
    output_dir: Path,
    denylist_path: Path | None = None,
) -> Path:
    pages = load_pages(content_dir)
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)

    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    template = env.get_template("page.html")
    languages = sorted(pages)
    for lang, lang_pages in pages.items():
        nav = [{"slug": page["slug"], "title": page.get("title", page["slug"])} for page in lang_pages]
        for page in lang_pages:
            html = template.render(
                page=page,
                lang=lang,
                languages=languages,
                nav=nav,
                other_langs=[code for code in languages if code != lang],
            )
            target_dir = output_dir / lang
            target_dir.mkdir(parents=True, exist_ok=True)
            filename = "index.html" if page["slug"] == "index" else f"{page['slug']}.html"
            (target_dir / filename).write_text(html, encoding="utf-8")

    index = env.get_template("root.html")
    (output_dir / "index.html").write_text(
        index.render(languages=languages),
        encoding="utf-8",
    )

    denylist = load_denylist(denylist_path) if denylist_path else []
    findings = scan_path(output_dir, denylist, skip_denylist_files=True)
    if findings:
        raise SystemExit(format_findings(findings))
    return output_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the bilingual static site")
    parser.add_argument("--content", default="examples/site/content")
    parser.add_argument("--templates", default="examples/site/templates")
    parser.add_argument("--out", default="dist")
    parser.add_argument("--denylist", default="examples/site/denylist.txt")
    args = parser.parse_args(argv)
    build_site(
        content_dir=Path(args.content),
        templates_dir=Path(args.templates),
        output_dir=Path(args.out),
        denylist_path=Path(args.denylist) if args.denylist else None,
    )
    print(f"Wrote static site to {args.out}")
    print("Anonymity check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
