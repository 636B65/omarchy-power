# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/).

## [2.1.3] - 2026-12-23

### Fixed

- Upgrading with `install.sh` keeps your lid settings. It reset
  `/etc/systemd/logind.conf.d/20-omarchy-power.conf` to the defaults every time.
- `omarchy-power-config` starts on terminals with 8 colors, such as the Linux
  console, and on terminals that cannot show or hide the cursor.

## [2.1.2] - 2026-12-15

### Fixed

- Keep pending settings available for retry after a file write error.
  Show the failure in the editor without waiting for an invisible key prompt.

## [2.1.1] - 2026-12-15

### Fixed

- Save shell power settings atomically and restart the shell after applying
  changes so it reloads the updated settings.

## [2.1.0] - 2026-10-26

### Added

- **Omarchy plugin marketplace support.** The repo is now an installable
  Omarchy plugin: `omarchy plugin add https://github.com/636B65/omarchy-power.git`
  installs the idle-sleep service on its own. Lid close and the TUI still
  come from `install.sh`.
- MIT `LICENSE` file.

### Changed

- The plugin's `manifest.json` and `Service.qml` moved from `plugin/` to the
  repo root, which is where the marketplace expects them.
- Manifest `author` is now `636B65`, and its `version` tracks the release
  (it was left at 2.0.0 in 2.0.1).
- `install.sh` leaves a plugin checkout made by `omarchy plugin add` alone:
  it doesn't copy over it, and `--uninstall` leaves it for
  `omarchy plugin remove`.

## [2.0.1] - 2026-10-25

### Added

- Architecture diagram (`docs/architecture.drawio`), shown in the README.
  A new `Diagram` workflow exports it to `docs/architecture.svg` with
  draw.io desktop and commits the result whenever the source changes.

## [2.0.0] - 2026-10-25

### Changed

- **Idle sleep moved into the Omarchy shell** as the
  `omarchy-power.idle-sleep` service plugin. logind's `IdleAction=` never
  fired on Omarchy because nothing in the session reports an idle hint to
  logind, so "suspend after 30 minutes idle on battery" never happened. The
  plugin tracks Wayland idle itself, picks the AC or battery timeout when it
  fires, and honours Stay Awake, Wayland idle inhibitors and
  `systemd-inhibit --what=idle`.
- **Lid close is a static logind drop-in** (`logind/20-omarchy-power.conf`):
  logind already chooses `HandleLidSwitchExternalPower=` on AC and
  `HandleLidSwitch=` on battery, so nothing needs to switch on plug/unplug.
- **Configuration TUI** (`omarchy-power-config`) now edits the plugin entry in
  `~/.config/omarchy/shell.json` (no sudo) and the lid drop-in (sudo, only
  when a lid setting changed), plus the shell screensaver / lock timings.
- New `install.sh` installs, upgrades from 1.x, and uninstalls
  (`--uninstall`).

### Removed

- The udev rule, boot service and `switch-power-behavior.sh` that rewrote the
  logind drop-in as root on every AC change, and the `power.conf` they read.
  `install.sh` removes an existing 1.x install, including setups whose root
  udev rule / service still ran a user-writable script from
  `~/.config/omarchy/power/`.

## [1.0.2] - 2026-10-07

### Fixed

- Hardened `switch-power-behavior.sh` by removing the unsafe `eval` config loader
  and replacing it with strict validation of the supported AC/battery keys and
  numeric idle timeout values.

## [1.0.1] - 2026-09-03

### Fixed

- Replace hardcoded `/home/user/.config/omarchy/power/switch-power-behavior.sh`
  paths in udev rule and systemd service with the documented install location
  `/usr/local/bin/omarchy-power-behavior`.

## [1.0.0] - 2026-09-03

### Added

- **Power-aware sleep and lid behavior**:
  - On battery: suspend on lid close and after 30 minutes of inactivity.
  - On AC adapter: never sleep, even when the lid is closed.
- **Automatic power-source switching**:
  - Udev rule (`udev/99-power-behavior.rules`) reacts to AC plug/unplug.
  - Systemd oneshot (`systemd/omarchy-power-behavior.service`) applies the
    correct behavior at boot.
- **Driver script** (`switch-power-behavior.sh`) that rewrites the
  `systemd-logind` drop-in and reloads logind for instant effect.
- **Screensaver / screen-off timing** configured for the Omarchy shell:
  - Screensaver after 5 minutes.
  - Screen off / lock after 10 minutes.
- **Repository hygiene**:
  - `.gitignore` guarding sensitive data (keys, certs, `.env`).
  - `README.md` documenting behavior, files, and installation.