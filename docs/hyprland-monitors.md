# Triple-monitor setup — saved 2026-12-02

The 2026-12-02 live check confirms all three saved displays, the positions in the
table below, expected workspace routing, and no Hyprland configuration errors.
OLED runs at **239.765Hz**. The diagnosis below records the earlier November
audit; it is retained as recovery context, not a claim that the NVIDIA driver
fault has been independently resolved.

## Diagnosis and evidence

Installed: Hyprland 0.57.2 (`11cbc6c577b84ffb1edf4df3fc5b6128c3ae6947`),
Aquamarine 0.16.0, NVIDIA open DKMS/userspace 615.78.08, kernel 7.2.14-arch1-1,
uwsm 0.27.2. SDDM uses an X11 greeter and launches the uwsm-managed Hyprland session.
NVIDIA's loaded module version agrees with userspace; DRM modeset and fbdev are
both enabled. GPU is an RTX 3080 LHR.

The preceding boot (`9c2ff74e8d8a432b866215ff9f404433`, boot -1 during the audit)
reached SDDM. At 21:15:53–54 EET the kernel reported:

```
nvidia-modeset: WARNING: GPU:0: Unable to read EDID for display device Samsung Odyssey G61SH (HDMI-0)
nvidia-modeset: WARNING: GPU:0: Unable to read EDID for display device HDMI-0
```

At 21:15:57:

```
Oops: divide error: 0000 [#1] SMP NOPTI
CPU: 27 UID: 0 PID: 982 Comm: Xorg
RIP: 0010:hdmiQueryFRLConfigC671+0x3d5/0x10b0 [nvidia_modeset]
```

The trace includes `nvHdmiFrlQueryConfigOneColorFormatAndBpc`, `ValidateMode` and
`nvValidateModeEvo`. SDDM later reported its greeter helper exiting with code 1.
This establishes an NVIDIA kernel fault in HDMI FRL mode validation while Xorg
was running, before a Hyprland user session. It is not a failure to boot Linux.
The exact reason the driver divides by zero is not established.

Current boot (`28eb9c7b478943c9832e50520df5ee0e`) reached the graphical target at
21:19:43 and started Hyprland at 21:19:45. Its log explicitly selects
`/home/adrew25/.config/hypr/hyprland.lua`. That symlinks to
`~/dotfiles/hypr/hyprland.lua`. The legacy `.conf` is inactive. The Lua file loads
only an optional `~/.config/desktop-theme/hyprland.lua` at the end, which changes
border colors. There is no installed Omarchy tree or monitor-management include;
Omarchy palette data in dotfiles is theme data, not a monitor configuration owner.
No duplicate active monitor rules or sources were found.

A separate configuration fault was confirmed: the old LG rule targeted HDMI-A-1
at 2560x1080, but HDMI-A-1 now carries the OLED. Aquamarine logged rejected atomic
test commits and eventually modeset the OLED to 2560x1440@59.95Hz. LG is now DP-2.
That wrong rule is repaired by matching EDID descriptions instead of connectors.

The HDMI EDID exposes 2560x1440@239.76Hz, a 48–240Hz VRR range, deep-color and DSC
capabilities. `edid-decode --check` nevertheless reports malformed HDMI vendor
fields and a missing advertised extension. Capability advertisement does not
prove reliable VRR/10-bit operation. NVIDIA also logs an HDMI pixel-clock warning.
These facts support investigating the HDMI/EDID path; they do not prove a bad
cable, defective monitor, or a specific firmware bug.

There is an old `HDMI-A-4` ultrawide EDID override in `/proc/cmdline`,
`/etc/default/grub`, `/etc/mkinitcpio.conf`, and
`/etc/X11/xorg.conf.d/10-nvidia-edid.conf`. No connected DRM output has that name.
It is stale but is not established as the cause of the divide error. The system
also loads `gpu_unlock` with `gpu_unlock.targets=all`; the kernel is tainted by
external modules. Its involvement has not been isolated. No boot files, system
configuration, drivers or packages were changed.

`nvidia-smi`, system/user service-bus access and Hyprland IPC are restricted in the
agent's command environment. Their failures here are not evidence that the live
GPU or session is down. Hardware and session evidence above comes from sysfs,
loaded module metadata and journals. The compositor socket connect returns EPERM.

## Arrangement and settings

Corrected by the owner on 2026-11-18: Samsung LF24T35 and LG are to the
right of the OLED, with LG above the Samsung. The originally listed ASUS is not
connected. All scales are 1.0; LG's saved 320px rightward offset relative to the
Samsung is retained. The saved configuration reflects this correction; live
placement still needs verification from the graphical session.

