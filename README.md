# ContextGate

A Python prototype that applies metadata governance rules and records the evidence behind each decision. The CLI replays fixture cases, returns `ALLOW`, `BLOCK`, or `REVIEW`, and verifies each stored decision receipt by reading it back. The demo runs locally from fixtures.

[Replay a fixture](#cli) · [Decision receipt schema](schemas/decision_receipt.schema.json) · [Reproduction evidence](docs/evidence/fixture-replay.md)

## Fixture Replay Mode

Fixture Replay Mode is the only implemented mode. It runs a deterministic,
fixture-backed version of the canonical flow:

1. accept a user question;
2. read metadata context from a fixture;
3. classify the request as `ALLOW`, `BLOCK`, or `REVIEW`;
4. generate a decision receipt;
5. write the receipt to a fixture-backed store; and
6. read the receipt back and verify that it matches.

The tracked fixture is read-only during replay. CLI receipts are written under
`.contextgate/`, while tests use temporary directories.

### Decisions

The rules use the following precedence: `BLOCK > REVIEW > ALLOW`.

- `BLOCK` when the asset is deprecated or has a `prohibited` or `do-not-use`
  tag.
- `REVIEW` when the owner is missing, evidence is insufficient, or metadata is
  ambiguous.
- `ALLOW` otherwise, when the asset is current, has an owner, and no blocking
  condition applies.

No other decision rules are applied.

## Setup

Fixture Replay Mode requires Python 3.11 or newer.

```console
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[test]"
```

On macOS or Linux, activate the environment with
`source .venv/bin/activate`.

## CLI

Replay the first fixture case:

```console
contextgate replay examples/fixtures/replay.json
```

Replay one named case:

```console
contextgate replay examples/fixtures/replay.json --case block
```

Replay every case:

```console
contextgate replay-all examples/fixtures/replay.json
```

Use `--output-dir` to select a different receipt directory. The default is
`.contextgate/`.

## Reproduction evidence

See [Fixture Replay evidence](docs/evidence/fixture-replay.md) for the tracked
inputs, expected decisions, representative receipt, read-back result, and exact
reproduction commands.

## Current scope

Fixture Replay Mode uses no LLM and no external service. Live DataHub metadata
reads, receipt mutation, and read-back verification are not implemented.
`DATAHUB_GMS_URL` and `DATAHUB_TOKEN` are reserved for that future interface.
