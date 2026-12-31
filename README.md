# NIGHTWIRE 2.0
### X11 engineering workstation + i3 Control Center

A dark, restrained terminal-oriented i3 profile designed for a Debian/FreeBSD engineer: one desktop that can carry SIP traces, packet analysis, C++/Qt development, VDI, chat, and media without distracting from the work.

**Supports i3 4.20+ on X11.** Native gaps require i3 4.22+; the installer automatically removes the gap configuration for older compatible versions. This is not a Sway/Wayland configuration.

## NIGHTWIRE Control Center

A native Qt Widgets application (Python 3 + PyQt5, not Tkinter) for managing any user-owned i3 configuration. You do **not** need to use the NIGHTWIRE theme.

### Launch without installing or replacing your existing config

Debian:
```sh
sudo apt install python3-pyqt5
```

FreeBSD: find the PyQt5 package matching your repository and Python version:
```sh
pkg search -x 'py[0-9]+-qt5-pyqt'
# Example, only if this is the package your repository lists:
pkg install py311-qt5-pyqt
```
The launcher tries python3, system Python paths, and common versioned Python binaries. You can explicitly choose the interpreter with `NIGHTWIRE_PYTHON=/usr/local/bin/python3.11 ./setup-gui.sh`, substituting your installed version.

From the extracted directory:
```sh
./setup-gui.sh
# Explicit main file (if you have both legacy/XDG configs):
./setup-gui.sh --config ~/.config/i3/config
```

To install **only** the GUI into an existing NIGHTWIRE installation or any i3 profile, preserving the current i3 configuration and existing theme assets:
```sh
./install.sh --gui-only
~/.config/nightwire/bin/control-center
```
The full theme installation below adds Super+F2 and the operations menu entry. With GUI-only installation on an existing profile, add your preferred binding using the Control Center. For example: `bindsym $mod+F2 exec --no-startup-id ~/.config/nightwire/bin/control-center`.

### Settings capabilities

| Page | Controls |
|---|---|
| General | Focus, floating modifier/sizes, borders, smart gaps, orientation, title alignment, mouse and urgency behavior, IPC and more |
| Keybindings | Add/edit/remove keyboard, mouse and keycode bindings, key capture, command examples, modes and mode blocks |
| Workspaces | Workspace variable names, switch/move bindings, output assignments, per-workspace gaps |
| Window Rules | Assign, for_window, no_focus with arbitrary criteria and actions; optional xprop inspection |
| Appearance | Client color pickers, wallpaper selection/preview and feh fit options |
| i3bar | Multiple bars, status commands, visibility, outputs/tray, buttons, colors, padding and arbitrary nested directives |
| Startup & Includes | exec/exec_always, include patterns, editable included files |
| Variables & Resources | set, set_from_resource, modifier variables |
| All Directives | Search, add, edit, remove arbitrary directives and nested blocks |
| Source Editor | Complete syntax-highlighted i3 configuration text, find/undo/redo |
| Live Session | Query outputs, workspaces, tree, marks, version, bar IDs, modes and current config; submit any confirmed i3 command |
| Backups & Restore | Dated snapshots and rollback |

The specialized controls cover common documented settings; the universal directive and source editors cover **all writable i3 syntax accepted by the installed version**, including legacy, custom and future directives. Not every possible directive has a purpose-built widget. Complex multi-line directives and custom block structures can be changed directly in the Source Editor. Unedited content is retained verbatim; editing a logical directive replaces that logical line, and changing raw source uses Qt's text representation (UTF-8, normalizes text line endings). The editor does not attempt to guess the effective values of variables or settings from unopened included files. Open included files explicitly using the file selector or static include browser. Includes containing shell expressions are not evaluated by the browser; actual validation follows i3's own include behavior. For repeated bar output/tray settings, use the All bar directives view to edit each occurrence separately.

### Safe save and reload

