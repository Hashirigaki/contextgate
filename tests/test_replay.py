import json
from pathlib import Path

import pytest
from jsonschema import ValidationError

from contextgate.replay import (
    FixtureReceiptStore,
    VerificationError,
    classify,
    load_json,
    replay_case,
    validate_receipt,
    verify_read_back,
)

ROOT = Path(__file__).parents[1]
FIXTURE_PATH = ROOT / "examples/fixtures/replay.json"
POLICY_PATH = ROOT / "config/fixture-policy.json"
SCHEMA_PATH = ROOT / "schemas/decision_receipt.schema.json"


def replay(case_id: str, tmp_path: Path) -> dict:
    return replay_case(
        FIXTURE_PATH,
        case_id,
        tmp_path,
        policy_path=POLICY_PATH,
        schema_path=SCHEMA_PATH,
    )


def test_allow_fixture_produces_allow(tmp_path: Path) -> None:
    assert replay("allow", tmp_path)["decision"] == "ALLOW"


def test_block_fixture_produces_block(tmp_path: Path) -> None:
    assert replay("block", tmp_path)["decision"] == "BLOCK"


def test_review_fixture_produces_review(tmp_path: Path) -> None:
    assert replay("review", tmp_path)["decision"] == "REVIEW"


def test_block_takes_precedence_over_review() -> None:
    metadata = {
        "deprecated": True,
        "tags": [],
        "owner": None,
        "evidence_sufficient": False,
        "metadata_ambiguous": True,
    }
    decision, reason = classify(metadata, load_json(POLICY_PATH))
    assert decision == "BLOCK"
    assert reason == "The asset is deprecated."


def test_generated_receipt_matches_json_schema(tmp_path: Path) -> None:
    validate_receipt(replay("allow", tmp_path), SCHEMA_PATH)


def test_missing_required_receipt_fields_fail_validation(tmp_path: Path) -> None:
    receipt = replay("allow", tmp_path)
    del receipt["reason"]
    with pytest.raises(ValidationError):
        validate_receipt(receipt, SCHEMA_PATH)


def test_invalid_decision_values_fail_validation(tmp_path: Path) -> None:
    receipt = replay("allow", tmp_path)
    receipt["decision"] = "MAYBE"
    with pytest.raises(ValidationError):
        validate_receipt(receipt, SCHEMA_PATH)


def test_read_back_succeeds_when_receipts_match(tmp_path: Path) -> None:
    receipt = replay("allow", tmp_path)
    stored = FixtureReceiptStore(tmp_path).read(receipt["receipt_id"])
    verify_read_back(receipt, stored)


def test_read_back_fails_when_stored_receipt_changes(tmp_path: Path) -> None:
    receipt = replay("allow", tmp_path)
    receipt_path = tmp_path / "cg-allow.json"
    changed = json.loads(receipt_path.read_text(encoding="utf-8"))
    changed["reason"] = "Changed after storage."
    receipt_path.write_text(json.dumps(changed), encoding="utf-8")
    stored = FixtureReceiptStore(tmp_path).read(receipt["receipt_id"])
    with pytest.raises(VerificationError):
        verify_read_back(receipt, stored)


def test_replay_is_reproducible(tmp_path: Path) -> None:
    first = replay("allow", tmp_path / "first")
    second = replay("allow", tmp_path / "second")
    assert first["decision"] == second["decision"]
    assert first["receipt_id"] == second["receipt_id"]
