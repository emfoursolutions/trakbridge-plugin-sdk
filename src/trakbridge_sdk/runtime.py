# ABOUTME: Runtime provider registry — the host application injects its services here.
# ABOUTME: SDK base classes look providers up lazily; documented fallbacks apply when unset.

from typing import Any, Callable, Dict, List, Optional, Protocol


class ConfigEncryptor(Protocol):
    """Contract for the encryption service the host application provides."""

    def encrypt_value(self, value: str) -> str: ...

    def decrypt_value(self, encrypted_value: str) -> str: ...

    def encrypt_config(
        self, config: Dict[str, Any], sensitive_fields: List[str]
    ) -> Dict[str, Any]: ...

    def decrypt_config(
        self, config: Dict[str, Any], sensitive_fields: List[str]
    ) -> Dict[str, Any]: ...


class CircuitOpenError(Exception):
    """Raised by a host-provided circuit breaker when the circuit is open."""


class _Runtime:
    """Module-level provider slots, written once by the host at startup."""

    def __init__(self) -> None:
        self.encryption_factory: Optional[Callable[[], ConfigEncryptor]] = None
        self.plugin_metadata_lookup: Optional[
            Callable[[str], Optional[Dict[str, Any]]]
        ] = None
        self.circuit_breaker_factory: Optional[Callable[[str, Any], Any]] = None
        self.cot_service_lookup: Optional[Callable[[], Any]] = None


_runtime = _Runtime()


def configure(
    *,
    encryption: Optional[Callable[[], ConfigEncryptor]] = None,
    plugin_metadata: Optional[Callable[[str], Optional[Dict[str, Any]]]] = None,
    circuit_breaker: Optional[Callable[[str, Any], Any]] = None,
    cot_service: Optional[Callable[[], Any]] = None,
) -> None:
    """Register host-application providers. Call once at startup.

    Each argument is a callable; passing None leaves the existing slot unchanged.

    - encryption: zero-arg factory returning a ConfigEncryptor
    - plugin_metadata: (plugin_type) -> metadata dict or None
    - circuit_breaker: (plugin_name, health_check) -> breaker with async call(), or None
    - cot_service: zero-arg lookup returning the host CoT service
    """
    if encryption is not None:
        _runtime.encryption_factory = encryption
    if plugin_metadata is not None:
        _runtime.plugin_metadata_lookup = plugin_metadata
    if circuit_breaker is not None:
        _runtime.circuit_breaker_factory = circuit_breaker
    if cot_service is not None:
        _runtime.cot_service_lookup = cot_service


def reset() -> None:
    """Clear all provider slots. Intended for tests."""
    _runtime.encryption_factory = None
    _runtime.plugin_metadata_lookup = None
    _runtime.circuit_breaker_factory = None
    _runtime.cot_service_lookup = None


def get_encryption() -> ConfigEncryptor:
    """Return a ConfigEncryptor from the host-provided factory.

    Raises RuntimeError when unset: silently skipping encryption of sensitive
    config would be a security failure mode, so this fails loudly.
    """
    if _runtime.encryption_factory is None:
        raise RuntimeError(
            "No encryption provider configured. The host application must call "
            "trakbridge_sdk.configure(encryption=...) before plugins handle "
            "sensitive configuration."
        )
    return _runtime.encryption_factory()


def get_plugin_metadata(plugin_type: str) -> Optional[Dict[str, Any]]:
    """Look up plugin metadata (config fields, sensitive flags) via the host.

    Raises RuntimeError when unset: metadata identifies which fields are
    sensitive, so a silent None would skip encrypting credentials.
    """
    if _runtime.plugin_metadata_lookup is None:
        raise RuntimeError(
            "No plugin metadata provider configured. The host application must "
            "call trakbridge_sdk.configure(plugin_metadata=...) before plugin "
            "config encryption is used."
        )
    return _runtime.plugin_metadata_lookup(plugin_type)


def get_circuit_breaker(plugin_name: str, health_check: Any) -> Any:
    """Return a circuit breaker for the plugin, or None when unconfigured.

    None is a supported fallback: base classes call the wrapped coroutine
    directly when no breaker is available.
    """
    if _runtime.circuit_breaker_factory is None:
        return None
    return _runtime.circuit_breaker_factory(plugin_name, health_check)


def get_cot_service() -> Any:
    """Return the host CoT service used to create and enqueue CoT events."""
    if _runtime.cot_service_lookup is None:
        raise RuntimeError(
            "No CoT service provider configured. The host application must call "
            "trakbridge_sdk.configure(cot_service=...) before plugins enqueue "
            "CoT events."
        )
    return _runtime.cot_service_lookup()
