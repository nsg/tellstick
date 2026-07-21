# TellStick Add-on Repository

A Home Assistant add-on repository preserving the official **TellStick**
add-on (v2.2.0), which was deprecated and removed from
[home-assistant/addons](https://github.com/home-assistant/addons) in
[#4250](https://github.com/home-assistant/addons/pull/4250). The files here
are the last published state of the add-on
([permalink](https://github.com/home-assistant/addons/tree/60abe1c/tellstick)),
with two changes: images are built by this repository's CI and published to
`ghcr.io/nsg/amd64-addon-tellstick` instead of relying on the official prebuilt
images (which will eventually be deleted), and only amd64 is supported.

## Add-ons

- **[TellStick](./tellstick/)** — TellStick and TellStick Duo service

## Installation

1. Host this repository somewhere Home Assistant can reach it via git —
   e.g. push it to GitHub:

   ```sh
   git remote add origin https://github.com/<you>/addon-tellstick
   git push -u origin main
   ```

2. In Home Assistant go to **Settings → Add-ons → Add-on Store**, open the
   **⋮** menu (top right) → **Repositories**, and add the repository URL.

3. The TellStick add-on appears in the store and installs the prebuilt image
   from GHCR.

## CI

Pushes to `main` that touch `tellstick/` trigger
[a workflow](.github/workflows/build.yml) that builds the amd64 image and
pushes it to `ghcr.io/nsg/amd64-addon-tellstick`, tagged with the version
from `tellstick/config.yaml` (the tag the Supervisor pulls) and `latest`.
Pull requests build the image without pushing.

After the first CI run, make the package public (GitHub → your profile →
Packages → `amd64-addon-tellstick` → Package settings → Change visibility),
otherwise the Supervisor cannot pull it. To release a change, bump `version`
in `tellstick/config.yaml` — the Supervisor only pulls a new image when the
version changes.

## Caveats

The underlying [telldus-core](https://github.com/telldus/telldus) library is
abandoned upstream and pinned to Alpine 3.15; this repository preserves the
add-on as-is and does not develop it further.
