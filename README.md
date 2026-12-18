# AI Support Ticket Assistant

A deterministic retrieval-based assistant for ERP support tickets.

## Requirements
- Python 3.10+
- Standard library only (no API key required)

## Run
From the repository root:

```bash
python -m solution index --tickets data/tickets/past_tickets.json
python -m solution predict --input my_tickets.jsonl --output predictions.jsonl
python -m solution evaluate --gold data/tickets/practice_tickets.json --out submission/metrics.json
python -m solution view --predictions predictions.jsonl --ticket-id T-90001 --role client
python -m solution view --predictions predictions.jsonl --ticket-id T-90001 --role developer --user dev_17 --assigned-to dev_17
```

`my_tickets.jsonl` must contain one ticket JSON object per line. The knowledge base uses `past_tickets.json` and module notes only. Practice tickets are used only by `evaluate`.

## Design
The system uses local lexical retrieval over historical tickets and module notes. It does not call an external LLM. It produces source citations, deterministic routing decisions, confidence estimates and per-ticket latency/cost telemetry. Developer-only details are filtered by the `view` command based on explicit role, user and assignment arguments.
