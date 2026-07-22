<div align="center">
  <img src="tellstick/logo.png" alt="TellStick" width="250">
  <p>Actively-maintained Home Assistant add-on for TellStick and TellStick Duo.</p>
</div>

## About

This is a fork of the official **TellStick** add-on, which was deprecated and
removed from
[home-assistant/addons](https://github.com/home-assistant/addons) in
[#4250](https://github.com/home-assistant/addons/pull/4250). The fork started as
a preservation of the last published state
([permalink](https://github.com/home-assistant/addons/tree/60abe1c/tellstick))
and is now developed again.

Version **3.0.0** introduced a **web UI**, opened from the TellStick panel in
the Home Assistant sidebar, for adding and controlling 433 MHz devices —
including a "listen" mode that captures a remote button press and turns it into a
device, replacing the old hand-written configuration workflow. Version **3.1.0**
adds **MQTT integration**: devices you add, edit or remove in the web UI appear,
update and disappear in Home Assistant instantly via MQTT discovery. Versioning
continues from upstream 2.2.0.

Images are built by this repository's CI and published to
`ghcr.io/nsg/amd64-addon-tellstick`; only amd64 is supported.

## Features

- Web UI (Home Assistant Ingress) to add, control, edit and delete devices.
- **Instant Home Assistant integration over MQTT** — devices appear, update and
  disappear in Home Assistant immediately via MQTT discovery, with no
  `configuration.yaml` editing. Dimmers become `light` entities with brightness,
  switches become `switch` entities, and temperature/humidity sensors are
  exposed as `sensor` entities once you explicitly **add them to Home Assistant**
  and name them in the web UI.
- **Listen mode** — capture RF signals from a TellStick Duo and pair devices by
  pressing their remote. State stays in sync when devices are controlled from
  physical RF remotes.
- **Guided manual add** with a built-in protocol/parameter reference.
- **Learn** button for self-learning receivers.
- Live apply without an add-on restart, persisted back to the add-on options.
- IKEA protocol support via the new `system` / `units` parameters.

> Requires the **Mosquitto broker** add-on and the **MQTT integration**; broker
> credentials are fetched automatically from the Supervisor. See the
> [documentation](./tellstick/DOCS.md) for setup and migration from 2.2.0/3.0.0.

## Add-ons

- **[TellStick](./tellstick/)** — TellStick and TellStick Duo service

## Installation

Click the button to add this repository to your Home Assistant installation:

[![Add repository to my Home Assistant][my-badge]][my-link]

Or add it manually:

1. In Home Assistant, go to **Settings → Add-ons → Add-on Store**.
2. Open the **⋮** menu (top right) and select **Repositories**.
3. Add `https://github.com/nsg/tellstick` and click **Add**.
4. Close the dialog — the **TellStick** add-on now appears in the store
   (refresh the page if it doesn't). Install it from there; it pulls the
   prebuilt image from GHCR.

If you are migrating from the official add-on, copy your `devices:` list into
the new add-on's **Configuration** tab before starting it. See the add-on's
[documentation](./tellstick/DOCS.md) for the available options.

## Releasing

Pushes to `main` that touch `tellstick/` build the amd64 image and publish it
to `ghcr.io/nsg/amd64-addon-tellstick`. To release a change, bump `version` in
`tellstick/config.yaml` — the Supervisor only pulls a new image when the
version changes.

## License

[Apache 2.0](./LICENSE), same as the upstream
[home-assistant/addons](https://github.com/home-assistant/addons) repository.

[my-badge]: https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg
[my-link]: https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnsg%2Ftellstick
