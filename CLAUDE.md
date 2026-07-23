# CLAUDE.md

## Documentation files and their audiences

Three markdown files document this add-on, each rendered in a different place
for a different audience. When a feature or option is added, changed or
removed, review all three and keep them consistent — do not let them drift.

- **`README.md` (repo root)** — seen only on GitHub. Audience: developers,
  contributors, and people who found the project on GitHub and have not
  installed it yet. Focus: what the project is, fork background, how to add
  the repository to Home Assistant (keep the my.home-assistant.io install
  button here), development and release process.

- **`tellstick/README.md`** — rendered by Home Assistant as the add-on's
  description page in the add-on store (the Supervisor serves it as
  `long_description`; DOCS.md is *not* shown there). Audience: someone
  already inside the store next to the big Install button, or who has already
  installed the add-on. Focus: what the add-on does, how to use and configure
  it. **No installation instructions in this file** — the reader is one click
  away from installing.

- **`tellstick/DOCS.md`** — the **Documentation** tab of the add-on. The
  in-depth reference: usage guides for the web UI, the YAML option schema
  (must match `config.yaml`'s `schema:`), the protocol reference table, MQTT
  integration details, and migration notes. This is where detail lives that
  the two READMEs only summarize.

Also update `tellstick/CHANGELOG.md` (the Changelog tab) for every release.
