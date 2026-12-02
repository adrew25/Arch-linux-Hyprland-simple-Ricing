# Arch Linux / Hyprland dotfiles

Saved from the working desktop on 2026-12-02. Hyprland uses `hypr/hyprland.lua`;
the `.conf` is a legacy reference. The selected desktop palette is **Matte Black**.

The setup includes Rofi, Ghostty, Waybar, EN/GR keyboard layouts, wallpapers,
three-monitor workspace routing, OLED idle protection, and local voice dictation.

## Restore

```sh
git clone https://github.com/adrew25/Arch-linux-Hyprland-simple-Ricing.git ~/dotfiles
cd ~/dotfiles
```

Install the desktop dependencies (or run `./install-packages.sh` to restore the
full personal workstation package lists, including AUR applications via yay):

```sh
sudo pacman -S --needed hyprland waybar ghostty rofi wofi awww thunar \
  pipewire pipewire-pulse wireplumber wl-clipboard wtype ydotool quickshell \
  git base-devel cmake curl python python-gobject gtk-layer-shell hypridle \
  ttf-jetbrains-mono-nerd polkit-gnome btop pavucontrol nm-connection-editor \
  hyprlock brightnessctl playerctl
# NVIDIA GPU acceleration also requires CUDA; the dictation builder detects it.
# Screenshot helper, if using yay:
yay -S --needed grimblast-git
./install.sh
hyprctl reload
```

The installer backs up existing desktop configs, restores the saved palette on a
fresh home, installs scripts and user units, restores saved service enablement,
and installs voice dictation. It prompts separately for the optional SDDM theme.
Use `./install.sh --skip-dictation` to omit the model download/build, or run
`./scripts/setup-dictation.sh` later. The source checkout defaults to
`~/OpenHyprWhisper`; `OHW_INSTALL_DIR` overrides it for the setup helper.
The saved Hyprland shortcuts use `~/.local/bin/ohw`.

The optional RØDECaster USB sync override is saved in
`system/rodecaster-usb-sync.conf`; the installer prints its restore command.
No NVIDIA, bootloader or Xorg overrides are installed by these dotfiles.
OLED-only DPMS approval stays local and must be repeated after a hardware/driver
change; see [OLED protection](docs/oled-protection.md).

## Desktop

Waybar stays on the LCDs, leaving the OLED clear. It shows workspaces, the active
window, clock, CPU/RAM, **main Arch disk usage**, EN/GR, network, volume and slider,
keep-awake, tray and power. Disk usage monitors `/` (the NVMe Btrfs filesystem
shared by `/home`); hover for used/total/available space, or click to open it in
Thunar. It updates every 30 seconds, turns yellow at 80% and red at 90% used.

| Keys | Action |
| --- | --- |
| Super + Return / E | Ghostty / Thunar |
| Super + Space / Alt + Space | Rofi search / icon grid |
| Super + X | Power menu |
| Super + B / Shift + B | Choose / random wallpaper |
| Super + Ctrl + T | Shared desktop theme picker |
| Alt + Shift | Switch English / Greek |
| Super + Y | Start recording; press again to transcribe and paste |
| Super + Shift + Y | Cancel dictation |
| Super + arrows / Shift + arrows | Focus / move a window |
| Super + 1–9 / 0 | Workspaces 1–10 |
| Super + F1–F5 | Workspaces 11–15 |
| Super + Ctrl + 1–5 | Monitor-relative workspace slots |
| Super + Shift + S / A / D | Screenshot area / window / screen |
| Super + F / Shift + F | Maximize / fullscreen |
| Super + Shift + L | Lock (requires hyprlock and a personal lock config) |

Additional workspace bindings and the exact OLED/LCD placement are documented in
[monitor setup](docs/hyprland-monitors.md). The OLED uses HDMI at 2560×1440,
239.76 Hz, SDR, scale 1, with VRR off. LG and Samsung LCDs run at native 60 Hz.
The OLED blanks after 180 seconds idle and uses its locally approved DPMS path
after 900 seconds, while the LCDs remain usable.

## Voice dictation

[OpenHyprWhisper](https://github.com/adilzhanY/OpenHyprWhisper) performs local
speech recognition with whisper.cpp and the large-v3-turbo-q5_0 model. Quickshell
shows recording/waveform, transcription and completion. The saved setup uses
**on-demand GPU loading** (`DAEMON="false"`): after a recording, whisper-cli loads the model, transcribes, then exits to release VRAM.
The warm-model user service is disabled, including at login. The recording pill
still appears immediately; transcription has model-loading overhead on each use.
LLM polishing is disabled.

The setup helper clones upstream commit
`8a59c27343fe62fc471f859954ddc03ad144d470` for a new checkout and applies
`patches/openhyprwhisper-paste.patch`. This patch sends Shift+Insert through the
Hyprland Lua shortcut dispatcher, so holding Super after the dictation hotkey
does not prevent pasting into Ghostty. It also keeps `ohw enable` from starting
the warm-model service when on-demand mode is selected. Other compositors retain
ydotool fallback.
An existing checkout is preserved; the helper detects an already applied patch
and refuses to overwrite an incompatible edit. Config and replacement rules live
under `openhyprwhisper/`. Models, recordings and transcription history are local.

```sh
ohw status
# A stopped warm-model service is expected in on-demand mode:
systemctl --user status openhyprwhisper.service
# Disable/re-enable recording (on-demand mode stays on-demand):
ohw disable
ohw enable
```

## Save changes

```sh
cd ~/dotfiles
./update.sh
git diff
git add .
git commit -m "Save desktop configuration"
git push
```

`update.sh` snapshots supported desktop configs, scripts, selected/custom
palettes, dictation settings, user service enablement and package lists. Official
and foreign package lists are separate. Screenshots require `--screenshots`;
application accounts, credentials, history and recordings are excluded. The
redundant upstream Neovim checkout remains separate; the active Neovim config is
saved directly in `nvim/init.lua`, `nvim/lua/` and `nvim/lazy-lock.json`.
If you change the OpenHyprWhisper fix, refresh its patch explicitly:

```sh
git -C ~/OpenHyprWhisper diff --binary -- bin/ohw > patches/openhyprwhisper-paste.patch
```

Validate/reload from a desktop terminal:

```sh
python3 -m unittest discover -s tests -v
Hyprland --verify-config -c "$HOME/dotfiles/hypr/hyprland.lua"
~/.local/bin/reload-desktop.sh
python3 ~/dotfiles/scripts/check-monitors.py
```

Theme selection coordinates Waybar, Rofi, window borders and Ghostty. The bundled
Omarchy palettes and their license are under `themes/omarchy/`; this is a
Waybar/Rofi desktop, not the full Omarchy distribution.
