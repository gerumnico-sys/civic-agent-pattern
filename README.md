# civic-agent-pattern

An open template for running a civic or legal-participation campaign with AI agents, built around Grok and the xAI API. A human approves everything that goes out.

The repository documents four building blocks and includes a small runnable example of each. Adapt the YAML, the FAQ, and the prompts. Keep private data and credentials out of the public files.

## Why a human stays in the loop

Agents can read a long gazette, compare drafts with source documents, and keep a public FAQ consistent. They can also misread a notice, invent a date, or write a sentence that should never be sent.

This pattern therefore splits the work:

- Agents research, watch, draft, check, and prepare.
- A person confirms facts, signs filings, and sends correspondence.
- Public bots see only curated public knowledge.
- Nothing in these tools files an objection or sends a campaign email.

## Architecture

```mermaid
flowchart LR
  gazette[Official gazette] --> watcher[Deadline watcher]
  watcher --> human[Human operator]
  sources[Source documents] --> review[Cross-check and red-team]
  review --> human
  human -->|approves| outbound[Human signs and sends]
  faq[Public FAQ] --> bot[Isolated FAQ bot]
  bot --> group[Community group chat]
  content[Bilingual content] --> site[Static site]
  human --> site
  outbound --> authorities[Authorities and press]
```

The watcher, the review pipeline, the FAQ bot, and the site generator are separate programs. They share a rule: public output waits for a person.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Watch the sample gazette bulletin
python -m civic_agent.gazette --config examples/gazette/config.yaml --dry-run

# Ask the FAQ locally (no Telegram required)
python -m civic_agent.faq --faq examples/faq/faq.yaml --ask "When is the objection deadline?"

# Cross-check the sample draft
python -m civic_agent.review check \
  --draft examples/review/draft.md \
  --sources examples/review/sources \
  --out var/review-report.md

# Build the bilingual static site
python -m civic_agent.sitegen

# Tests and a repository anonymity scan
pytest -q
python -m civic_agent.anonymity --repo .
```

Copy `.env.example` only when you need the live model or Telegram. The examples run without real credentials: the FAQ bot falls back to the curated file, and the review pipeline uses an offline check.

## How the blocks fit together

1. **Gazette watcher.** A schedule fetches an official bulletin. On a match it computes the objection deadline and writes a handoff for a human. See [docs/gazette-watcher.md](docs/gazette-watcher.md).
2. **Document review.** A draft is checked against source documents and red-teamed. A person must approve before anyone treats the draft as ready. See [docs/document-review.md](docs/document-review.md).
3. **Static site.** Public pages are generated as bilingual HTML with no tracking, forms, or database. An anonymity checker scans the output. See [docs/static-publishing.md](docs/static-publishing.md).
4. **FAQ bot.** A separate Telegram agent answers group questions from the public FAQ and ignores direct messages. See [docs/faq-bot.md](docs/faq-bot.md).

A typical week looks like this: the watcher notices a publication; a human confirms the deadline; the site and FAQ are updated; neighbours ask questions in the group; any letter or press reply goes through review and approval before a person sends it.

## Case study

A residents' initiative in Spain used this pattern while objecting to a planning application. Agents carried out legal research, drafted an objection, built a bilingual static website, prepared a flyer, supported press outreach, watched the regional official gazette, and ran an isolated Telegram FAQ bot. A person approved outgoing correspondence.

This repository stays generic. It does not include that campaign's files, contacts, or identifiers. An anonymous showcase of the deployment is here: [https://pinaresdelmecli.es/builders/](https://pinaresdelmecli.es/builders/).

## Applicable beyond planning objections

The same loop — watch official notices, check drafts against sources, publish the minimum, answer from a public FAQ, and keep a human on the send button — fits other settings:

- **Small firms** that must follow a licence, inspection, or public-tender timetable and cannot staff a research desk.
- **NGOs** that coordinate comments on a consultation and need a public explainer without building a member database.
- **Families dealing with public authorities**, such as a benefits review, a school placement procedure, or a visa timetable, where deadlines and document lists matter.
- **Disaster-aid applications**, where many households face the same forms, the same missing documents, and the same official notices after a flood or fire.

In each case the agents prepare and check. A person remains responsible for what is filed.

## Responsible use

- Use lawful participation rights only: consultations, objections, information requests, and other procedures the rules actually provide.
- Do not harass people, publish private lives, or turn a procedure into a personal attack.
- Fact-check claims against source documents and official notices.
- A human signs and sends. The tools in this repository do not.
- Agents may be wrong. Verify dates, figures, and legal citations before anyone relies on them.

## Repository layout

```
civic_agent/          Python modules for the four blocks
docs/                 One note per block
examples/             Sample config, FAQ, draft, sources, and site content
prompts/              System and review prompt templates
tests/                Deadline and anonymity tests, plus example smoke tests
.env.example          Placeholder environment variables
```

## License

MIT. See [LICENSE](LICENSE).