| Display | Audit connector | Mode requested | Position | Workspaces |
|---|---|---|---|---|
| Samsung Odyssey G61SH OLED | HDMI-A-1 | 2560x1440@239.76Hz (nominal 240Hz) | 0x1080 | 1–5 |
| LG ULTRAWIDE | DP-2 | 2560x1080@60Hz | 2880x0 | 6–10 |
| Samsung LF24T35 | HDMI-A-2 | 1920x1080@60Hz | 2560x1080 | 11–15 |

```text
                                 LG: (2880,0), 2560×1080
                                 ┌──────────────────────────┐
                                 └──────────────────────────┘
┌────────────────────────┬──────────────────┐
│ OLED                   │ LF24T35          │
│ (0,1080)               │ (2560,1080)      │
│ 2560×1440              │ 1920×1080        │
│                        ├──────────────────┘
└────────────────────────┘
```

The coordinate table is authoritative; the drawing is schematic. There is no
monitor overlap. Hyprland has no X11 primary flag: OLED gets workspace group 1–5
and the default cursor-monitor selector. Apps/game output selection can still
need the game's own monitor selector.

Profiles use `desc:` prefixes observed verbatim in the Aquamarine log. They
survive port changes. Unknown displays receive preferred mode, automatic placement
and scale 1. Missing outputs are never disabled or treated as startup prerequisites.
All three explicit profiles use 8-bit output and VRR off; OLED uses SDR sRGB.
HDR and tearing are not enabled. No startup sleeps or daemons were added.

Only landing workspaces 1, 6 and 11 persist. Other slots are created on demand.
Native lifecycle handling evacuates unplugged monitors and remembers their active
workspace for same-connector reconnection. A small Lua callback additionally
returns existing numbered workspaces 1–15 to their assigned connected displays
on startup/reload/hotplug, covering workspaces created while a display was absent
and HDMI-to-DP changes. Named/special workspaces and numbers outside 1–15 are left
alone. Reconciliation can intentionally relocate old unbound workspaces on first
reload; normal directional focus never relocates workspaces.

Waybar continues to show only the current output's workspaces. Its previous
placeholders for 1–5 on every monitor were removed to avoid misleading targets.

## Bindings

| Keys | Action |
|---|---|
| Super + arrows | Directional window focus, then adjacent monitor at its edge |
| Super + Shift + arrows | Directional tiled window movement, then adjacent monitor at its edge |
| Super + 1–9 / 0 | Existing global workspaces 1–9 / 10 |
| Super + Shift + 1–9 / 0 | Existing move-to-workspace shortcuts |
| Super + F1–F5 | Global workspaces 11–15 |
| Super + Shift + F1–F5 | Move window to global workspace 11–15 |
| Super + Ctrl + 1–5 | Monitor-relative workspace slots 1–5 (`r~1`…`r~5`) |
| Super + Ctrl + Shift + 1–5 | Move window to a monitor-relative slot |
| Super + PageUp / PageDown | Previous / next existing workspace on focused monitor |
| Super + wheel | Same monitor-local cycling (formerly global cycling) |
| Super + Tab | Last workspace on this monitor |
| Super + grave / Shift + grave | Existing `magic` special workspace / move to it |

Pressing the currently active global workspace key uses per-monitor history
(`workspace_back_and_forth = 2`). Global number shortcuts can focus another
monitor by design; use Ctrl+1–5 or PageUp/PageDown for local operation. When a
monitor is absent, its reserved slots may be used on remaining screens until it
returns. Monitor-relative slots reflect available workspace numbers in that
reduced topology; they are not separate numbering namespaces.

Existing launcher, terminal, locking, screenshots, theme picker, fullscreen,
wallpaper and media bindings remain. Function keys avoid introducing Alt+Shift
chords that would also trigger the existing Greek/English layout switch.

## Verification and manual checks

Passed: Hyprland 0.57.2 `--verify-config` reports `config ok`; Lua syntax check;
87 unique bindings in a Lua test harness; 15 workspace rules with exactly three
persistent landing workspaces; native focus/window-move binding generation;
callback tests for absent output, reconnect, repeated reconciliation, connector
change, and preserving named/special/out-of-range workspaces; Waybar JSON and
`git diff --check`. Offline callback tests do not prove compositor behavior.

Sysfs and the existing log confirm all three connected monitors and native modes.
Before these edits, the log shows OLED 59.95Hz, LG 60.00Hz and LF24T35 60.00Hz.
The owner ran `hyprctl reload` successfully and supplied live verifier output:

| Connector | Active mode | Position | Format | Active workspace |
|---|---|---|---|---|
| HDMI-A-1 (OLED) | 2560x1440@239.765Hz | 1920x1080 | XRGB8888 | 1 |
| DP-2 (LG) | 2560x1080@60.000Hz | 320x0 | XRGB8888 | 6 |
| HDMI-A-2 (LF24T35) | 1920x1080@60.000Hz | 0x1080 | XRGB8888 | 11 |

