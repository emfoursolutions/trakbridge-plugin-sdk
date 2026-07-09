# ABOUTME: Example output plugin — receives CoT XML from a TAK server and logs event summaries.
# ABOUTME: Template for third-party output plugins (webhooks, chat bridges, archival, etc.).

import logging
from typing import Any, Dict

# CoT XML arrives from external systems — always parse with defusedxml to
# guard against XXE and entity-expansion attacks (pip install defusedxml).
from defusedxml import ElementTree as ET

from trakbridge_sdk import BaseOutputPlugin, PluginConfigField

logger = logging.getLogger(__name__)


class ExampleOutputPlugin(BaseOutputPlugin):
    """Logs a one-line summary of each received CoT event.

    Real plugins would forward events somewhere (Slack, a webhook, a database).
    """

    @property
    def plugin_name(self) -> str:
        return "example_output"

    @property
    def plugin_metadata(self) -> Dict[str, Any]:
        return {
            "display_name": "Example Output",
            "description": "Template output plugin for the TrakBridge SDK",
            "icon": "fa-share-nodes",
            "category": "output",
            "config_fields": [
                PluginConfigField(
                    name="event_type_filter",
                    label="Event Type Filter",
                    help_text="Only handle CoT events whose type starts with this prefix",
                    default_value="a-f",
                ),
            ],
        }

    async def handle_cot_message(self, cot_xml: bytes, tak_server_id: int) -> None:
        try:
            event = ET.fromstring(cot_xml)
        except ET.ParseError as e:
            logger.warning(f"[{self.plugin_name}] Unparseable CoT message: {e}")
            return

        event_type = event.get("type", "")
        type_filter = self.config.get("event_type_filter", "a-f")
        if not event_type.startswith(type_filter):
            return

        uid = event.get("uid", "unknown")
        logger.info(
            f"[{self.plugin_name}] CoT event uid={uid} type={event_type} "
            f"from TAK server {tak_server_id}"
        )
