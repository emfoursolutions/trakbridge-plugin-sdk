# ABOUTME: Example GPS tracker plugin — polls a JSON API and returns location dicts.
# ABOUTME: Template for third-party tracker plugins; imports only trakbridge_sdk and stdlib/aiohttp.

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

import aiohttp

from trakbridge_sdk import BaseGPSPlugin, PluginConfigField

logger = logging.getLogger(__name__)


class ExampleTrackerPlugin(BaseGPSPlugin):
    """Fetches device positions from a fictional REST API.

    Expected API response:
        {"devices": [{"id": "dev-1", "name": "Unit 1",
                      "latitude": -35.28, "longitude": 149.13,
                      "updated_at": "2026-01-01T00:00:00Z"}]}
    """

    @property
    def plugin_name(self) -> str:
        return "example_tracker"

    @property
    def plugin_metadata(self) -> Dict[str, Any]:
        return {
            "display_name": "Example Tracker",
            "description": "Template tracker plugin for the TrakBridge SDK",
            "icon": "fa-location-dot",
            "category": "tracker",
            "config_fields": [
                PluginConfigField(
                    name="api_url",
                    label="API URL",
                    field_type="url",
                    required=True,
                    placeholder="https://api.example.com/v1/devices",
                ),
                PluginConfigField(
                    name="api_key",
                    label="API Key",
                    field_type="password",
                    required=True,
                    sensitive=True,
                ),
            ],
        }

    async def fetch_locations(
        self, session: aiohttp.ClientSession
    ) -> List[Dict[str, Any]]:
        config = self.get_decrypted_config()
        headers = {"Authorization": f"Bearer {config['api_key']}"}

        async with session.get(config["api_url"], headers=headers) as response:
            if response.status == 401:
                return [{"_error": "401"}]
            if response.status != 200:
                return [{"_error": str(response.status)}]
            payload = await response.json()

        locations = []
        for device in payload.get("devices", []):
            locations.append(
                {
                    "name": device["name"],
                    "uid": device["id"],
                    "lat": float(device["latitude"]),
                    "lon": float(device["longitude"]),
                    "timestamp": datetime.fromisoformat(
                        device["updated_at"].replace("Z", "+00:00")
                    ).astimezone(timezone.utc),
                    "description": "",
                    "additional_data": {},
                }
            )
        return locations
