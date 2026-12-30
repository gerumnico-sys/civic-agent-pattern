# Static, data-minimal publishing

The public site is a set of HTML files generated from YAML and Jinja templates. There is no database, no login, no form, and no tracker.

## Why this shape

A civic campaign needs a stable public page: what the procedure is, where the official notice lives, and how a person can take part. It does not need to collect visitor data to do that.

A static site plus an external group chat keeps personal data out of the campaign's own servers. See the privacy checklist below.

## Build the example

```bash
python -m civic_agent.sitegen \
  --content examples/site/content \
  --templates examples/site/templates \
  --out dist \
  --denylist examples/site/denylist.txt
```

The generator writes `dist/en/` and `dist/es/`, then runs the anonymity checker on the output. The build fails if it finds an email, a phone-like number, or a denylist term.

Serve `dist/` with any static host. Add HTTPS at the host. Do not add analytics "just to see traffic".

## Content layout

```
examples/site/content/en/*.yaml
examples/site/content/es/*.yaml
examples/site/templates/page.html
```

Each YAML page has a title, an optional lead, and sections. Add a language by adding a folder. Keep both languages aligned.

## Anonymity checker

```bash
python -m civic_agent.anonymity dist --denylist examples/site/denylist.txt
python -m civic_agent.anonymity --repo .
```

The checker looks for:

- email-shaped strings
- phone-like numbers with 9 to 15 digits
- terms listed in a denylist file

Put real names, numbers, and street fragments in a private denylist on the machine that builds the live site. Do not commit that private denylist.

## Privacy checklist

Use this before publishing.

1. **Purpose.** Publish only what a reader needs in order to understand the procedure and decide whether to take part.
2. **No collection by default.** No forms, accounts, comments, or newsletters on the campaign site.
3. **No tracking.** No analytics, pixels, or third-party fonts that phone home.
4. **No database.** Static files cannot leak a user table that does not exist.
5. **External group chat.** Conversation happens in a tool the community already uses. The campaign does not host the chat logs.
6. **Public FAQ only.** The bot sees the curated FAQ, not organiser files.
7. **Anonymity of organisers.** Do not put personal emails, phone numbers, or home addresses on the site. Use a role mailbox only if a human has decided that is necessary, and keep it off this template repository.
8. **Downloads.** If you publish a template letter, strip metadata and personal examples.
9. **Retention.** If you later add any processing, write down why, how long you keep it, and how someone can object. Prefer not to add it.
10. **Review.** Run the anonymity checker on every build.

## GDPR minimisation: static site and external chat

This is a design rationale, not legal advice.

A self-hosted forum usually means accounts, IP logs, message stores, moderation queues, password resets, and a duty to handle access or deletion requests. That is a lot of personal data for a neighbourhood procedure.

A static site avoids collecting visitor identities. An external group chat leaves conversation on a service the participants already chose, with that service's own controls. The campaign still has duties if it later processes personal data, but the default design collects less.

Choose this pattern when the public task is to inform and to point people at official channels. Choose a hosted forum only if you truly need threaded archives under your own control, and then budget for the data-protection work that comes with it.

## Limits

- Static pages can still contain a mistake. A human reviews public text.
- The checker finds patterns. It cannot prove that a page is anonymous.
- Hosting logs at the provider are outside this generator. Pick a host and a log setting on purpose.
