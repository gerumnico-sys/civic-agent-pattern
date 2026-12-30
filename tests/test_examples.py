from pathlib import Path

from civic_agent.gazette import find_matches, html_to_text, load_config, run_watch
from civic_agent.review import heuristic_check, load_sources, split_claims
from civic_agent.sitegen import build_site


def test_sample_bulletin_matches_case_id():
    html = Path("examples/gazette/sample-bulletin.html").read_text(encoding="utf-8")
    config = load_config("examples/gazette/config.yaml")
    matches = find_matches(html_to_text(html), config)
    assert "CASE-0001" in matches


def test_watcher_dry_run_on_sample(capsys, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    # Keep the example config reachable after changing directory.
    config = Path(__file__).resolve().parents[1] / "examples/gazette/config.yaml"
    assert run_watch(config, dry_run=True) == 0
    captured = capsys.readouterr()
    assert "CASE-0001" in captured.out
    assert "Human review required" in captured.out


def test_review_flags_hectare_mismatch():
    draft = Path("examples/review/draft.md").read_text(encoding="utf-8")
    sources = load_sources("examples/review/sources")
    rows = heuristic_check(split_claims(draft), sources)
    unsupported = [row for row in rows if row["status"] == "unsupported"]
    assert any("42" in row["claim"] for row in unsupported)


def test_static_site_builds_and_passes_anonymity(tmp_path: Path):
    out = tmp_path / "dist"
    build_site(
        content_dir=Path("examples/site/content"),
        templates_dir=Path("examples/site/templates"),
        output_dir=out,
        denylist_path=Path("examples/site/denylist.txt"),
    )
    assert (out / "en" / "index.html").exists()
    assert (out / "es" / "index.html").exists()
    html = (out / "en" / "index.html").read_text(encoding="utf-8")
    assert "analytics" not in html.lower()
    assert "<form" not in html.lower()
