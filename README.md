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

The fork has since grown well past preservation: a **web UI** (served over
Home Assistant Ingress) for adding, pairing and controlling 433 MHz devices —
including a "listen" mode that captures a remote button press and turns it into
a device — and **MQTT-only Home Assistant integration**: devices added, edited
or removed in the web UI appear, update and disappear in Home Assistant
instantly via MQTT discovery. Versioning continues from upstream 2.2.0.

Images are built by this repository's CI and published to
`ghcr.io/nsg/amd64-addon-tellstick`; only amd64 is supported. Requires the
**Mosquitto broker** add-on and the **MQTT integration** — see the add-on's
[documentation](./tellstick/DOCS.md) for details, configuration and migration
notes.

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

## Development

Everything lives under [`tellstick/`](./tellstick/): `config.yaml` (add-on
metadata, options and schema), the `Dockerfile`, and `data/` with the runtime —
`run.sh` plus the Python web UI / MQTT bridge in `data/webui/` (`app.py`,
`telldus.py`, `mqtt.py`, `supervisor.py`).

Documentation is split across three files with different audiences:

| File | Rendered | Audience |
|------|----------|----------|
| `README.md` (this file) | GitHub only | Developers, contributors, people discovering the project |
| `tellstick/README.md` | Add-on description page in the HA store | Users about to install, or already using the add-on |
| `tellstick/DOCS.md` | The add-on's **Documentation** tab | In-depth reference: usage, YAML options, protocols, migration |

When changing a feature or option, keep all three (and
`tellstick/CHANGELOG.md`) in sync.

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