- **Validate draft** checks the main file draft with a temporary config file in the same directory, preserving relative include paths. Draft included-file changes cannot be validated this way.
- **Save** checks for conflicting changes on disk, backs up the affected files, writes atomically, runs `i3 -C -c` against the actual root, and restores the prior files if validation fails. Multi-file changes are staged in their actual locations for native validation; the GUI explicitly asks before changing included-file drafts. Files can therefore be briefly visible to another process during validation. No automatic reload takes place until a successful validation.
- **Save & Reload** additionally invokes local i3 IPC only if the running i3 session reports the same root config path. Uses `i3-msg` and no network services. A successful IPC response is not proof that every startup program ran successfully.
- Backups are located in `~/.local/state/nightwire/control-center` or the equivalent XDG state directory. Restore validates the previous configuration and preserves a snapshot of the state being replaced.
- Only user-owned, ordinary files under the home directory are writable; system-wide configs and symlink targets are not edited. On first run, if no user config exists, the app seeds a draft from a system default if found, otherwise the bundled profile.
- The wallpaper manager writes a PNG only on save, and adds a managed feh startup line. An existing NIGHTWIRE session startup is preserved and chained. Other user wallpaper setters may conflict; review Startup & Includes.
- User must install i3 to save active configuration and feh for wallpapers; Qt UI works without a running i3 session. Some i3 settings are version-specific; the installed i3 is always the authority about valid config syntax.

### Testing

Qt Widgets was exercised offscreen, including all 12 pages, a real settings dialog, binding creation, and the source editor. The included test suite verifies lossless model parsing, nested bar editing, wallpaper synchronization, static includes, external-file conflict detection, and success/failure/rollback using a mock i3 executable. The real local i3 binary and FreeBSD desktop were unavailable in the build environment; live IPC and real i3 configuration validation must be tested on your machine.

```sh
python3 tests/test_model.py -v
QT_QPA_PLATFORM=offscreen /usr/bin/python3 tests/test_qt.py
```

## Install

Install i3, Python 3, a terminal, and preferably a launcher and wallpaper tool. Run the appropriate package commands as root; the NIGHTWIRE installer itself must run as your normal desktop user.

Debian:
```sh
sudo apt update
sudo apt install i3-wm i3status i3lock xterm suckless-tools rofi feh fonts-dejavu-core python3 python3-pyqt5
# Optional, if desired:
sudo apt install picom dunst arandr pavucontrol playerctl maim brightnessctl
```

FreeBSD (run as root or through your normal privilege tool):
```sh
pkg install i3 i3status i3lock xterm dmenu rofi feh dejavu python3
# Optional (availability may vary by FreeBSD release/pkg repository):
pkg install picom dunst arandr pavucontrol playerctl maim
```

Extract the archive, then from its top-level directory:

```sh
./install.sh --dry-run
./install.sh
```

The script checks the installed i3 version, validates the candidate using `i3 -C -c`, preserves the prior config and NIGHTWIRE assets in a dated backup, and writes only under your home directory. It does not install packages, edit your display manager, replace your shell startup files, restart your desktop, or launch services.

If i3 is already running, apply with:
```sh
i3-msg restart
```
Otherwise, select the i3 X11 session from your login manager. If you already use `startx`, retain your existing `~/.xinitrc` or create one according to your setup (the final command for an i3-only session is `exec i3`). If your current window manager is XFCE, log out and select i3 rather than attempting to replace a live XFCE desktop.

If you keep both legacy and XDG config files, or use a custom startup location:
```sh
./install.sh --config ~/.config/i3/config
# Or: ./install.sh --config ~/.i3/config
```
If you want no gaps: `./install.sh --no-gaps`.

## Desk map

Super = Windows key. Full key map: Super+F1 or [docs/KEYS.txt](docs/KEYS.txt).

| Key | Workspace | Focus |
| --- | --- | --- |
| Super+1 | TERM | SSH, shells, local consoles |
| Super+2 | WEB | Browser, carrier portals |
| Super+3 | CODE | Editors and IDEs |
| Super+4 | NET | Wireshark, packet analysis |
| Super+5 | VOICE | Tandem, SIPHER, TrunkMonkey, Zoiper |
| Super+6 | VDI | Citrix / work access |
| Super+7 | CHAT | MUX, WaffleHouse, Slack, Discord |
| Super+8 | LAB | VMs and experiments |
| Super+9 | MEDIA | Audacious / VLC |
| Super+0 | FILES | File manager |

Press Super+Shift+number to move a focused window. Workspace labels appear as the workspaces are created; i3 does not fill your bar with unused placeholders. The browser/IDE and known application window classes are assigned automatically. Actual X11 application classes vary; run `xprop WM_CLASS`, click the window, and edit the regular expression rules in your config if needed.

