# Home Assistant Add-on: TellStick

Control 433 MHz TellStick and TellStick Duo devices from Home Assistant.

Starting with **3.0.0** the add-on ships a web UI (opened from the sidebar
through Home Assistant Ingress) for adding, controlling and pairing devices
without hand-writing configuration. Since **3.1.0** the add-on integrates with
Home Assistant exclusively over **MQTT**: devices you add, edit or remove in the
web UI appear, update and disappear in Home Assistant immediately via MQTT
discovery. The legacy `tellstick:` `configuration.yaml` integration and the
stdin service-call interface have been **removed** — see
[Migrating to 3.1.0](#migrating-to-310).

## Installation

Follow these steps to get the add-on installed on your system:

1. Navigate in your Home Assistant frontend to **Settings** -> **Add-ons** ->
   **Add-on store**.
2. Find the "TellStick" add-on and click it.
3. Click on the **INSTALL** button.
4. Start the add-on. A **TellStick** entry appears in the sidebar.

If you are migrating from the official add-on, copy your existing `devices:`
list into the **Configuration** tab before starting — the add-on keeps the same
YAML format.

## Using the web UI

The web UI is the recommended way to manage devices. Open it from the
**TellStick** item in the Home Assistant sidebar (it is served over Ingress, so
no ports are exposed and access is protected by your Home Assistant login).

The page has three sections: **Devices**, **Add device**, and
**Events & sensors**.

### Devices

The Devices section lists every configured device with its protocol, model and
parameters, plus controls:

- **On** / **Off** — send the command immediately.
- **Dim** slider — shown only for dimmer devices (`selflearning-dimmer`).
- **Learn** — shown only for self-learning devices; see below.
- **Edit** — change a device's name or parameters.
- **Delete** — remove the device (with a confirmation prompt).

Each action gives immediate feedback, and the change is applied to the TellStick
straight away — no add-on restart is required.

### Add device — Listen mode

Listen mode captures the RF signals your TellStick Duo receives and turns them
into ready-to-save device entries. This is the quickest way to pair an existing
remote or wall switch.

1. Open **Add device** and choose **Listen**.
2. The panel shows incoming RF events as they arrive.
3. **Press a button on the remote** you want to pair (or trigger the physical
   transmitter for a wall switch). Its signal appears in the list, showing the
   detected protocol, model, house/unit and command.
4. Click the captured row. The add form opens **pre-filled** with the decoded
   parameters — you only need to type a name.
5. Save. The device is added live and starts working immediately.

Signals are sorted with the most recent on top, grouped under **Recent** (last
2 minutes) and **Older**, and every row shows when the signal was last
received. Repeated identical signals are grouped together with a count, so
holding a button does not flood the list. Signals that match a device you have
already configured are moved into a collapsed **Already added** section at the
bottom, showing which device they belong to.

> Listen mode requires a **TellStick Duo** (or another controller with a
> receiver). The original TellStick can only transmit.

### Add device — Manual (guided)

If you know the device parameters, or the device cannot be captured, use the
guided manual form:

1. Open **Add device** and choose **Manual**.
2. Pick a **protocol**. The form then shows a **model** choice (when the
   protocol has more than one) and only the parameter fields that protocol
   actually uses, each with an inline hint and its allowed range.
3. Fill in the fields and save.

The form is driven by the same protocol reference documented below, so you no
longer need the old (now offline) Telldus developer wiki to work out which
parameters a protocol expects.

### Learn (self-learning devices)

Self-learning receivers (for example Nexa/Arctech `selflearning-switch` and
`selflearning-dimmer`) must be paired with the code the add-on transmits:

1. Add the device (via Listen or Manual) and save it.
2. Put the physical receiver into **learn mode** (usually by holding its button
   until it flashes — check the device's manual).
3. Click **Learn** for that device in the UI.

The receiver stores the code and will then respond to On/Off/Dim.

### Live apply and persistence

Changes made in the UI are applied to the running TellStick daemon immediately
and are also written back to the add-on's **Configuration** (`devices:` list)
through the Supervisor, so the Configuration tab stays the single source of
truth and your devices survive a restart.

If the add-on cannot write back to its options for some reason, the UI keeps
working but shows a warning banner: your changes are live but will be lost on
the next restart until you also save them in the Configuration tab.

### Events & sensors

This section shows a live feed of raw RF events (useful for debugging what the
Duo is hearing) and a table of readings from detected 433 MHz sensors
(temperature / humidity and similar).

Sensors are **not** sent to Home Assistant automatically — a heard sensor only
appears in this table. To expose one, press **Add to HA**, give it a name, and
confirm; the add-on then publishes it to Home Assistant over MQTT. Added sensors
show their name and copyable entity IDs, and can be **renamed** or **removed from
HA** at any time. See [Home Assistant integration](#home-assistant-integration).

## YAML configuration

Editing the **Configuration** tab directly is still fully supported, and is what
the web UI writes to. After changing YAML by hand you must **restart the add-on**
for the changes to take effect (the UI applies changes without a restart).

Each entry must follow the add-on's option schema, which mirrors the parameters
of a Telldus `tellstick.conf` device block.

Example add-on configuration:

```yaml
devices:
  - id: 1
    name: Example device
    protocol: arctech
    model: selflearning-switch
    house: "12345678"
    unit: "1"
  - id: 2
    name: Living room lamp
    protocol: ikea
    system: "1"
    units: "1,2"
    fade: "true"
```

### Option: `devices` (required)

Add one or more device entries, one per device you want to control.

#### Option: `devices.id` (required)

A unique number that identifies the device. Must be unique across all devices.

#### Option: `devices.name` (required)

A friendly name for the device.

#### Option: `devices.protocol` (required)

The protocol the device uses. See the [protocol reference](#protocol-reference)
below for valid values and the parameters each one needs.

#### Option: `devices.model` (optional)

Used by protocols that ship different device types on the same protocol — for
example `codeswitch` versus `selflearning-switch` versus `selflearning-dimmer`
for `arctech`. Leave it out for protocols that do not use a model.

#### Option: `devices.house` (optional)

House / group identifier. The accepted values depend on the protocol (a letter
`A`–`P`, a large number, or tri-state dip-switch positions) — see the reference
table.

#### Option: `devices.unit` (optional)

Unit identifier, in most cases a value between 1 and 16, usually combined with
`house`.

#### Option: `devices.code` (optional)

A string of ones and zeroes representing dip-switch positions, used by
dip-switch based protocols such as `fuhaote` and `sartano`.

#### Option: `devices.fade` (optional)

`"true"` or `"false"`. Tells a dimmer whether to fade smoothly or switch
instantly between levels. Used by the `ikea` protocol.

#### Option: `devices.system` (optional)

**New in 3.0.0.** System / group number for the `ikea` protocol
(range `1`–`16`).

#### Option: `devices.units` (optional)

**New in 3.0.0.** Comma-separated list of unit numbers for the `ikea` protocol,
each in the range `1`–`10` (for example `"1,2,3"`). The IKEA protocol could not
be configured at all before this release.

> Values that look like numbers (`unit`, `code`, `system`, `units`, `fade`)
> should be quoted as strings in YAML, as in the examples above.

### Option: `sensors` (optional)

The list of 433 MHz sensors you have added to Home Assistant. It is **managed
by the web UI**: **Add to HA** on the *Events & sensors* tab appends an entry,
renaming updates it, and **Remove from HA** deletes it — you normally never
edit this list by hand. Each entry records the sensor's `name`, `protocol`,
`sensor_id` and (optionally) `model`. Like `devices`, it lives in the add-on
options so your added sensors survive restarts and are included in backups.

## Protocol reference

This table replaces the old `developer.telldus.com` wiki links, which are no
longer reachable. Ranges were verified against the Telldus `TellStick_conf`
documentation. The web UI's manual-add form is driven by the same data.

| Protocol | Model(s) | Parameters | Notes |
|----------|----------|------------|-------|
| `arctech` (Nexa, Proove, Anslut, Intertechno, CoCo) | `codeswitch`, `bell`, `selflearning-switch`, `selflearning-dimmer` | `house`, `unit` | `codeswitch`/`bell`: `house` `A`–`P`. Self-learning: `house` `1`–`67108863`, `unit` `1`–`16`. `bell` has no `unit`. |
| `brateck` | — | `house` | `house` = 8 tri-state positions using the characters `1`, `0`, `-`. No `unit`. |
| `comen` | — | `house`, `unit` | Not on the reference wiki; use Listen mode to capture values. |
| `everflourish` | — | `house`, `unit` | `house` `0`–`16383`, `unit` `1`–`4`. |
| `fuhaote` | — | `code` | `code` = ten binary digits (dip switches). |
| `hasta` (blinds) | `selflearning` | `house`, `unit` | `house` `1`–`65536`, `unit` `1`–`15`. |
| `ikea` (Koppla) | — | `system`, `units`, `fade` | `system` `1`–`16`, `units` comma-separated `1`–`10`, `fade` `true`/`false`. No `model`. |
| `kangtai` | — | `house`, `unit` | TellStick Net compatible; not detailed on the reference wiki. |
| `risingsun` | `codeswitch`, `selflearning` | `house`, `unit` | `codeswitch`: `house` `1`–`4`, `unit` `1`–`4`. `selflearning`: `house` `1`–`33554432`, `unit` `1`–`16`. |
| `sartano` | `codeswitch` | `code` | `code` = ten binary digits. No `house`. |
| `silvanchip` | `ecosavers`, `kp100` | `house`, `unit` | `ecosavers`: `house` `1`–`1048575`, `unit` `1`–`4`. `kp100`: `house` `1`–`1048575`, no `unit`. |
| `waveman` | `codeswitch` | `house`, `unit` | `house` `A`–`P`, `unit` `1`–`16`. |
| `x10` | `codeswitch` | `house`, `unit` | `house` `A`–`P`, `unit` `1`–`16`. |
| `yidong` | — | `unit` | `unit` `1`–`4`. |

### Sensor protocols

These are receive-only and are detected automatically — there is nothing to
configure. Their readings appear in the **Events & sensors** section. A sensor is
only exposed to Home Assistant once you **add it** there and give it a name (see
[Home Assistant integration](#home-assistant-integration)); heard-but-not-added
sensors stay in the web UI only.

| Protocol | Models |
|----------|--------|
| `fineoffset` | `temperature`, `temperaturehumidity` |
| `mandolyn` | `temperature`, `temperaturehumidity` |
| `oregon` | `temperature`, `temperaturehumidity` |
| `upm` | `temperature`, `temperaturehumidity` |

## Home Assistant integration

Since **3.1.0** the add-on integrates with Home Assistant over **MQTT** using
[MQTT discovery](https://www.home-assistant.io/integrations/mqtt/#mqtt-discovery).
This is the only integration path — the add-on publishes each device to the
broker and Home Assistant creates the matching entity automatically. You do not
edit `configuration.yaml` and you do not enter any MQTT connection details.

### Prerequisites

Two things must be in place for entities to appear:

1. **An MQTT broker.** The easiest option is the official
   [**Mosquitto broker**](https://github.com/home-assistant/addons/tree/master/mosquitto)
   add-on — install and start it.
2. **The MQTT integration.** Add the
   [**MQTT integration**](https://www.home-assistant.io/integrations/mqtt/) in
   **Settings → Devices & services** (Home Assistant usually discovers Mosquitto
   and offers it automatically).

The TellStick add-on fetches the broker credentials automatically from the
Supervisor, so there is **no MQTT configuration to fill in** on the add-on side.
If no broker is reachable the add-on still runs — you can add, pair and control
devices from the web UI — but the web UI shows a warning banner and no entities
appear in Home Assistant until a broker is available. The add-on keeps checking
for a broker in the background (at least once a minute) and connects on its own,
so the start order does not matter and no restart is needed.

### How discovery works

- When you **add** or **edit** a device in the web UI, the add-on publishes a
  retained discovery message and the entity appears (or updates) in Home
  Assistant immediately.
- When you **delete** a device, the add-on clears the discovery message and Home
  Assistant removes the entity and its device.
- Sensors are opt-in: when you **Add** a sensor to Home Assistant (naming it in
  the **Events & sensors** table) the add-on publishes discovery plus its latest
  reading. **Renaming** republishes discovery under the same entities, and
  **Remove from HA** clears the discovery messages so Home Assistant drops the
  sensor. Sensors you have not added are never published.
- On add-on start every configured device and every added sensor is published,
  so the full set is kept in sync.

### Entity types

| Device | Home Assistant entity |
|--------|-----------------------|
| Dimmer (`selflearning-dimmer`, `ikea`, …) | `light` — supports on/off and **brightness** (0–255) |
| Switch (everything else that turns on/off) | `switch` |
| 433 MHz temperature / humidity sensor | `sensor` — published only after you **add it to HA** and name it |

Each device becomes one Home Assistant device (manufacturer *Telldus*, model
`<protocol>/<model>`) so it groups cleanly in the UI.

### Entity IDs

The web UI shows the exact Home Assistant entity ID for every device and every
added sensor reading as a small monospace chip — for example
`switch.living_room_lamp` or, for a sensor you added as *Garden*,
`sensor.garden_temperature`. Sensor entity IDs are derived from the name you give
the sensor, so renaming keeps the same entity (the underlying `unique_id` is
stable) while updating the suggested ID. Click a chip to copy the ID to the
clipboard, ready to paste into an automation, script or dashboard.

The bridge suggests this ID to Home Assistant in the discovery message (via the
MQTT `default_entity_id` option), so the ID you see is the one Home Assistant
creates. Home Assistant assigns the entity ID **when the entity is first
created**; per Home Assistant convention, renaming a device afterwards changes
its friendly name but does **not** move an existing entity ID (the chip still
shows the deterministic creation-time ID).

### State stays in sync

The add-on publishes device state back to Home Assistant, so the entity always
reflects reality:

- Controlling a device from Home Assistant (or the web UI) updates its state.
- Controlling a device from a **physical RF remote** — a wall switch or the
  original handset — is picked up by a TellStick Duo and the entity's state is
  updated to match.

## Migrating to 3.1.0

3.1.0 changes how the add-on talks to Home Assistant. Your **device list in the
add-on Configuration carries over unchanged** — you do not need to re-add
devices. What changes is the integration path.

### From 2.2.0 or 3.0.0

1. **Set up MQTT.** Install and start the **Mosquitto broker** add-on and add
   the **MQTT integration**, as described under
   [Prerequisites](#prerequisites) above. This is now required for devices to
   show up in Home Assistant.
2. **Remove the legacy integration.** Delete the `tellstick:` block from your
   `configuration.yaml` (the one pointing at `host: core-tellstick` /
   `port: [50800, 50801]`). It no longer works — the add-on no longer exposes
   those TCP ports.
3. **Repoint automations and dashboards.** Entities now arrive via MQTT
   discovery with **new entity IDs** (for example `light.*` / `switch.*` created
   by the MQTT integration). Any automations, scripts or dashboard cards that
   referenced the old `tellstick`-integration entity IDs must be updated to the
   new IDs.

> The stdin service-call interface (`hassio.addon_stdin` with
> `{"function": …}`) has also been **removed**. Automations that turned devices
> on/off or ran `learn` through `hassio.addon_stdin` must instead control the
> MQTT `light`/`switch` entities (and pair devices with the **Learn** button in
> the web UI).

## Support

Got questions, found a bug, or want to request a feature?

This is an actively maintained fork. Please open an issue on the fork's tracker:

- **Issues:** <https://github.com/nsg/tellstick/issues>

General Home Assistant help is also available on the
[Community Forum](https://community.home-assistant.io) and the
[Home Assistant Discord](https://discord.gg/c5DvZ4e).
