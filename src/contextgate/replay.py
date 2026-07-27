"""Deterministic, fixture-backed ContextGate replay workflow."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from jsonschema import validate

from contextgate.adapters import AssetReceiptAdapter

DEFAULT_POLICY_PATH = Path("config/fixture-policy.json")
DEFAULT_SCHEMA_PATH = Path("schemas/decision_receipt.schema.json")
DEFAULT_OUTPUT_DIR = Path(".contextgate")


class VerificationError(RuntimeError):
    """Raised when a stored receipt does not match the generated receipt."""


class FixtureReceiptStore:
    """Persist receipts outside the tracked input fixture."""

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)

    def write(self, receipt: dict[str, Any]) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / f"{receipt['receipt_id']}.json"
        path.write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    def read(self, receipt_id: str) -> dict[str, Any]:
        path = self.output_dir / f"{receipt_id}.json"
        return json.loads(path.read_text(encoding="utf-8"))


class FixtureReplayAdapter:
    """Expose fixture metadata and receipt storage through the shared boundary."""

    def __init__(
        self, fixture_case: dict[str, Any], output_dir: str | Path
    ) -> None:
        self._fixture_case = fixture_case
        self._store = FixtureReceiptStore(output_dir)
        self._receipt_ids: dict[str, str] = {}

    def read_asset(self, urn: str) -> dict[str, Any]:
        if urn != self._fixture_case["target_urn"]:
            raise ValueError(f"Unknown fixture asset: {urn}")
        return self._fixture_case["metadata"]

    def write_receipt(self, urn: str, receipt: dict[str, Any]) -> None:
        if urn != self._fixture_case["target_urn"]:
            raise ValueError(f"Unknown fixture asset: {urn}")
        self._store.write(receipt)
        self._receipt_ids[urn] = receipt["receipt_id"]

    def read_receipt(self, urn: str) -> dict[str, Any]:
        try:
            receipt_id = self._receipt_ids[urn]
        except KeyError as error:
            raise ValueError(f"No receipt stored for fixture asset: {urn}") from error
        return self._store.read(receipt_id)


def load_json(path: str | Path) -> Any:
    """Load JSON from a UTF-8 file."""

    return json.loads(Path(path).read_text(encoding="utf-8"))


def classify(
    metadata: dict[str, Any], policy: dict[str, Any]
) -> tuple[str, str]:
    """Classify metadata using only the configured rules and precedence."""

    if metadata["deprecated"]:
        return "BLOCK", "The asset is deprecated."

    prohibited_tags = set(policy["blocking_tags"])
    matching_tags = prohibited_tags.intersection(metadata["tags"])
    if matching_tags:
        tag = sorted(matching_tags)[0]
        return "BLOCK", f"The asset has the {tag} tag."

    if not metadata.get("owner"):
        return "REVIEW", "The asset owner is missing."

    if not metadata["evidence_sufficient"]:
        return "REVIEW", "The evidence is insufficient."

    if metadata["metadata_ambiguous"]:
        return "REVIEW", "The metadata state is ambiguous."

    return "ALLOW", "The asset is current, has an owner, and has no blocking condition."


def generate_receipt(
    fixture_case: dict[str, Any], decision: str, reason: str
) -> dict[str, Any]:
    """Generate the exact decision-receipt shape."""

    return {
        "receipt_id": f"cg-{fixture_case['id']}",
        "question": fixture_case["question"],
        "decision": decision,
        "reason": reason,
        "target_urn": fixture_case["target_urn"],
        "evidence_urns": fixture_case["evidence_urns"],
        "state": "verified",
    }


def validate_receipt(
    receipt: dict[str, Any], schema_path: str | Path = DEFAULT_SCHEMA_PATH
) -> None:
    """Validate a receipt against the repository JSON Schema."""

    validate(instance=receipt, schema=load_json(schema_path))


def verify_read_back(
    generated_receipt: dict[str, Any], stored_receipt: dict[str, Any]
) -> None:
    """Require exact equality between generated and stored receipts."""

    if generated_receipt != stored_receipt:
        raise VerificationError("Stored receipt does not match generated receipt.")


def replay_case(
    fixture_path: str | Path,
    case_id: str,
    output_dir: str | Path,
    *,
    policy_path: str | Path = DEFAULT_POLICY_PATH,
    schema_path: str | Path = DEFAULT_SCHEMA_PATH,
) -> dict[str, Any]:
    """Run the full fixture-backed flow for one case."""

    fixtures = load_json(fixture_path)
    try:
        fixture_case = next(case for case in fixtures["cases"] if case["id"] == case_id)
    except StopIteration as error:
        raise ValueError(f"Unknown fixture case: {case_id}") from error

    adapter: AssetReceiptAdapter = FixtureReplayAdapter(fixture_case, output_dir)
    urn = fixture_case["target_urn"]
    decision, reason = classify(adapter.read_asset(urn), load_json(policy_path))
    receipt = generate_receipt(fixture_case, decision, reason)
    validate_receipt(receipt, schema_path)

    adapter.write_receipt(urn, receipt)
    stored_receipt = adapter.read_receipt(urn)
    verify_read_back(receipt, stored_receipt)
    return receipt


def _add_common_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("fixture", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)


def build_parser() -> argparse.ArgumentParser:
    """Build the small Fixture Replay Mode CLI."""

    parser = argparse.ArgumentParser(prog="contextgate")
    commands = parser.add_subparsers(dest="command", required=True)

    replay_parser = commands.add_parser("replay", help="Replay one fixture case.")
    _add_common_arguments(replay_parser)
    replay_parser.add_argument("--case", dest="case_id")

    replay_all_parser = commands.add_parser(
        "replay-all", help="Replay every fixture case."
    )
    _add_common_arguments(replay_all_parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the Fixture Replay Mode CLI."""

    args = build_parser().parse_args(argv)
    fixtures = load_json(args.fixture)
    case_ids = [case["id"] for case in fixtures["cases"]]

    if args.command == "replay":
        selected_ids = [args.case_id or case_ids[0]]
    else:
        selected_ids = case_ids

    receipts = [
        replay_case(args.fixture, case_id, args.output_dir) for case_id in selected_ids
    ]
    output: Any = receipts[0] if args.command == "replay" else receipts
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
