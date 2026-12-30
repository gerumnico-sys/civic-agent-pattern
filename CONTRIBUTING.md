# Contributing

Thank you for helping keep this template small, readable, and reusable.

## Ground rules

- Keep the pattern generic. Do not add personal data, live credentials, or private case files.
- English is the language of code, comments, and documentation. Sample public pages may be bilingual.
- Prefer a short, working example over a large framework.
- A human approval gate stays in place for anything that would be sent or filed.
- Agents may be wrong. Tests and review notes should make verification easier.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python -m civic_agent.anonymity --repo .
```

## Pull requests

- Describe the change and why it belongs in a reusable template.
- Add or update tests when you change deadline counting or the anonymity checker.
- Run the tests and the repository anonymity scan before you open the pull request.
- Do not commit `.env`, handoff files, or generated `dist/` output.

## Security and privacy

If you find a way the examples could leak personal data or send a message without approval, open an issue with a minimal description and no private details.
