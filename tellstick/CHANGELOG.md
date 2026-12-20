# Changelog

## 3.3.2

- **Fix MQTT staying unavailable after a Home Assistant restart.** If the
  Mosquitto broker add-on was not ready when TellStick started, the add-on
  gave up until it was restarted by hand. It now keeps checking in the
  background and connects as soon as the broker is available.
- The add-on now starts in the `services` stage, after the Mosquitto broker.

## 3.3.1

- **Fix devices captured with Listen getting the wrong model.** Raw events
  report models like `selflearning` while device models are named
  `selflearning-switch`; the add-device form fell back to the protocol's
  first model (`codeswitch`), creating devices that received remote presses
  fine but transmitted an encoding no receiver understands. The form now
  resolves the closest matching model. Existing affected devices can be
  fixed by editing them and selecting the correct model.
- The MQTT bridge logs each command received from Home Assistant, so the
  add-on log shows whether a toggle actually reached the bridge.
- The web UI no longer logs successful HTTP requests — only failures
  (status 400 and up) — keeping the add-on log readable.

## 3.3.0

**Breaking:** sensors previously auto-discovered in Home Assistant will
disappear after this upgrade — add them back (and name them) with the new
"Add to HA" workflow on the *Events & sensors* tab. Sensor entity ids are now
derived from the name you choose instead of the protocol/id.

- **New Home Assistant look and feel.** The web UI is redesigned to read as a
  native Home Assistant page: HA design tokens (colors, Roboto typography,
  12px-radius cards), a top app bar with centered underlined tabs, entity-style
  device rows with toggle switches and Material Design icons, HA-style alerts,
  forms and data tables — in both light and dark mode, desktop and mobile.
- **Sensors are no longer added to Home Assistant automatically.** Seen sensors
  now follow an explicit **"Add to HA"** workflow: pick a sensor on the
  *Events & sensors* tab, give it a name, and only then is it published via MQTT
  discovery — named the way you chose (e.g. `sensor.garden_temperature`).
  Sensors can be renamed (entities keep their identity) or removed from Home
  Assistant again, and the selection is persisted in the add-on options.
- **The Listen list is now sorted by time.** Received signals are ordered with
  the most recent on top, grouped under **Recent** (last 2 minutes) and
  **Older**, and every row shows when the signal was last received (relative
  age plus clock time, updating live). A repeating signal jumps back to the
  top of Recent.
- **Already-added items are hidden by default.** Signals that match a device
  you have already configured, and sensors already added to Home Assistant,
  move into a collapsed "Already added" section at the bottom of their lists —
  out of the way, but still one click to expand (matched signals show which
  device they belong to).

## 3.2.0

- The web UI now shows the exact Home Assistant **entity ID** for every device
  and every sensor reading (for example `switch.living_room_lamp` or
  `sensor.fineoffset_135_temperature`) as a copyable chip — click it to copy the
  ID to the clipboard for use in automations, scripts and dashboards.
- The MQTT bridge sets `default_entity_id` on each discovery message, so the
  entity ID shown in the web UI is the one Home Assistant creates.
- Fix entity naming in Home Assistant: switch/light entities are now marked
  as the main feature of their device (null entity name), so they take the
  device name instead of showing it twice ("Living room lamp Living room
  lamp"). Sensor entities are now named "Temperature"/"Humidity".
- The MQTT discovery origin now reports the actual add-on version.
- The web UI now shows each device's id (`#3`) on the device cards and in the
  edit form, matching the id used in MQTT topics and the YAML configuration.

## 3.1.0

Home Assistant integration is now **MQTT-only**. Devices added, edited or
removed in the web UI appear, update and disappear in Home Assistant
**immediately** via MQTT discovery.

**MQTT integration (new)**

- Devices are published to Home Assistant over
  [MQTT discovery](https://www.home-assistant.io/integrations/mqtt/#mqtt-discovery):
  add/edit/delete in the web UI is reflected in Home Assistant right away, and
  every configured device is (re)published on add-on start.
- **Dimmers become `light` entities** with brightness (0–255); **switches become
  `switch` entities**.
- **Temperature / humidity sensors are auto-discovered** the first time they are
  heard.
- **State stays in sync** with the physical world: controlling a device from a
  wall switch or handset RF remote updates the Home Assistant entity to match.
- Requires the **Mosquitto broker** add-on and the **MQTT integration**. Broker
  credentials are fetched automatically from the Supervisor — there is no MQTT
  configuration to fill in. The add-on still runs without a broker (the web UI
  shows a warning); entities appear once a broker is available.

**Breaking changes**

- **Removed the legacy `tellstick:` `configuration.yaml` integration** (the
  socat TCP exposure on ports `50800`/`50801`). Delete the `tellstick:` block
  from your `configuration.yaml`.
- **Removed the stdin service-call interface** (`hassio.addon_stdin` with
  `{"function": …}`, e.g. `on`/`off`/`learn`/`list`). Control devices through
  their MQTT entities and pair with the **Learn** button in the web UI instead.
- **Entity IDs change.** Entities now arrive via MQTT discovery with new IDs, so
  automations, scripts and dashboards that referenced the old
  `tellstick`-integration entities must be repointed. Your device list in the
  add-on Configuration carries over unchanged. See the add-on documentation for
  migration steps.

## 3.0.0

First release of the actively-maintained fork
([github.com/nsg/tellstick](https://github.com/nsg/tellstick)). The add-on had
been preserved as-is after being removed from `home-assistant/addons`; it is now
developed again. Versioning continues from upstream 2.2.0.

**Web UI (new)**

- Adds an Ingress web UI, opened from the **TellStick** panel in the Home
  Assistant sidebar, for managing devices without hand-writing configuration.
- Device list with **On / Off / Dim / Learn / Edit / Delete** controls.
- **Listen mode**: capture RF signals received by a TellStick Duo (remote button
  presses, wall switches) and turn them into pre-filled device entries — you only
  type a name.
- **Guided manual add**: pick a protocol and the form shows only the fields that
  protocol uses, with inline hints and allowed ranges.
- **Learn** button for pairing self-learning receivers.
- Changes are **applied live** to the running daemon (no add-on restart) and
  **persisted** back to the add-on options via the Supervisor, so the
  Configuration tab stays the single source of truth. A warning is shown if
  write-back is unavailable.
- Live RF event feed and detected-sensor readings view.

**Configuration**

- New optional device parameters **`system`** and **`units`**, enabling
  configuration of the **IKEA** protocol (Koppla), which could not be configured
  before. Existing configurations are unchanged and remain backward compatible.

**Documentation**

- Rewrote the documentation around the web UI and added a built-in
  protocol / model / parameter reference table, replacing the dead
  `developer.telldus.com` wiki links.
- Support now points at the fork's issue tracker
  ([github.com/nsg/tellstick/issues](https://github.com/nsg/tellstick/issues)).

## 2.2.0

**Deprecation notice**
This will be the final update for this addon. The library it depends on is abandoned.
It's last activity was 5 years ago it it cannot be built on alpine >3.15. Users
can continue to use it but no issues or PRs will be accepted for it going forward.

- Use Alpine 3.15

## 2.1.0

- Update hardware configuration for Supervisor 2021.02.5
- Use Alpine 3.13

## 2.0.0

- Rewrites add-on onto Bashio
- Added documentation to the add-on repository
- Code formatting

## 1.0.0

- Update base image

## 0.5.0

- Added possibility for config options:
  protocols: comen, fineoffset, mandolyn, oregon
  models: temperature, temperaturehumidity
- Created changelog