All scales are 1; VRR is false on each. Hyprland returned `['']` for configuration
errors, which is an empty error message, not a parse error. The initial verifier
incorrectly marked that as a failure; it now filters blank error strings. No
missing/duplicate arrow bindings or workspace-placement failures were reported.
The corrected verifier was regression-tested against this response and real
nonempty error strings offline.

**Interactive focus, workspace independence, window movement, wake,
suspend/resume and boot resilience remain pending.**

From a terminal inside the Hyprland session:

```bash
hyprctl reload
python3 ~/dotfiles/scripts/check-monitors.py
```

The check is read-only. It verifies live modes (239.76Hz counts as nominal 240Hz),
scale, connected-display workspace placement, configuration errors and duplicate
arrow bindings. It explicitly reports absent monitors and manual tests still due.
Also check `nvidia-smi` from that unrestricted terminal.

Test focus among multiple tiled windows, then across each screen edge; test
Shift+arrows with a disposable window. Switch local slots on each monitor while
watching the others retain their active workspaces. Check special workspace,
launcher, terminal, screenshots and lock normally. No user windows were moved
for automated behavioral testing.

For the startup fault, the first controlled physical test is to move the OLED
from HDMI to DisplayPort, leaving the LG on its current DP connection. Re-run the
live check. Confirm 2560x1440 around 240Hz, then test cold boot with all three,
only OLED, and one secondary absent; test reconnect, display sleep/wake and
suspend/resume. No reboot, logout, physical unplug or suspend was performed by
the agent. DisplayPort avoids the faulting HDMI FRL path; it is a proposed
workaround, not a verified cure. If the issue repeats, collect the failing boot
journal before changing drivers. Investigating a stock configuration without
`gpu_unlock` is a later controlled diagnostic, not a change made here.

Only after a stable baseline should 10-bit or fullscreen-only VRR be tested, one
at a time with live format/refresh and game testing. Leave these off for now.
Do not enable HDR as part of that test. If HDMI high-refresh modes fail, restore
the backup or temporarily set the OLED mode to `2560x1440@60` before reload;
this does not by itself repair an SDDM/Xorg kernel fault during mode enumeration.

## Files and rollback

Modified operational configuration:

- `~/dotfiles/hypr/hyprland.lua`, also reached through `~/.config/hypr/hyprland.lua`.
- `~/dotfiles/waybar/config`, also reached through the `~/.config/waybar` symlink.

Dotfiles snapshot refreshed from current PC:

- `hypr/hyprland.conf` (inactive legacy archive, including local OpenWhispr bind).
- `themes/mimeapps.list`.
- `packages.txt` and `aur-packages.txt` (inventory only; no package installation).

Added `scripts/check-monitors.py` and this document; linked this report from
`README.md`. The pre-existing edits to `waybar/colors.css` and the nested
`nvim/kickstart.nvim` working tree are preserved. Other tracked desktop files
already match their live copies. Screenshots and unrelated private configuration
were not imported. Nothing was committed or pushed.

Backups of existing files changed in this task are in:
`~/.config-backup-monitors-20261117-212759/`.
The path is also stored in `~/.local/state/hypr-monitor-backup`.

If needed, press Ctrl+Alt+F3 and log in as your normal user, then run:

```bash
bash "$(cat ~/.local/state/hypr-monitor-backup)/rollback.sh"
```

This restores the previous Lua config, Waybar config and refreshed repository
files. From a desktop terminal it also requests a reload. From a TTY, the config
watcher may reload; otherwise run `hyprctl -i INSTANCE reload` using the instance
name listed under `/run/user/$(id -u)/hypr/`. Return to the existing session using
Ctrl+Alt+F1. Do not launch a second Hyprland over the current session. The backup
cannot undo the underlying NVIDIA driver fault; it restores prior desktop files.

## Official references checked

- [Hyprland 0.57 monitor configuration](https://wiki.hypr.land/0.57.0/configuring/core/monitors/)
- [Hyprland 0.57 dispatchers](https://wiki.hypr.land/0.57.0/configuring/core/dispatchers/)
- [Workspace rule syntax](https://wiki.hypr.land/configuring/core/rules/workspace-rules/), cross-checked against installed `/usr/share/hypr/stubs/hl.meta.lua`.
- [0.57.2 workspace selector implementation](https://github.com/hyprwm/Hyprland/blob/v0.57.2/src/state/workspace/Resolver.cpp)
- [0.57.2 native monitor lifecycle policy](https://github.com/hyprwm/Hyprland/blob/v0.57.2/src/state/workspace/LifecyclePolicy.cpp)
