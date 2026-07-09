# ABOUTME: Tests proving the example plugins work against the SDK with fake providers only.
# ABOUTME: Guards the "external plugin imports nothing but trakbridge_sdk" contract.

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

EXAMPLES_DIR = str(Path(__file__).parent.parent / "examples")
if EXAMPLES_DIR not in sys.path:
    sys.path.insert(0, EXAMPLES_DIR)

from example_inbound_plugin import ExampleInboundPlugin  # noqa: E402
from example_output_plugin import ExampleOutputPlugin  # noqa: E402
from example_tracker_plugin import ExampleTrackerPlugin  # noqa: E402


class TestExampleTracker:
    def test_instantiates_with_fake_encryptor_only(self, fake_encryptor):
        plugin = ExampleTrackerPlugin(
            {"api_url": "https://api.example.com/v1/devices", "api_key": "enc:k"}
        )
        assert plugin.plugin_name == "example_tracker"
        assert plugin.validate_config() is True

    def test_sensitive_fields_declared(self, fake_encryptor):
        plugin = ExampleTrackerPlugin({"api_url": "https://x", "api_key": "enc:k"})
        assert plugin.get_sensitive_fields() == ["api_key"]


class TestExampleOutput:
    async def test_logs_matching_events(self, fake_encryptor, caplog):
        plugin = ExampleOutputPlugin({"event_type_filter": "a-f"})
        cot = b'<event uid="unit-1" type="a-f-G-U-C"><point lat="1" lon="2"/></event>'
        with caplog.at_level("INFO"):
            await plugin.handle_cot_message(cot, tak_server_id=3)
        assert "unit-1" in caplog.text

    async def test_filters_non_matching_events(self, fake_encryptor, caplog):
        plugin = ExampleOutputPlugin({"event_type_filter": "a-f"})
        cot = b'<event uid="hostile-1" type="a-h-G"><point lat="1" lon="2"/></event>'
        with caplog.at_level("INFO"):
            await plugin.handle_cot_message(cot, tak_server_id=3)
        assert "hostile-1" not in caplog.text

    async def test_bad_xml_is_handled(self, fake_encryptor):
        plugin = ExampleOutputPlugin({})
        await plugin.handle_cot_message(b"not xml", tak_server_id=1)


class TestExampleInbound:
    def test_transform_payload_parses_positions(self, fake_encryptor):
        plugin = ExampleInboundPlugin({"api_key": "enc:secret"})
        body = json.dumps(
            {
                "positions": [
                    {
                        "id": "dev-1",
                        "callsign": "ALPHA",
                        "lat": -35.28,
                        "lon": 149.13,
                        "time": "2026-01-01T00:00:00Z",
                    }
                ]
            }
        ).encode()
        locations = plugin.transform_payload(body, "application/json", {})
        assert locations == [
            {
                "uid": "dev-1",
                "name": "ALPHA",
                "lat": -35.28,
                "lon": 149.13,
                "timestamp": datetime(2026, 1, 1, tzinfo=timezone.utc),
            }
        ]

    def test_invalid_json_raises_value_error(self, fake_encryptor):
        plugin = ExampleInboundPlugin({"api_key": "enc:secret"})
        with pytest.raises(ValueError):
            plugin.transform_payload(b"nope", "application/json", {})

    def test_bearer_auth_uses_decrypted_key(self, fake_encryptor):
        plugin = ExampleInboundPlugin({"api_key": "enc:secret"})
        ok, _ = plugin.validate_inbound_request({"Authorization": "Bearer secret"})
        assert ok is True
