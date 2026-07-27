"""Storage boundaries shared by fixture replay and future live execution."""

from __future__ import annotations

from typing import Any, Protocol


class AssetReceiptAdapter(Protocol):
    """Read an asset and persist and retrieve its decision receipt."""

    def read_asset(self, urn: str) -> dict[str, Any]:
        """Read metadata for one asset by URN."""

    def write_receipt(self, urn: str, receipt: dict[str, Any]) -> None:
        """Persist a receipt summary on the asset."""

    def read_receipt(self, urn: str) -> dict[str, Any]:
        """Read the persisted receipt directly from the asset."""
