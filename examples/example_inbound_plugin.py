# ABOUTME: Example inbound plugin — accepts JSON pushed over HTTP and returns location dicts.
# ABOUTME: Template for third-party HTTP-push inbound plugins.

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

from trakbridge_sdk import BaseInboundPlugin, PluginConfigField

logger = logging.getLogger(__name__)


class ExampleInboundPlugin(BaseInboundPlugin):
    """Parses a pushed JSON payload of the form:

        {"positions": [{"id": "dev-1", "callsign": "ALPHA",
                        "lat": -35.28, "lon": 149.13,
                        "time": "2026-01-01T00:00:00Z"}]}

    Authentication uses the base-class Bearer-token check
    (validate_inbound_request); override it for HMAC or other schemes.
    """

    @property
    def plugin_name(self) -> str:
        return "example_inbound"

    @property
    def plugin_metadata(self) -> Dict[str, Any]:
        return {
            "display_name": "Example Inbound",
            "description": "Template inbound plugin for the TrakBridge SDK",
            "icon": "fa-arrow-right-to-bracket",
            "category": "inbound",
            "accepted_content_types": ["application/json"],
            "config_fields": [
                PluginConfigField(
                    name="api_key",
                    label="API Key",
                    field_type="password",
                    required=True,
                    sensitive=True,
                    help_text="Devices must send this as a Bearer token",
                ),
            ],
        }

    def transform_payload(
        self, raw_body: bytes, content_type: str, headers: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON payload: {e}") from e

        positions = payload.get("positions")
        if not positions:
            raise ValueError("Payload contains no positions")

        locations = []
        for pos in positions:
            try:
                locations.append(
                    {
                        "uid": str(pos["id"]),
                        "name": pos.get("callsign", str(pos["id"])),
                        "lat": float(pos["lat"]),
                        "lon": float(pos["lon"]),
                        "timestamp": datetime.fromisoformat(
                            pos["time"].replace("Z", "+00:00")
                        ).astimezone(timezone.utc),
                    }
                )
            except (KeyError, TypeError, ValueError) as e:
                logger.warning(f"[{self.plugin_name}] Skipping bad position: {e}")

        if not locations:
            raise ValueError("Payload contained no valid positions")
        return locations
