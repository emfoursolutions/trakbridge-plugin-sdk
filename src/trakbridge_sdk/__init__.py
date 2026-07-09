# ABOUTME: Public API of the TrakBridge plugin SDK.
# ABOUTME: Re-exports plugin base classes and the runtime provider registry.

__version__ = "1.0.0"

from trakbridge_sdk import runtime
from trakbridge_sdk.runtime import CircuitOpenError, ConfigEncryptor, configure
from trakbridge_sdk.base import (
    BaseGPSPlugin,
    BaseInboundPlugin,
    BaseOutputPlugin,
    CallsignMappable,
    FieldMetadata,
    PluginConfigField,
    PluginConfigMixin,
    PluginCustomComponent,
)

__all__ = [
    "BaseGPSPlugin",
    "BaseInboundPlugin",
    "BaseOutputPlugin",
    "CallsignMappable",
    "CircuitOpenError",
    "ConfigEncryptor",
    "configure",
    "FieldMetadata",
    "PluginConfigField",
    "PluginConfigMixin",
    "PluginCustomComponent",
    "runtime",
]
