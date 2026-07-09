# ABOUTME: Tests for the SDK base classes (trakbridge_sdk.base).
# ABOUTME: Exercises config/encryption via fake providers, callsign mapping, circuit breaker, and inbound auth.

import pytest

from trakbridge_sdk import (
    BaseGPSPlugin,
    BaseInboundPlugin,
    BaseOutputPlugin,
    CallsignMappable,
    CircuitOpenError,
    FieldMetadata,
    PluginConfigField,
    PluginConfigMixin,
    PluginCustomComponent,
    runtime,
)


TRACKER_METADATA = {
    "display_name": "Test Tracker",
    "config_fields": [
        PluginConfigField(name="url", label="URL", field_type="url", required=True),
        PluginConfigField(name="password", label="Password", sensitive=True),
        PluginConfigField(name="interval", label="Interval", field_type="number", min_value=10, max_value=300),
    ],
}


class TrackerPlugin(BaseGPSPlugin):
    @property
    def plugin_name(self):
        return "test_tracker"

    @property
    def plugin_metadata(self):
        return TRACKER_METADATA

    async def fetch_locations(self, session):
        return [{"name": "unit1", "lat": 1.0, "lon": 2.0}]


class OutputPlugin(BaseOutputPlugin):
    @property
    def plugin_name(self):
        return "test_output"

    @property
    def plugin_metadata(self):
        return {"display_name": "Test Output", "config_fields": []}

    async def handle_cot_message(self, cot_xml, tak_server_id):
        pass


class InboundPlugin(BaseInboundPlugin):
    @property
    def plugin_name(self):
        return "test_inbound"

    @property
    def plugin_metadata(self):
        return {"display_name": "Test Inbound", "config_fields": []}


class TestPluginConfigField:
    def test_to_dict_includes_core_keys(self):
        field = PluginConfigField(name="api_key", label="API Key", sensitive=True)
        d = field.to_dict()
        assert d["name"] == "api_key"
        assert d["sensitive"] is True
        assert "depends_on" not in d

    def test_to_dict_includes_optional_keys_when_set(self):
        field = PluginConfigField(
            name="x", label="X", depends_on={"y": 1}, group="g", row_group="r"
        )
        d = field.to_dict()
        assert d["depends_on"] == {"y": 1}
        assert d["group"] == "g"
        assert d["row_group"] == "r"


class TestPluginCustomComponent:
    def test_config_defaults_to_empty_dict(self):
        comp = PluginCustomComponent(
            type="geofence", field_name="gf", title="Geofence", icon="fa-map"
        )
        assert comp.config == {}
        assert comp.to_dict()["type"] == "geofence"


class TestPluginConfigMixin:
    def test_init_without_encryption_provider_raises(self):
        with pytest.raises(RuntimeError, match="configure"):
            TrackerPlugin({"url": "https://example.com"})

    def test_get_config_fields_converts_dicts(self, fake_encryptor):
        class DictMetadataPlugin(TrackerPlugin):
            @property
            def plugin_metadata(self):
                return {"config_fields": [{"name": "token", "label": "Token", "sensitive": True}]}

        plugin = DictMetadataPlugin({})
        fields = plugin.get_config_fields()
        assert len(fields) == 1
        assert isinstance(fields[0], PluginConfigField)
        assert plugin.get_sensitive_fields() == ["token"]

    def test_get_decrypted_config_decrypts_sensitive_fields(self, fake_encryptor):
        plugin = TrackerPlugin({"url": "https://example.com", "password": "enc:hunter2"})
        assert plugin.get_decrypted_config()["password"] == "hunter2"

    def test_get_decrypted_config_keeps_value_on_decrypt_failure(self, fake_encryptor):
        fake_encryptor.decrypt_value = lambda v: (_ for _ in ()).throw(ValueError("bad"))
        plugin = TrackerPlugin({"password": "enc:x"})
        assert plugin.get_decrypted_config()["password"] == "enc:x"

    def test_encrypt_config_for_storage_uses_metadata_provider(self, fake_encryptor):
        runtime.configure(plugin_metadata=lambda pt: TRACKER_METADATA)
        result = PluginConfigMixin.encrypt_config_for_storage(
            "test_tracker", {"password": "hunter2", "url": "https://example.com"}
        )
        assert result["password"] == "enc:hunter2"
        assert result["url"] == "https://example.com"

    def test_decrypt_config_from_storage_uses_metadata_provider(self, fake_encryptor):
        runtime.configure(plugin_metadata=lambda pt: TRACKER_METADATA)
        result = PluginConfigMixin.decrypt_config_from_storage(
            "test_tracker", {"password": "enc:hunter2"}
        )
        assert result["password"] == "hunter2"

    def test_storage_helpers_return_config_when_metadata_missing(self, fake_encryptor):
        runtime.configure(plugin_metadata=lambda pt: None)
        config = {"password": "hunter2"}
        assert PluginConfigMixin.encrypt_config_for_storage("nope", config) == config

    def test_validate_config_missing_required_field(self, fake_encryptor):
        plugin = TrackerPlugin({})
        assert plugin.validate_config() is False

    def test_validate_config_rejects_bad_url_scheme(self, fake_encryptor):
        plugin = TrackerPlugin({"url": "ftp://example.com"})
        assert plugin.validate_config() is False

    def test_validate_config_enforces_number_bounds(self, fake_encryptor):
        plugin = TrackerPlugin({"url": "https://example.com", "interval": 5})
        assert plugin.validate_config() is False
        plugin = TrackerPlugin({"url": "https://example.com", "interval": 60})
        assert plugin.validate_config() is True


