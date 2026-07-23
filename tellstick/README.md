# Home Assistant Add-on: TellStick

Control 433 MHz devices with a TellStick or TellStick Duo — managed from a web
UI, integrated with Home Assistant over MQTT.

![Supports amd64 Architecture][amd64-shield]

## About

This add-on connects a **TellStick** or **TellStick Duo** USB stick to Home
Assistant so you can control 433 MHz switches, dimmers and sensors from vendors
such as Nexa, Proove, Anslut, Intertechno, IKEA (Koppla), Sartano and Viking.

It is the actively maintained fork of the official TellStick add-on, which was
deprecated and removed from `home-assistant/addons`. Development continues at
[nsg/tellstick](https://github.com/nsg/tellstick).

Once the add-on is running, a **TellStick** entry appears in the Home Assistant
sidebar — devices, sensors and pairing are all managed from there. Prefer YAML?
The add-on's **Configuration** tab is still fully supported and stays in sync
with the web UI.

## Features

- **Web UI** in the Home Assistant sidebar (via Ingress) to add, control, edit
  and delete devices — no hand-written configuration needed.
- **Instant MQTT integration** — devices you add, edit or remove appear, update
  and disappear in Home Assistant immediately via MQTT discovery. Dimmers
  become `light` entities with brightness, switches become `switch` entities.
- **Listen mode** — press a button on an existing remote and the TellStick Duo
  captures the signal; one click turns it into a ready-to-save device.
- **Guided manual add** with a built-in protocol and parameter reference.
- **Learn** button for pairing self-learning receivers (Nexa and similar).
- **433 MHz sensors** — temperature/humidity readings show up in the web UI;
  add the ones you want to Home Assistant with a name of your choice.
- Changes apply live (no add-on restart) and persist to the add-on
  configuration.
- State stays in sync even when devices are switched from a physical RF remote.

Requires the **Mosquitto broker** add-on and the **MQTT integration** — broker
credentials are picked up automatically, there is nothing to configure on the
add-on side.

See the **Documentation** tab for a full guide to the web UI, the YAML option
schema, the protocol reference and migration notes for users of the old
official add-on. Questions or problems? Open an issue at
[github.com/nsg/tellstick/issues](https://github.com/nsg/tellstick/issues).

[amd64-shield]: https://img.shields.io/badge/amd64-yes-green.svg
