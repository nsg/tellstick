# TellStick Add-on Repository

A Home Assistant add-on repository preserving the official **TellStick**
add-on (v2.2.0), which was deprecated and removed from
[home-assistant/addons](https://github.com/home-assistant/addons) in
[#4250](https://github.com/home-assistant/addons/pull/4250). The files here
are the last published state of the add-on
([permalink](https://github.com/home-assistant/addons/tree/60abe1c/tellstick)),
with one change: the `image:` reference to the official prebuilt Docker images
was removed, so the Supervisor builds the add-on locally from the Dockerfile.
This keeps it working even after the official images are deleted.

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

3. The TellStick add-on appears in the store. Installing it compiles
   `telldus-core` on your machine, so the first install takes several minutes
   (especially on a Raspberry Pi).

Alternatively, if you have the Samba or SSH add-on, you can copy just the
`tellstick/` directory into the `/addons` folder of your installation and it
will show up under **Local add-ons** — no git hosting needed.

## Caveats

The underlying [telldus-core](https://github.com/telldus/telldus) library is
abandoned upstream and pinned to Alpine 3.15; this repository preserves the
add-on as-is and does not develop it further.
