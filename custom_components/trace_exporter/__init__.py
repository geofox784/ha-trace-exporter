"""Export full Home Assistant automation traces to a JSON file."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er, selector
from homeassistant.helpers.json import ExtendedJSONEncoder
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util
from homeassistant.util.file import write_utf8_file

from homeassistant.components.trace.util import async_get_trace, async_list_traces

from .const import DOMAIN, EXPORT_DIRECTORY, EXPORT_FILENAME, SERVICE_EXPORT

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.empty_config_schema(DOMAIN)

SERVICE_SCHEMA = vol.Schema(
    {
        vol.Optional("automation_ids"): selector.EntitySelector(
            {"domain": "automation", "multiple": True}
        ),
    }
)


def _serialize(payload: dict[str, Any]) -> str:
    """Return strictly valid JSON, with NaN and infinities replaced by null."""
    text = json.dumps(payload, cls=ExtendedJSONEncoder)
    # Replace them after encoding: they can sit inside Home Assistant objects
    # (events, states) that only become plain data once the encoder expands them.
    clean = json.loads(text, parse_constant=lambda _: None)
    return json.dumps(clean, indent=2, allow_nan=False)


def _write_export(path: Path, payload: dict[str, Any]) -> None:
    """Atomically replace the export with an owner-only (0600) file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_utf8_file(str(path), _serialize(payload), private=True)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up from configuration.yaml, if the line is there."""
    hass.data[DOMAIN] = DOMAIN in config
    if hass.data[DOMAIN]:
        _async_register_export(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up from the UI."""
    if not hass.services.has_service(DOMAIN, SERVICE_EXPORT):
        _async_register_export(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove the action, unless configuration.yaml also asks for it."""
    if not hass.data[DOMAIN]:
        hass.services.async_remove(DOMAIN, SERVICE_EXPORT)
    return True


@callback
def _async_register_export(hass: HomeAssistant) -> None:
    """Register the export action."""

    async def async_export(call: ServiceCall) -> dict[str, Any]:
        """Export all retained automation traces or a selected subset."""
        selected_entities = call.data.get("automation_ids")
        registry = er.async_get(hass)

        # Traces are keyed by the automation's unique "id:", not its entity_id.
        selected_ids: list[str] = []
        for entity_id in selected_entities or []:
            entry = registry.async_get(entity_id)
            if entry is None:
                raise ServiceValidationError(
                    f"{entity_id} was not found or has no 'id:', so Home Assistant "
                    "stores no traces for it"
                )
            selected_ids.append(entry.unique_id)

        # Calling async_list_traces without an item ID first ensures persisted
        # traces are restored into memory before we determine the available IDs.
        if selected_ids:
            automation_ids = sorted(set(selected_ids))
            summaries_by_id = {
                automation_id: await async_list_traces(
                    hass, "automation", f"automation.{automation_id}"
                )
                for automation_id in automation_ids
            }
        else:
            all_summaries = await async_list_traces(hass, "automation", None)
            automation_ids = sorted(
                {summary["item_id"] for summary in all_summaries}
            )
            summaries_by_id = {
                automation_id: [
                    summary
                    for summary in all_summaries
                    if summary["item_id"] == automation_id
                ]
                for automation_id in automation_ids
            }

        exported_automations: list[dict[str, Any]] = []
        total_traces = 0
        skipped_traces = 0

        for automation_id in automation_ids:
            key = f"automation.{automation_id}"
            records: list[dict[str, Any]] = []

            for summary in summaries_by_id[automation_id]:
                run_id = summary.get("run_id")
                if not run_id:
                    skipped_traces += 1
                    continue
                try:
                    details = await async_get_trace(hass, key, run_id)
                except KeyError:
                    # A trace could be evicted between listing and retrieving it.
                    skipped_traces += 1
                    continue

                records.append(details)

            if records:
                entity_id = registry.async_get_entity_id(
                    "automation", "automation", automation_id
                )
                state = hass.states.get(entity_id) if entity_id else None
                exported_automations.append(
                    {
                        "automation_id": automation_id,
                        "entity_id": entity_id,
                        "name": state.attributes.get("friendly_name") if state else None,
                        "trace_count": len(records),
                        "traces": records,
                    }
                )
                total_traces += len(records)

        payload = {
            "format": "ha-trace-exporter-v2",
            "exported_at": dt_util.utcnow(),
            "home_assistant_version": HA_VERSION,
            "scope": "selected_automations" if selected_ids else "all_automations",
            "requested_automation_ids": automation_ids if selected_ids else None,
            "automation_count": len(exported_automations),
            "trace_count": total_traces,
            "skipped_trace_count": skipped_traces,
            "automations": exported_automations,
        }

        output_path = Path(hass.config.path(EXPORT_DIRECTORY, EXPORT_FILENAME))
        await hass.async_add_executor_job(_write_export, output_path, payload)

        _LOGGER.info(
            "Exported %s full traces from %s automations to %s (%s skipped)",
            total_traces,
            len(exported_automations),
            output_path,
            skipped_traces,
        )
        return {
            "success": True,
            "file": str(output_path),
            "automation_count": len(exported_automations),
            "trace_count": total_traces,
            "skipped_trace_count": skipped_traces,
        }

    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_EXPORT,
        async_export,
        schema=SERVICE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