class TestCallsignMapping:
    def test_plugin_without_interface_reports_unsupported(self, fake_encryptor):
        plugin = TrackerPlugin({})
        assert plugin.supports_callsign_mapping() is False
        assert plugin.get_callsign_fields() == []
        assert plugin.apply_callsign_mappings([], "imei", {"a": "b"}) is False

    def test_plugin_with_interface_applies_mapping(self, fake_encryptor):
        class MappableTracker(TrackerPlugin, CallsignMappable):
            def get_available_fields(self):
                return [FieldMetadata(name="imei", display_name="IMEI", type="string")]

            def apply_callsign_mapping(self, tracker_data, field_name, callsign_map):
                for row in tracker_data:
                    if row.get(field_name) in callsign_map:
                        row["name"] = callsign_map[row[field_name]]

        plugin = MappableTracker({})
        assert plugin.supports_callsign_mapping() is True
        data = [{"imei": "123", "name": "old"}]
        assert plugin.apply_callsign_mappings(data, "imei", {"123": "ALPHA"}) is True
        assert data[0]["name"] == "ALPHA"


class TestCircuitBreakerIntegration:
    async def test_no_breaker_falls_back_to_direct_call(self, fake_encryptor):
        plugin = TrackerPlugin({})
        locations = await plugin.fetch_locations_with_protection(session=None)
        assert locations == [{"name": "unit1", "lat": 1.0, "lon": 2.0}]

    async def test_open_circuit_returns_empty_list(self, fake_encryptor):
        class OpenBreaker:
            async def call(self, func, *args, **kwargs):
                raise CircuitOpenError("open")

        runtime.configure(circuit_breaker=lambda name, hc: OpenBreaker())
        plugin = TrackerPlugin({})
        assert await plugin.fetch_locations_with_protection(session=None) == []

    async def test_closed_circuit_passes_through(self, fake_encryptor):
        class PassBreaker:
            async def call(self, func, *args, **kwargs):
                return await func(*args, **kwargs)

        runtime.configure(circuit_breaker=lambda name, hc: PassBreaker())
        plugin = TrackerPlugin({})
        locations = await plugin.fetch_locations_with_protection(session=None)
        assert len(locations) == 1

    async def test_other_exceptions_propagate(self, fake_encryptor):
        class FailBreaker:
            async def call(self, func, *args, **kwargs):
                raise ValueError("boom")

        runtime.configure(circuit_breaker=lambda name, hc: FailBreaker())
        plugin = TrackerPlugin({})
        with pytest.raises(ValueError):
            await plugin.fetch_locations_with_protection(session=None)


class FakeCotService:
    def __init__(self):
        self.workers = []
        self.enqueued = []

    async def ensure_worker_running(self, tak_server_id):
        self.workers.append(tak_server_id)

    async def create_cot_events(self, locations, cot_type, stale_time):
        return [f"event:{loc['name']}:{cot_type}:{stale_time}" for loc in locations]

    async def enqueue_event(self, event, tak_server_id):
        self.enqueued.append((event, tak_server_id))


