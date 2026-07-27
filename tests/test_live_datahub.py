from copy import deepcopy

import pytest

from contextgate.live_datahub import (
    LiveConfigurationError,
    LiveDataHubAdapter,
    LiveDataHubConfig,
    LiveOperationError,
    verify_live_round_trip,
)

URN = "urn:li:dataset:(urn:li:dataPlatform:test,known,PROD)"
RECEIPT = {
    "receipt_id": "cg-allow",
    "question": "May this asset be used?",
    "decision": "ALLOW",
    "reason": "The asset is current, has an owner, and has no blocking condition.",
    "target_urn": URN,
    "evidence_urns": [URN],
    "state": "verified",
}


class FakeClient:
    def __init__(self) -> None:
        self.asset = {"urn": URN, "owner": "urn:li:corpuser:test"}
        self.receipt = None
        self.asset_reads = 0
        self.fail_write = False
        self.fail_read_back = False
        self.tamper = False

    def read_asset(self, urn: str) -> dict:
        self.asset_reads += 1
        return deepcopy(self.asset)

    def write_receipt(self, urn: str, receipt: dict) -> None:
        if self.fail_write:
            raise PermissionError("denied")
        self.receipt = deepcopy(receipt)

    def read_receipt(self, urn: str) -> dict:
        if self.fail_read_back:
            raise RuntimeError("unavailable")
        result = deepcopy(self.receipt)
        if self.tamper:
            result["decision"] = "BLOCK"
        return result


def config(**changes: object) -> LiveDataHubConfig:
    values = {
        "server_url": "https://datahub.example.invalid",
        "access_token": "runtime-only-token",
        "asset_urn": URN,
        "mutations_enabled": True,
    }
    values.update(changes)
    return LiveDataHubConfig(**values)


@pytest.mark.parametrize("server_url", ["", "not-a-url"])
def test_missing_or_invalid_url_fails_closed(server_url: str) -> None:
    with pytest.raises(LiveConfigurationError):
        config(server_url=server_url).validate()


def test_missing_token_fails_closed() -> None:
    with pytest.raises(LiveConfigurationError):
        config(access_token="").validate()


@pytest.mark.parametrize("asset_urn", ["", "dataset:known", "urn:li:dataset"])
def test_missing_or_malformed_urn_fails_closed(asset_urn: str) -> None:
    with pytest.raises(LiveConfigurationError):
        config(asset_urn=asset_urn).validate()


def test_mutation_must_be_explicitly_enabled() -> None:
    with pytest.raises(LiveConfigurationError):
        config(mutations_enabled=False).validate()


def test_successful_fake_read_write_and_direct_read_back() -> None:
    client = FakeClient()
    baseline = verify_live_round_trip(LiveDataHubAdapter(config(), client), RECEIPT)
    assert baseline == client.asset
    assert client.receipt == RECEIPT
    assert client.asset_reads == 2


def test_write_failure_is_not_success() -> None:
    client = FakeClient()
    client.fail_write = True
    with pytest.raises(LiveOperationError, match="write failed"):
        verify_live_round_trip(LiveDataHubAdapter(config(), client), RECEIPT)


def test_read_back_failure_is_not_success() -> None:
    client = FakeClient()
    client.fail_read_back = True
    with pytest.raises(LiveOperationError, match="read-back failed"):
        verify_live_round_trip(LiveDataHubAdapter(config(), client), RECEIPT)


def test_read_back_tampering_is_not_success() -> None:
    client = FakeClient()
    client.tamper = True
    with pytest.raises(LiveOperationError, match="does not match"):
        verify_live_round_trip(LiveDataHubAdapter(config(), client), RECEIPT)


def test_token_is_not_exposed_by_configuration_repr() -> None:
    assert "runtime-only-token" not in repr(config())
