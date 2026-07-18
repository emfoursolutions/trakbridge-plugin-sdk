# TrakBridge Plugin SDK v1.1.0

First public release of the TrakBridge plugin SDK. This package provides the base classes, configuration field system, and runtime provider registry needed to build plugins for TrakBridge — no host application code required.

## Highlights

- Three plugin base classes covering the full ingest → transform → deliver pipeline
- Declarative config field system with automatic UI generation on the host
- Runtime provider registry decoupling plugins from host internals (encryption, circuit breakers, CoT services)
- Lifecycle hooks on all plugin types for managing persistent resources and background tasks
- Fully async plugin surface built on `asyncio` and `aiohttp`

## Plugin Base Classes

- **`BaseGPSPlugin`** — poll-based tracker plugins (fetch locations on a schedule from external APIs). Includes optional callsign mapping via `CallsignMappable`.
- **`BaseInboundPlugin`** — push and active-connect inbound plugins. Supports HTTP push (`transform_payload()`) and active connections (MQTT, WebSocket) via `start()` / `cleanup()` lifecycle hooks.
- **`BaseOutputPlugin`** — CoT message consumers (forwarders, archivers, integrations like Slack). Handles messages via `handle_cot_message()`.

## Configuration System

- **`PluginConfigField`** — declarative field definitions (text, password, select, checkbox, etc.) that the host renders into config UIs automatically.
- **`PluginCustomComponent`** — hook for shipping plugin-specific UI components alongside standard fields.
- **`PluginConfigMixin`** — shared config validation, encryption of sensitive fields, and metadata access, mixed into every base class.
- **`FieldMetadata`** — structured metadata (help text, validation rules, dependencies) attached to config fields.

## Runtime Provider Registry

The `runtime` module lets host applications inject their implementations of shared services so plugins stay decoupled:

- `runtime.configure(...)` — host wires in encryption, metadata lookup, circuit breakers, and CoT services at startup.
- `runtime.get_encryption()` — access the host's `ConfigEncryptor` for sensitive config fields.
- `runtime.get_plugin_metadata(plugin_type)` — look up plugin metadata by type.
- `runtime.get_circuit_breaker(plugin_name, health_check)` — obtain a host-managed circuit breaker (raises `CircuitOpenError` when tripped).
- `runtime.get_cot_service()` — access the host's CoT generation service.
- `runtime.reset()` — clear the registry (primarily for tests).

## New in v1.1.0

- **Lifecycle hooks on `BaseOutputPlugin`** — added non-abstract async `start()` and `cleanup()` methods, mirroring `BaseInboundPlugin`. Enables output plugins to open persistent resources (DB connections, sockets), run one-time setup, and launch background tasks (batching / flush loops). Both default to no-ops, so existing output plugins continue to work without changes. `start()` must be idempotent (host may call across reconnects); `cleanup()` must not raise so shutdown always completes.

## Examples

The `examples/` directory ships three reference plugins covering each base class:

- `example_tracker_plugin.py` — polling GPS tracker
- `example_inbound_plugin.py` — inbound data receiver
- `example_output_plugin.py` — CoT output handler (uses `defusedxml` for safe XML parsing)

## Documentation

- `docs/plugin_contract.md` — the full plugin contract, lifecycle, and host expectations.

## Requirements

- Python **3.12+**
- `aiohttp >= 3.10.0`

Optional dev extras (`pip install trakbridge-plugin-sdk[dev]`): `pytest`, `pytest-asyncio`, `defusedxml`.

## Installation

```bash
pip install trakbridge-plugin-sdk==1.1.0
```

## License

Apache 2.0
