#!/usr/bin/env bash
# Restore the local voice-dictation setup without modifying an existing checkout's history.
set -euo pipefail
repo_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
if [ ! -f "$repo_dir/patches/openhyprwhisper-paste.patch" ]; then repo_dir="${DOTFILES_DIR:-$HOME/dotfiles}"; fi
ohw_dir="${OHW_INSTALL_DIR:-$HOME/OpenHyprWhisper}"
revision=8a59c27343fe62fc471f859954ddc03ad144d470
patch_file="$repo_dir/patches/openhyprwhisper-paste.patch"
for dep in git cmake curl pw-record python3 wl-copy wl-paste wtype qs; do
    if ! command -v "$dep" >/dev/null; then
        echo "Missing $dep. On Arch install: sudo pacman -S --needed git base-devel cmake curl pipewire python wl-clipboard wtype quickshell" >&2
        exit 1
    fi
done
if [ ! -e "$ohw_dir" ]; then
    git clone https://github.com/adilzhanY/OpenHyprWhisper.git "$ohw_dir"
    git -C "$ohw_dir" checkout --detach "$revision"
fi
[ -x "$ohw_dir/bin/ohw" ] || { echo "Not an OpenHyprWhisper checkout: $ohw_dir" >&2; exit 1; }
if git -C "$ohw_dir" apply --reverse --check "$patch_file" 2>/dev/null; then
    echo "Hyprland paste fix already installed"
elif git -C "$ohw_dir" apply --check "$patch_file"; then
    git -C "$ohw_dir" apply "$patch_file"
else
    echo "The saved paste fix does not match this checkout; its files were left untouched." >&2
    exit 1
fi
# Builds whisper.cpp (CUDA/Vulkan/CPU), downloads the model, links ohw and creates its service.
"$ohw_dir/install.sh"
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/openhyprwhisper"
mkdir -p "$config_dir"
for name in config replacements; do
    if [ -f "$repo_dir/openhyprwhisper/$name" ]; then
        if [ -e "$config_dir/$name" ]; then
            cp -p "$config_dir/$name" "$config_dir/$name.backup-$(date +%Y%m%d-%H%M%S)"
        fi
        cp "$repo_dir/openhyprwhisper/$name" "$config_dir/$name"
    fi
done
systemctl --user daemon-reload
if bash -c 'OHW_LIB_ONLY=1 source "$1/bin/ohw"; [[ "$DAEMON" == true ]]' -- "$ohw_dir"; then
    systemctl --user enable --now openhyprwhisper.service
else
    systemctl --user disable --now openhyprwhisper.service
fi
echo 'Dictation ready: Super+Y records/stops; Super+Shift+Y cancels. Quickshell shows the recording pill.'
