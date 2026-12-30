# Document cross-check, red-team, and approval gate

Before a draft objection, letter, or press reply goes out, a pipeline checks factual claims against source documents and argues the other side. A human must then approve. The tools never send the draft.

## Pipeline

1. Load the draft and a folder of source documents.
2. Extract candidate factual claims.
3. Check those claims against the sources.
4. Run an adversarial review.
5. Write a markdown report marked **pending human approval**.
6. Record approval only after a CLI confirmation or a valid approval file.

If `XAI_API_KEY` is set, the pipeline also asks the model to cross-check claims and to red-team the draft, using the templates in `prompts/`. If the key is unset, a deterministic offline check still runs so the example works.

## Offline check

The offline check is deliberately simple:

- Sentences with figures, or other substantial sentences, become candidate claims.
- A figure that does not appear in the sources is marked `unsupported`.
- A claim whose distinctive terms mostly do not appear in the sources is marked `needs_human`.

This catches the sample error in `examples/review/draft.md`, which says 42 hectares while the source says 40. It will miss subtler problems. Use the model pass and a human reader for those.

## Run the example

```bash
python -m civic_agent.review check \
  --draft examples/review/draft.md \
  --sources examples/review/sources \
  --out var/review-report.md
```

Approve interactively:

```bash
python -m civic_agent.review approve --report var/review-report.md --interactive
```

Type `APPROVE` only after a person has read the draft, the sources, and the report.

Or prepare an approval file whose first lines contain `APPROVED` and the `report_sha256` printed by the check step:

```bash
python -m civic_agent.review approve \
  --report var/review-report.md \
  --approval-file var/review-report.approved
```

Approval means a human may sign and send. It does not send anything.

## Prompt templates

- `prompts/claim_check.md` — list claims and mark support
- `prompts/red_team.md` — argue the other side and flag weak points

Keep the model output in the report. Do not paste it into a filing without reading it.

## What this is not

- Not an automatic filing system
- Not a substitute for a qualified adviser where one is needed
- Not permission to send mail because a model sounded confident
