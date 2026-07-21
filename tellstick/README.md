# Home Assistant Add-on: TellStick

> [!NOTE]
> This is a preserved copy of the official TellStick add-on (v2.2.0), which was
> deprecated and removed from the [home-assistant/addons][upstream] repository.
> The underlying `telldus-core` library is abandoned and cannot be built on
> Alpine versions above 3.15. Images are built by this repository's CI and
> published to GHCR, so it does not depend on the official prebuilt images
> remaining available. Only amd64 is built.

[upstream]: https://github.com/home-assistant/addons/tree/60abe1c/tellstick

TellStick and TellStick Duo service.

![Supports amd64 Architecture][amd64-shield]

## About

This add-on wraps around the `telldus-core` package to expose a service
for your TellStick and TellStick Duo.

This integration allows users to add switches, lights, and sensors which are
communicating with 433 MHz. There are a number of vendors (Capidi Elro,
Intertechno, Nexa, Proove, Sartano, and Viking) who are selling products that
work with TellStick.

For more details, please check the TellStick [protocol list][protocol-list].


[amd64-shield]: https://img.shields.io/badge/amd64-yes-green.svg
