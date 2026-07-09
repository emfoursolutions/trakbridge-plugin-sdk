# TrakBridge Plugin Contract

This document defines what TrakBridge expects from a plugin and what a plugin
may rely on from the host application.

## Plugin types

| Base class | Purpose | Required overrides |
| --- | --- | --- |
| `BaseGPSPlugin` | Poll an external source for positions | `plugin_name`, `plugin_metadata`, `fetch_locations()` |
| `BaseOutputPlugin` | Handle CoT events received from a TAK server | `plugin_name`, `plugin_metadata`, `handle_cot_message()` |
| `BaseInboundPlugin` | Accept data pushed to TrakBridge (HTTP push) or dial out (active connect) | `plugin_name`, `plugin_metadata`, and either `transform_payload()` (HTTP push) or `start()`/`cleanup()` (active connect) |

## `plugin_metadata` shape

Every plugin must return a metadata dict:

```python
{
    "display_name": str,          # human-readable name
    "description": str,
    "icon": str,                  # FontAwesome class, e.g. "fa-location-dot"
    "category": str,              # "tracker", "output", "inbound", ...
    "config_fields": [PluginConfigField, ...],   # or dicts with the same keys
    # optional:
    "custom_components": [PluginCustomComponent, ...],
    "help_sections": [...],
    "min_poll_interval": int,                    # GPS plugins, seconds
    "accepted_content_types": ["application/json", ...],  # inbound plugins
}
```

Fields marked `sensitive=True` are encrypted at rest by the host and decrypted
on demand — see Encryption below.

## Location dictionaries

`fetch_locations()` and `transform_payload()` return lists of dicts:

| Key | Type | Required | Notes |
| --- | --- | --- | --- |
| `name` | str | yes | Device/callsign name |
| `lat` / `lon` | float | yes | WGS-84 decimal degrees |
| `uid` | str | inbound: yes | Unique device identifier |
| `timestamp` | datetime (UTC) | recommended | Defaults to now |
| `speed` / `course` / `altitude` | float | no | m/s, degrees, meters |
| `description` | str | no | |
| `additional_data` | dict | no | Team/callsign metadata etc. |
| `cot_type` | str | no | Per-point CoT type override |

A GPS plugin may signal a fetch error by returning `[{"_error": "401"}]` (HTTP
status or a named error code); `test_connection()` maps these to user-facing
messages.

## Lifecycle

1. The host instantiates your plugin with its config dict: `MyPlugin(config)`.
2. **`self.stream`**: inside a running TrakBridge stream, the host assigns the
   stream model to `plugin.stream` after instantiation (along with
   `plugin._in_production_context = True` for GPS plugins). Outside a stream
   (tests, `test_connection`) it stays `None`. Use
   `get_stream_config_value(key, default)` to read config with stream-level
   values taking precedence.
3. GPS plugins are polled via `fetch_locations_with_protection()`, which wraps
   `fetch_locations()` in the host's circuit breaker when one is configured.
4. Inbound HTTP-push requests are authenticated with
   `validate_inbound_request(headers)` (default: Bearer token compared against
   the `api_key` config field using a constant-time comparison) before
   `transform_payload()` is called.
5. Active-connect inbound plugins get `start()` on stream start and
   `cleanup()` on stream stop.

## Encryption of sensitive config

- Declare secrets with `PluginConfigField(..., sensitive=True)`.
- The host stores those fields encrypted. Read them with
  `self.get_decrypted_config()` — never read `self.config` directly for
  sensitive values.
- `PluginConfigMixin.encrypt_config_for_storage(plugin_type, config)` /
  `decrypt_config_from_storage(plugin_type, config)` are used by the host when
  persisting config.

## Runtime providers (`trakbridge_sdk.configure`)

The SDK does not implement encryption, circuit breaking, or CoT delivery — the
host application injects those at startup:

```python
trakbridge_sdk.configure(
    encryption=...,        # zero-arg factory -> ConfigEncryptor
    plugin_metadata=...,   # (plugin_type) -> metadata dict or None
    circuit_breaker=...,   # (plugin_name, health_check) -> breaker or None
    cot_service=...,       # zero-arg -> CoT service
)
```

Inside TrakBridge this is already wired — plugins never call `configure()`.
In your own unit tests, register fakes:

```python
import trakbridge_sdk

class FakeEncryptor:
    def encrypt_value(self, v): ...
    def decrypt_value(self, v): ...
    def encrypt_config(self, config, sensitive_fields): ...
    def decrypt_config(self, config, sensitive_fields): ...

trakbridge_sdk.configure(encryption=FakeEncryptor)
```

Unset providers fail as follows: encryption and plugin metadata raise
`RuntimeError` (failing loudly beats silently skipping encryption); the
circuit breaker falls back to direct calls; the CoT service raises
`RuntimeError` (only meaningful inside a host).

`trakbridge_sdk.CircuitOpenError` is raised by host circuit breakers when the
circuit is open; `fetch_locations_with_protection()` catches it and returns an
empty list.

## Security expectations

- Parse untrusted XML with `defusedxml`, never stdlib parsers.
- Validate all external input in `transform_payload()`; raise `ValueError` on
  bad payloads.
- Never log decrypted secrets.
