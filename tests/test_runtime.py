# ABOUTME: Tests for the runtime provider registry (trakbridge_sdk.runtime).
# ABOUTME: Covers configure(), lazy getters, unset-provider fallbacks, and reset().

import pytest

from trakbridge_sdk import runtime


@pytest.fixture(autouse=True)
def clean_registry():
    runtime.reset()
    yield
    runtime.reset()


class FakeEncryptor:
    def encrypt_value(self, value):
        return f"enc:{value}"

    def decrypt_value(self, encrypted_value):
        return encrypted_value.removeprefix("enc:")

    def encrypt_config(self, config, sensitive_fields):
        return {
            k: (f"enc:{v}" if k in sensitive_fields else v) for k, v in config.items()
        }

    def decrypt_config(self, config, sensitive_fields):
        return {
            k: (str(v).removeprefix("enc:") if k in sensitive_fields else v)
            for k, v in config.items()
        }


class TestEncryptionProvider:
    def test_unset_raises_runtime_error_with_configure_hint(self):
        with pytest.raises(RuntimeError, match="configure"):
            runtime.get_encryption()

    def test_configured_factory_result_is_returned(self):
        fake = FakeEncryptor()
        runtime.configure(encryption=lambda: fake)
        assert runtime.get_encryption() is fake

    def test_factory_is_called_per_get(self):
        calls = []
        runtime.configure(encryption=lambda: calls.append(1) or FakeEncryptor())
        runtime.get_encryption()
        runtime.get_encryption()
        assert len(calls) == 2


class TestPluginMetadataProvider:
    def test_unset_raises_runtime_error_with_configure_hint(self):
        with pytest.raises(RuntimeError, match="configure"):
            runtime.get_plugin_metadata("garmin")

    def test_configured_lookup_receives_plugin_type(self):
        runtime.configure(plugin_metadata=lambda pt: {"plugin_type": pt})
        assert runtime.get_plugin_metadata("garmin") == {"plugin_type": "garmin"}


class TestCircuitBreakerProvider:
    def test_unset_returns_none(self):
        assert runtime.get_circuit_breaker("garmin", lambda: True) is None

    def test_configured_factory_receives_name_and_health_check(self):
        received = {}

        def factory(plugin_name, health_check):
            received["name"] = plugin_name
            received["health_check"] = health_check
            return "breaker"

        health = object()
        runtime.configure(circuit_breaker=factory)
        assert runtime.get_circuit_breaker("garmin", health) == "breaker"
        assert received == {"name": "garmin", "health_check": health}


class TestCotServiceProvider:
    def test_unset_raises_runtime_error_with_configure_hint(self):
        with pytest.raises(RuntimeError, match="configure"):
            runtime.get_cot_service()

    def test_configured_lookup_result_is_returned(self):
        service = object()
        runtime.configure(cot_service=lambda: service)
        assert runtime.get_cot_service() is service


class TestConfigure:
    def test_partial_configure_preserves_other_slots(self):
        fake = FakeEncryptor()
        runtime.configure(encryption=lambda: fake)
        runtime.configure(cot_service=lambda: "cot")
        assert runtime.get_encryption() is fake
        assert runtime.get_cot_service() == "cot"

    def test_reconfigure_replaces_slot(self):
        runtime.configure(cot_service=lambda: "first")
        runtime.configure(cot_service=lambda: "second")
        assert runtime.get_cot_service() == "second"

    def test_reset_clears_all_slots(self):
        runtime.configure(
            encryption=FakeEncryptor,
            plugin_metadata=lambda pt: {},
            circuit_breaker=lambda name, hc: "breaker",
            cot_service=lambda: "cot",
        )
        runtime.reset()
        with pytest.raises(RuntimeError):
            runtime.get_encryption()
        with pytest.raises(RuntimeError):
            runtime.get_plugin_metadata("x")
        with pytest.raises(RuntimeError):
            runtime.get_cot_service()
        assert runtime.get_circuit_breaker("x", lambda: True) is None


class TestCircuitOpenError:
    def test_is_an_exception(self):
        assert issubclass(runtime.CircuitOpenError, Exception)

    def test_importable_from_package_root(self):
        import trakbridge_sdk

        assert trakbridge_sdk.CircuitOpenError is runtime.CircuitOpenError

    def test_configure_importable_from_package_root(self):
        import trakbridge_sdk

        assert trakbridge_sdk.configure is runtime.configure
