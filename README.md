<div align="center">
  <img src="tellstick/logo.png" alt="TellStick" width="250">
  <p>Home Assistant add-on repository for the discontinued TellStick add-on.</p>
</div>

## About

This repository preserves the official **TellStick** add-on (v2.2.0), which
was deprecated and removed from
[home-assistant/addons](https://github.com/home-assistant/addons) in
[#4250](https://github.com/home-assistant/addons/pull/4250). The files are the
last published state of the add-on
([permalink](https://github.com/home-assistant/addons/tree/60abe1c/tellstick)),
with two changes: images are built by this repository's CI and published to
`ghcr.io/nsg/amd64-addon-tellstick` instead of relying on the official
prebuilt images (which will eventually be deleted), and only amd64 is
supported.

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
