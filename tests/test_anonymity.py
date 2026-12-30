from pathlib import Path

from civic_agent.anonymity import scan_path, scan_text


def test_detects_email_and_phone_and_denylist(tmp_path: Path):
    sample = tmp_path / "page.html"
    # Assemble patterns at runtime so this repository stays free of sample contacts.
    email = "neighbor" + "@" + "example.org"
    phone = "+34" + " 600" + " 000" + " 000"
    sample.write_text(
        f"Write to {email} or call {phone}. SecretName\n",
        encoding="utf-8",
    )
    findings = scan_path(sample, denylist=["SecretName"])
    kinds = {item.kind for item in findings}
    assert kinds == {"email", "phone", "denylist"}


def test_clean_text_passes():
    findings = scan_text("Case CASE-0001 opens on 2027-01-15 for public information.")
    assert findings == []


def test_iso_dates_are_not_treated_as_phones():
    findings = scan_text("Published 2027-01-15 and reviewed 2027-01-16.")
    assert findings == []


def test_repository_itself_has_no_personal_data_patterns():
    repo = Path(__file__).resolve().parents[1]
    findings = scan_path(repo, denylist=[], skip_denylist_files=True)
    assert findings == [], findings
