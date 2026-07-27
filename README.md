# contextgate-datahub-agent
A governed context and decision receipt agent built with DataHub.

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

## Judge evidence

See [Fixture Replay evidence](docs/evidence/fixture-replay.md) for the tracked
inputs, expected decisions, representative receipt, read-back result, and exact
reproduction commands.

## Live DataHub path — pre-live scaffold

Fixture Replay remains the only verified execution mode. A fail-closed adapter
boundary now structurally prepares metadata read, receipt write, direct asset
read-back, and exact receipt verification for one known asset URN. It has been
tested only with an injected fake client; no concrete SDK or API binding has
been selected or verified against a DataHub instance.

The future live binding will require `DATAHUB_GMS_URL`, `DATAHUB_TOKEN`,
`DATAHUB_ASSET_URN`, and an explicit `DATAHUB_MUTATIONS_ENABLED=true`. See
`.env.example` for placeholders. Configuration is validated before client
operations, and token values are excluded from configuration representations.

No claim of live DataHub integration or successful live mutation is being made.
The blank [live round-trip evidence template](docs/evidence/live-datahub-roundtrip.md)
must be completed only after a real environment and exact binding are available.

## Current scope

Fixture Replay Mode uses no LLM and no external service. The live path has only
an environment-independent protocol and fake-client verification; concrete
DataHub calls and real-environment evidence remain intentionally incomplete.
