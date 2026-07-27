"""Fail-closed scaffold for a future live DataHub adapter."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol
from urllib.parse import urlparse

from contextgate.replay import VerificationError, verify_read_back

_URN_PATTERN = re.compile(r"^urn:li:[^:\s]+:.+$")


class LiveConfigurationError(ValueError):
    """Raised before live work when required configuration is unsafe."""


class LiveOperationError(RuntimeError):
    """Raised when a live operation fails or cannot be verified."""


@dataclass(frozen=True)
class LiveDataHubConfig:
    """Environment-independent live connection settings."""

    server_url: str
    access_token: str = field(repr=False)
    asset_urn: str
    mutations_enabled: bool

    @classmethod
    def from_environment(
        cls, environment: Mapping[str, str] | None = None
    ) -> "LiveDataHubConfig":
        values = os.environ if environment is None else environment
        enabled = values.get("DATAHUB_MUTATIONS_ENABLED", "").strip().lower()
        return cls(
            server_url=values.get("DATAHUB_GMS_URL", "").strip(),
            access_token=values.get("DATAHUB_TOKEN", "").strip(),
            asset_urn=values.get("DATAHUB_ASSET_URN", "").strip(),
            mutations_enabled=enabled == "true",
        )

    def validate(self) -> None:
        parsed = urlparse(self.server_url)
        if not self.server_url or parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise LiveConfigurationError("A valid DataHub server URL is required.")
        if not self.access_token:
            raise LiveConfigurationError("A DataHub access token is required.")
        if not self.asset_urn or not _URN_PATTERN.fullmatch(self.asset_urn):
            raise LiveConfigurationError("A valid known asset URN is required.")
        if not self.mutations_enabled:
            raise LiveConfigurationError(
                "Live mutations must be explicitly enabled with "
                "DATAHUB_MUTATIONS_ENABLED=true."
            )


class DataHubClient(Protocol):
    """Unbound client operations required from a future DataHub binding."""

    def read_asset(self, urn: str) -> dict[str, Any]:
        """Read asset metadata directly by URN."""

    def write_receipt(self, urn: str, receipt: dict[str, Any]) -> None:
        """Write a decision-receipt summary to the asset."""

    def read_receipt(self, urn: str) -> dict[str, Any]:
        """Read the decision-receipt summary from the asset."""


class LiveDataHubAdapter:
    """Validate configuration and fail closed around an injected client."""

    def __init__(self, config: LiveDataHubConfig, client: DataHubClient) -> None:
        self._config = config
        self._client = client

    @property
    def asset_urn(self) -> str:
        """Return the single configured asset URN."""

        return self._config.asset_urn

    def _validate_urn(self, urn: str) -> None:
        self._config.validate()
        if urn != self._config.asset_urn:
            raise LiveConfigurationError("The requested URN is not the configured asset.")

    def read_asset(self, urn: str) -> dict[str, Any]:
        self._validate_urn(urn)
        try:
            asset = self._client.read_asset(urn)
        except Exception as error:
            raise LiveOperationError("DataHub asset read failed.") from error
        if not isinstance(asset, dict) or not asset:
            raise LiveOperationError("DataHub asset metadata is missing or invalid.")
        return asset

    def write_receipt(self, urn: str, receipt: dict[str, Any]) -> None:
        self._validate_urn(urn)
        try:
            self._client.write_receipt(urn, receipt)
        except Exception as error:
            raise LiveOperationError("DataHub receipt write failed.") from error

    def read_receipt(self, urn: str) -> dict[str, Any]:
        self._validate_urn(urn)
        try:
            receipt = self._client.read_receipt(urn)
        except Exception as error:
            raise LiveOperationError("DataHub receipt read-back failed.") from error
        if not isinstance(receipt, dict) or not receipt:
            raise LiveOperationError("DataHub receipt read-back is missing or invalid.")
        return receipt


def verify_live_round_trip(
    adapter: LiveDataHubAdapter, receipt: dict[str, Any]
) -> dict[str, Any]:
    """Read, write, directly re-read, and verify one configured asset."""

    urn = adapter.asset_urn
    baseline = adapter.read_asset(urn)
    adapter.write_receipt(urn, receipt)
    adapter.read_asset(urn)
    stored_receipt = adapter.read_receipt(urn)
    try:
        verify_read_back(receipt, stored_receipt)
    except VerificationError as error:
        raise LiveOperationError("DataHub receipt read-back does not match.") from error
    return baseline