## Workflows

- **Super+Return:** themed xterm. **Super+d:** application menu (rofi with dmenu fallback).
- **Super+p:** an operations menu for installed tools. It doesn't install or launch network tests. If your projects use custom binary names or paths, export variables such as `NIGHTWIRE_TANDEM=/home/you/bin/tandem` before starting i3, or edit `~/.config/nightwire/bin/launch`. A missing program gives a notification if supported.
- **Super+Shift+-:** stash any window in the scratchpad; **Super+-:** toggle it.
- **Super+r:** keyboard resize (Escape to leave). **Super+g:** change workspace gaps (equals/minus, zero for dense mode, nine to restore).
- **Super+o:** focus the next connected display; **Super+Shift+o:** move the current workspace to the next display. No hard-coded HDMI/eDP names.
- **Super+Shift+x:** lock with i3lock/xsecurelock; if neither is installed, you are explicitly told the session is not locked.
- **Print:** select a screenshot area with maim or scrot, saved under ~/Pictures/Screenshots.
- Audio/brightness keys use supported local utilities if installed. FreeBSD with OSS-only audio may need customized mixer commands. No permissions or audio devices are modified automatically.

## Appearance

- Graphite foundation #0c1217 and terminals #10181c.
- Phosphor green focus #44e4a6.
- Muted cyan #54c8e8 for informational values.
- Amber #ffb45e and coral #ff737c for warnings and errors.
- Original 2560×1440 wallpaper, scoped XTerm theme, rofi launcher theme, top native i3bar, optional Dunst notifications/Picom shadows.
- No Nerd Font or external theme downloads are needed. Fonts are ordinary DejaVu Sans Mono.

The custom status line is an i3bar-compatible JSON stream from a Python 3 standard-library script. It displays hostname/OS, local IPv4 default-route interface/address, CPU, RAM, root disk free space, audio and battery when detectable, and local time. It never probes a remote host. A displayed LAN address/route is not proof of Internet availability. FreeBSD memory use is an estimate based on VM pages; unsupported metrics are omitted or shown as --. If Python becomes unavailable, a compact i3status or date-only fallback is available. For privacy on shared screens, remove the hostname and IP blocks from `bin/status.py`.

Optional programs are **not automatically started**. To try the notification/compositor themes manually (only if you have no existing daemon):
```sh
dunst -config ~/.config/nightwire/theme/dunstrc &
picom --config ~/.config/nightwire/theme/picom.conf &
```
If your Dunst/Picom version rejects an optional setting, remove it or use the package default. The core theme has no dependency on either.

## Customize / restore

The installer places `config` at the active standard user config location (or your explicit `--config`) and all support files in `~/.config/nightwire`. Edit the local copies for personal changes. Reinstalling the archive replaces the managed support directory, while backing it up. Keep a copy outside that directory of significant personal additions.

Run `i3 -C -c ~/.config/i3/config` (substitute your actual config location) to validate a change. Use Super+Shift+c to reload or Super+Shift+r to restart without closing your applications.

Restore using the exact backup path printed by the installer:
```sh
./install.sh --restore ~/.local/state/nightwire/backups/REPLACE-WITH-BACKUP-NAME
```
Restore saves the state being replaced before restoring the original files; restart/logout after restoration. It does not uninstall system packages. X resources previously added to the current X server disappear when that X session ends.

## Documentation and compatibility

This package was designed against the modern i3 v4 documentation index (the supplied 3.ε documentation is archival). See [docs/REFERENCES.md](docs/REFERENCES.md). The installer's syntax check runs on your actual i3 installation rather than assuming all releases accept the same settings.

The base theme was tested for shell syntax, Python syntax, status JSON, generated wallpaper, and dry-run/install/restore using a mock i3 binary; see the GUI testing notes above. Native X11 rendering, FreeBSD-specific metrics, and an actual i3 syntax check must be verified on an installed i3 system; the build environment did not contain i3 or an X server. The preview is a design illustration, not a captured i3 session. The example trace and telemetry panels are illustrative application content, not new built-in analysis or telemetry applications; the included status bar provides live local metrics.
