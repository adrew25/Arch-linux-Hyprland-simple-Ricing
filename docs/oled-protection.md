# Samsung OLED protection

This adds one idle manager and an on-demand black overlay. It does not change
monitor modes, HDR, VRR, geometry, workspace rules, window placement or locking.
The physical arrangement is OLED left, with the LF24T35 and LG to its right;
this protection task deliberately does not reposition the existing configuration.

## Operation

- `oled-idle.service` runs hypridle 0.1.8, with 180/900-second global idle listeners.
- At 180 seconds, `oled-blank.service` puts an opaque, black layer-shell surface
  only on `Samsung Electric Company Odyssey G61SH`, serial `HNAL700386`.
- The helper resolves its current connector through `hyprctl`; it never assumes
  HDMI-A-1 or a numbered output ID. GDK placement additionally checks model and
  output coordinates. Missing/ambiguous identity fails safely without covering an LCD.
- The overlay uses all four anchors, the overlay layer, an empty pointer input
  region, keyboard mode NONE and exclusive zone -1. It receives no key/button
  contents, cannot take focus, and reserves no desktop space. Its compositor
  rule disables animation and blur and gives it a high stacking order.
- A 30-millisecond `ext-idle-notify-v1` input notification observes the next seat
  activity and dismisses manual blanking too. This temporary observer is not a
  second idle manager and cannot start any idle action. Input continues to the
  underlying application: this is intentionally not a lock or an input shield.
- A hardware cursor can otherwise remain visible above a click-through surface.
  Only if the pointer is on the OLED, the helper saves and temporarily sets
  `cursor.invisible`, restoring it on input, service stop or failure. No permanent
  cursor configuration is changed; the pointer on an LCD is left alone.
- At 900 seconds, OLED-only DPMS runs only after an explicit successful wake test
  and its confirmation. Without that record the black overlay stays active.
- Input wakes an OLED that this helper powered off and removes the surface.
  DPMS wake gets three bounded retries; failure revokes automatic DPMS approval.
  A wake-in-progress marker also gates future DPMS if cleanup is killed while the
  driver hangs. Cursor restoration happens before attempting driver wake.
- A driver, OLED connector or OLED mode change revokes automatic DPMS at the
  next attempted power-off. Repeat the test before reapproving. Black blanking
  continues to resolve the output dynamically.
- Output removal hides/closes the surface instead of letting GTK move it onto
  another display. Reconnection can be blanked again at the next idle transition.
- Before suspend and after resume, cleanup removes the surface, restores the
  cursor and wakes the OLED if this helper powered it off. Session/service stop
  also cleans up. Neither LCD receives a power action.

Waybar excludes the full OLED make/model/serial and still runs on both LCDs.
Its keep-awake toggle remains on the LCD bars. All hypridle inhibitors are
respected. A fullscreen app must actually request inhibition (or use Keep awake);
fullscreen alone is not a blanket exception for an abandoned static game menu.
There is no automatic lock, suspend, gamma/brightness adjustment, shader,
hyproled or WayOLED installation.

## Commands

The live CLI is `~/.local/bin/oled-protect`, linked into this repository.

```bash
~/.local/bin/oled-protect blank          # show OLED overlay now
~/.local/bin/oled-protect resume         # wake our OLED DPMS and remove overlay
~/.local/bin/oled-protect test-input     # wait 3 seconds, then blank; input restores
~/.local/bin/oled-protect status
```

Typing/moving immediately after `blank` can make it look like a short blink. That
is expected input-resume behavior; use `test-input` to finish typing first.

Initial validation/activation, from the graphical terminal, as separate commands:

```bash
~/.local/bin/oled-protect setup-test
~/.local/bin/oled-protect test-dpms
# Only if all three physical OLED wakes worked and LCDs stayed on:
~/.local/bin/oled-protect confirm-dpms
~/.local/bin/oled-protect enable
~/.local/bin/oled-protect status
```

`setup-test` imports the current session environment, reloads user units, applies
Hyprland config without monitor reload, checks config errors, captures the OLED
with grim to verify black pixels, and compares modes, focus, workspaces and
window geometry before/during/after. The temporary screenshot is removed.
`test-dpms` has three two-second off cycles, always attempts recovery in `finally`,
and verifies mode/layout/workspace/focus/window preservation. Software-reported
DPMS-on is not physical wake proof; confirmation is intentionally separate.
`enable` requires a successful overlay test in the current session within the
last hour. Only this user service is enabled; the packaged `hypridle.service`
must remain disabled. The custom unit conflicts with other known idle services,
checks for unmanaged idle-manager processes, and uses a single-instance flock.

To retain blanking but disable automatic DPMS:

```bash
~/.local/bin/oled-protect disable-dpms
```

DPMS confirmation is stored in `~/.config/hypr/oled-dpms-verified.json`; it is
local hardware approval, deliberately not synced to dotfiles. Runtime state and
an optional failure record are under `$XDG_RUNTIME_DIR/oled-protect/`.

