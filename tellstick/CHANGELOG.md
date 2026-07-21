# Changelog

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
