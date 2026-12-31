# HA Trace Exporter

Bulk export Home Assistant automation traces to one JSON file, for debugging or AI analysis.

Home Assistant keeps recent traces in memory and only saves them to disk at a clean shutdown or restart. Its interface lets you download them one at a time. This integration adds one action that exports every automation trace Home Assistant currently holds, including those not yet saved to disk, with no restart needed.

> [!WARNING]
> **Exports can contain secrets in plain text.** This includes `secrets.yaml` values your automations use, as well as webhook IDs, locations and presence. Check the file before you share it or give it to an AI, and don't attach it to a GitHub issue.

## Install

### Marketplace or HACS

[![Open this repository in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=geofox784&repository=ha-trace-exporter&category=integration)

Use the button, or add `https://github.com/geofox784/ha-trace-exporter` as a custom repository of type **Integration**, then download it.

### Manual

Copy `custom_components/trace_exporter` into the `custom_components` folder in your Home Assistant configuration directory.

### Then, for either method

1. Restart Home Assistant. A quick reload is not enough.
2. Go to **Settings > Devices & services > Add integration**, search for **HA Trace Exporter** and submit.

<details>
<summary>Using YAML instead</summary>

You can add this line to `configuration.yaml` and restart, instead of step 2:

```yaml
trace_exporter:
```

If you run **Check configuration** before restarting, it may warn that the integration was not found. That is expected, and the restart clears it.

</details>

## Use

[![Open the export action in your Home Assistant](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=trace_exporter.export)

Use the button, or as an administrator go to [**Settings > Tools > Actions**](https://my.home-assistant.io/redirect/developer_call_service/?service=trace_exporter.export) and run **Export automation traces**. (Older versions call this **Developer Tools**.) Leave **Automations** empty to export everything, or pick specific ones.

![The Export automation traces action in Home Assistant, with the Automations picker open and listing automations](images/export-action.png)

The same action in YAML:

```yaml
action: trace_exporter.export
data:
  automation_ids:
    - automation.porch_light
```

The file is saved to `/config/trace_exports/ha_traces.json`. **Each export replaces the last**, so download or rename a file you want to keep. The action returns a summary:

```yaml
success: true
file: /config/trace_exports/ha_traces.json
automation_count: 12
trace_count: 47
skipped_trace_count: 0
```

## Good to know

- Home Assistant only keeps recent traces, and older ones can't be recovered. From 2027.1, it keeps 5 per automation for each outcome by default, such as finished, error or conditions not met. Earlier versions keep the last 5 runs, whatever the outcome. To keep more, add this to an automation:

  ```yaml
  trace:
    stored_traces: 20
  ```

  From 2027.1, this limit also applies to each outcome, so a high number can make exports much larger.

- Automations without an `id:` have no stored traces. Those made in the UI always have one.
- Script traces are not included.
- NaN and infinite numbers are exported as `null`, so the file is always valid JSON.
- Exporting only reads traces. It doesn't clear or change them.
- The file is readable only by the account Home Assistant runs as, but it may be included in your backups.
- It uses Home Assistant's internal trace code, which can change between releases. Tested on 2026.10.4, 2026.12.2 and 2027.1.0b0.

## Uninstall

1. Delete **HA Trace Exporter** under **Settings > Devices & services**. If you used YAML, remove the `trace_exporter:` line instead.
2. Remove the download in the Marketplace or HACS, or delete `custom_components/trace_exporter` if you installed it manually.
3. Restart Home Assistant.
4. Delete the `trace_exports` folder if you no longer need your last export.

## About

This integration was written with the help of AI tools (ChatGPT and Claude). Bug reports are welcome in [Issues](https://github.com/geofox784/ha-trace-exporter/issues), but please don't attach your exports.

[MIT License](LICENSE)