## Verification

Passed offline: ten safety/protocol regression tests, installed GTK API checks,
Hyprland config parsing, systemd unit verification, shell syntax and diff checks.
Hypridle parsed both listeners with `ignore_inhibit: false`; it cannot connect
to the desktop from the agent sandbox, so host activation uses the owner's
terminal. No privilege-escalation or compositor-socket restriction was bypassed.

The first live journal exposed a wire object-ID allocation error in the activity
observer. It was corrected to allocate contiguous IDs, and service readiness now
waits for the compositor’s initial idle acknowledgement. A nonzero 30ms timeout
also avoids Hyprland 0.57.2’s zero-timeout resume behavior. A repeated live test passed
after this fix; the journal shows a sustained overlay followed by clean input
dismissal, with no new protocol errors. Initial pixel checks alone did not catch
the observer failure.

Owner desktop output confirms:

- `setup-test`: captured OLED completely black; modes, workspaces, windows and
  focus unchanged while blanked and after removing it.
- `test-dpms`: all three cycles reported awake and preserved the desktop state.
- Owner visually confirmed all three OLED wakes worked while LCDs stayed on.

Activation started the idle service and registered both listeners. An initial CLI
timeout exposed a preflight/control-lock interaction; the read-only service
preflight now runs outside the controller lock and has a regression test. Final live `status` supplied by the owner confirms:

- `idle_service: active`, one idle-manager PID (`52403`).
- `automatic_dpms: true`, `dpms_failure: null`.
- `waybar_on_oled: false`, overlay absent while active.
- OLED HDMI-A-1, 2560x1440@239.765Hz, scale 1, DPMS on.

The user unit is enabled for future graphical sessions. Neither the packaged
hypridle unit nor another idle manager is started by this setup.
After successful tests and physical confirmation, `oled-protect activate` combines
`confirm-dpms`, `enable` and `status` into one short command. Full 180/900
elapsed-time behavior, video/game inhibitors, physical unplug/replug, suspend and
cold boot are separate manual tests. No reboot, logout or suspend was performed.
A black overlay cannot prevent static-content exposure during active typing;
firmware care and moderate OSD brightness remain important.

## Files

Existing files changed:

- `hypr/hyprland.lua`: one layer rule only.
- `waybar/config`: exclude OLED by identity.
- `install.sh`: install the config/units/CLI without enabling services.
- `update.sh`: preserve the OLED config/units/helper in future snapshots.
- `packages.txt`: reflects the newly installed hypridle package.

New repository files:

- `scripts/oled-protect.py`
- `hypr/hypridle.conf`
- `systemd/user/oled-idle.service`
- `systemd/user/oled-blank.service`
- `tests/test_oled_protect.py`
- `docs/oled-protection.md`

New live symlinks:

- `~/.local/bin/oled-protect`
- `~/.config/hypr/hypridle.conf`
- `~/.config/systemd/user/oled-idle.service`
- `~/.config/systemd/user/oled-blank.service`
- `~/.config/systemd/user/graphical-session.target.wants/oled-idle.service` (systemd enable link).

Local DPMS approval file: `~/.config/hypr/oled-dpms-verified.json`.

Pre-existing dotfile edits and the nested Neovim worktree remain untouched.
That initial change was not committed or pushed at the time. The working files
are included in the 2026-12-02 desktop snapshot.

## Rollback / emergency recovery

Backups and an exact file manifest are in:
`~/.config-backup-oled-20261117-214802/`.

For immediate cancellation without removing configuration:

```bash
systemctl --user disable --now oled-idle.service
~/.local/bin/oled-protect disable-dpms
```

Full rollback:

```bash
bash ~/.config-backup-oled-20261117-214802/rollback.sh
```

The rollback stops both services, restores modified files and removes only files
introduced by this task. Hypridle remains installed but disabled. It does not
uninstall packages or undo earlier monitor work.

If the OLED does not wake, use an LCD terminal or Ctrl+Alt+F3:

```bash
systemctl --user stop oled-idle.service oled-blank.service
```

The services retain the desktop environment needed by their cleanup command.
The LCDs should remain available. If cursor restoration itself fails, in the
existing Hyprland terminal use:

```bash
hyprctl eval 'hl.config({cursor={invisible=false}})'
```

Driver-level faults cannot be repaired by an overlay; leave automatic DPMS
disabled if wake fails, and investigate the journal before attempting more cycles.

## API references

- [Hypridle listeners and inhibitor settings](https://wiki.hypr.land/hypr-ecosystem/user/hypridle/).
- [GTK layer-shell output, keyboard and zone API](https://wmww.github.io/gtk-layer-shell/).
- [Hyprland 0.57 DPMS dispatcher](https://wiki.hypr.land/0.57.0/configuring/core/dispatchers/).
