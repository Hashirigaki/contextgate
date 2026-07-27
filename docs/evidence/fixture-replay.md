# Fixture Replay evidence

This page is the judge-facing evidence index for the deterministic flow:

`read metadata → decide → generate receipt → write receipt → read it back → verify it`

## Tracked input and expected results

The input is [`examples/fixtures/replay.json`](../../examples/fixtures/replay.json).
All cases ask whether a customer-health dashboard can be used for a CFO-facing
QBR.

| Case | Relevant fixture metadata | Expected decision | Runtime receipt |
| --- | --- | --- | --- |
| `allow` | current, owned, sufficient evidence, unambiguous | `ALLOW` | `.contextgate/cg-allow.json` |
| `block` | deprecated | `BLOCK` | `.contextgate/cg-block.json` |
| `review` | owner missing | `REVIEW` | `.contextgate/cg-review.json` |

The implemented precedence remains `BLOCK > REVIEW > ALLOW`.

## Reproduce

After completing the setup in the project README, run:

```console
contextgate replay examples/fixtures/replay.json
contextgate replay examples/fixtures/replay.json --case block
contextgate replay-all examples/fixtures/replay.json
.venv\Scripts\python.exe -m pytest -q
```

On macOS or Linux, use `.venv/bin/python -m pytest -q` for the final command.
The replay commands do not modify the tracked fixture. They write generated
receipts to the gitignored `.contextgate/` directory.

## Representative generated receipt

The named `block` replay prints and persists:

```json
{
  "decision": "BLOCK",
  "evidence_urns": [
    "urn:li:dataset:customer-health-deprecated"
  ],
  "question": "Can I use this customer-health dashboard for a CFO-facing QBR?",
  "reason": "The asset is deprecated.",
  "receipt_id": "cg-block",
  "state": "verified",
  "target_urn": "urn:li:dataset:customer-health-deprecated"
}
```

The receipt conforms to
[`schemas/decision_receipt.schema.json`](../../schemas/decision_receipt.schema.json).

## Read-back verification

Result: **PASS**.

Each replay validates the generated receipt against the schema, writes it
through `FixtureReceiptStore`, reads the persisted JSON back through the same
store, and requires exact equality before the command returns successfully.
The tests also cover the failure path by modifying the persisted receipt and
confirming that verification raises `VerificationError`.