class FakeStream:
    def __init__(self, **kwargs):
        self.id = kwargs.pop("id", 1)
        for k, v in kwargs.items():
            setattr(self, k, v)


class TestProcessAndEnqueue:
    async def test_events_enqueued_via_cot_provider(self, fake_encryptor):
        cot = FakeCotService()
        runtime.configure(cot_service=lambda: cot)
        plugin = TrackerPlugin({})
        stream = FakeStream(tak_server_id=7, cot_type="a-f-G", cot_stale_time=120)
        await plugin.process_and_enqueue_locations(
            [{"name": "unit1", "lat": 1.0, "lon": 2.0}], stream
        )
        assert cot.workers == [7]
        assert cot.enqueued == [("event:unit1:a-f-G:120", 7)]

    async def test_no_locations_is_a_noop(self, fake_encryptor):
        plugin = TrackerPlugin({})
        await plugin.process_and_enqueue_locations([], stream=None)  # no provider needed


class TestStreamConfigValue:
    def test_stream_value_wins_over_plugin_config(self, fake_encryptor):
        plugin = TrackerPlugin({"cot_type": "from-config"})
        plugin.stream = FakeStream(cot_type="from-stream")
        assert plugin.get_stream_config_value("cot_type") == "from-stream"

    def test_falls_back_to_plugin_config_then_default(self, fake_encryptor):
        plugin = TrackerPlugin({"cot_type": "from-config"})
        assert plugin.get_stream_config_value("cot_type") == "from-config"
        assert plugin.get_stream_config_value("missing", "dflt") == "dflt"


class TestTestConnection:
    async def test_success_reports_devices(self, fake_encryptor):
        plugin = TrackerPlugin({})
        result = await plugin.test_connection()
        assert result["success"] is True
        assert result["device_count"] == 1
        assert result["devices"] == ["unit1"]

    async def test_empty_locations_reported_as_failure(self, fake_encryptor):
        class EmptyTracker(TrackerPlugin):
            async def fetch_locations(self, session):
                return []

        result = await EmptyTracker({}).test_connection()
        assert result["success"] is False

    async def test_error_indicator_maps_to_message(self, fake_encryptor):
        class AuthFailTracker(TrackerPlugin):
            async def fetch_locations(self, session):
                return [{"_error": "401"}]

        result = await AuthFailTracker({}).test_connection()
        assert result["success"] is False
        assert result["error"] == "Invalid Credentials"


class TestBaseOutputPlugin:
    def test_init_sets_config_and_encryption(self, fake_encryptor):
        plugin = OutputPlugin({"webhook": "x"})
        assert plugin.config == {"webhook": "x"}
        assert plugin.encryption_service is fake_encryptor
        assert plugin.stream is None


class TestBaseInboundPlugin:
    def test_transform_payload_default_raises(self, fake_encryptor):
        with pytest.raises(NotImplementedError):
            InboundPlugin({}).transform_payload(b"{}", "application/json", {})

    async def test_lifecycle_hooks_are_noops(self, fake_encryptor):
        plugin = InboundPlugin({})
        await plugin.start()
        await plugin.cleanup()

    def test_accepted_content_types_default(self, fake_encryptor):
        assert InboundPlugin({}).get_accepted_content_types() == ["application/json"]

    def test_validate_rejects_missing_api_key_config(self, fake_encryptor):
        ok, err = InboundPlugin({}).validate_inbound_request({})
        assert ok is False
        assert "API key" in err

    def test_validate_rejects_missing_bearer_header(self, fake_encryptor):
        plugin = InboundPlugin({"api_key": "secret"})
        ok, err = plugin.validate_inbound_request({})
        assert ok is False

    def test_validate_rejects_wrong_key(self, fake_encryptor):
        plugin = InboundPlugin({"api_key": "secret"})
        ok, _ = plugin.validate_inbound_request({"Authorization": "Bearer wrong"})
        assert ok is False

    def test_validate_accepts_correct_key(self, fake_encryptor):
        plugin = InboundPlugin({"api_key": "secret"})
        ok, err = plugin.validate_inbound_request({"Authorization": "Bearer secret"})
        assert ok is True
        assert err is None

    def test_auth_mode_none_allows_with_warning(self, fake_encryptor, caplog):
        plugin = InboundPlugin({"auth_mode": "none"})
        ok, err = plugin.validate_inbound_request({})
        assert ok is True
