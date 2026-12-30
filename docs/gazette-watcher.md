# Official-gazette and deadline watcher

A scheduled job fetches an official bulletin, looks for case identifiers or keywords, and stays silent unless it finds a match. On a match it computes an objection deadline and hands the result to a human.

The job does not file documents, email the public, or post in a community chat.

## What it does

1. Load YAML config.
2. Fetch a local file, an HTML page, or an RSS feed.
3. Match `case_ids` and `keywords`.
4. If nothing matches, exit without a notification.
5. If something matches, compute `N` working days with a holiday calendar.
6. Write a handoff note and, optionally, post to an operator webhook.
7. Remember the match so the same notice is not handed off twice.

## Deadline rule

The default counting rule is `count_from: next_day`:

- The publication date itself does not count.
- Saturdays, Sundays, and dates in the holiday file are skipped.
- The returned date is the last day of the period.

Many administrative procedures use a rule of this kind. Some do not. Read the official notice and confirm the rule before anyone relies on the date.

Holiday calendars are plain YAML lists of ISO dates. Swap the file when you change jurisdiction.

## Run the example

```bash
python -m civic_agent.gazette --config examples/gazette/config.yaml --dry-run
python -m civic_agent.gazette --config examples/gazette/config.yaml
```

The sample bulletin is a local HTML file, so the demo needs no network. Point `source.url` at a real gazette search, RSS feed, or HTML page when you adapt the watcher.

## Schedule

Examples live in `examples/gazette/schedules/`:

- `crontab` for a user cron table
- `gazette-watcher.service` and `gazette-watcher.timer` for systemd
- `github-actions.yml` for a hosted weekday schedule

Keep credentials in the environment or in `.env`, never in the YAML.

## Human handoff

A match produces:

- a line on standard output
- a markdown file under `var/handoffs/`
- an optional webhook if `NOTIFY_WEBHOOK_URL` is set

A person then opens the official publication, confirms the deadline, and decides whether to update the public FAQ, the static site, or a draft filing.

## Limits

- HTML layouts differ. The example extracts text and looks for a `<time datetime="YYYY-MM-DD">` value or the first ISO date.
- A keyword match is not proof that the notice is the one you need. The human confirms.
- The watcher is a monitor, not a lawyer.
