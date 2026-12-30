# Isolated community FAQ bot

A Telegram group bot answers public questions from a curated FAQ. It runs as a separate process with no access to the operator's mail, drafts, identity documents, or home directory.

The bot is an information desk. It is not a lawyer and not a campaign organiser.

## Isolation

Give the bot process only:

- the FAQ file
- the system prompt
- `TELEGRAM_BOT_TOKEN`
- `XAI_API_KEY` (optional for the local fallback)
- optionally `TELEGRAM_GROUP_ID`

Do not mount the operator's private campaign files into that process. Do not reuse a mailbox token. If the bot host is compromised, the blast radius should be the public FAQ and the bot token.

## Behaviour

- Answers in the group or supergroup.
- Ignores direct messages.
- Can be limited to one group id.
- Supports more than one language in the FAQ file.
- Rate-limits each user.
- Uses the xAI API through the OpenAI-compatible endpoint `https://api.x.ai/v1`.
- Falls back to a simple FAQ lookup when `XAI_API_KEY` is unset, so the example still runs.

The system prompt lives in `prompts/faq_system.md`. It tells the model to:

- answer only from the FAQ
- refuse legal advice beyond the FAQ
- avoid personal data
- refer people to official sources
- refuse requests for operator identity or private files

## Run locally

```bash
python -m civic_agent.faq --faq examples/faq/faq.yaml --ask "When is the objection deadline?"
```

## Run on Telegram

1. Copy `.env.example` to `.env` and fill in placeholders.
2. Create a bot with Telegram's bot manager and add it to the group.
3. Start the loop:

```bash
set -a && source .env && set +a
python -m civic_agent.faq --faq examples/faq/faq.yaml --telegram
```

The process uses long polling. It does not need a public webhook.

## Curating the FAQ

Keep `examples/faq/faq.yaml` short and public. Update it when the official notice changes. Remove any sentence that would require private knowledge.

If a question needs a human, the right answer is to say so.

## Limits

- A language model can still wander. The FAQ and the prompt reduce that risk; they do not remove it.
- Rate limits are in memory and reset when the process restarts.
- The bot should not moderate by deleting other people's messages unless a human has designed and approved that separately. This template only answers.
