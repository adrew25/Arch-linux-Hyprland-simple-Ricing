#!/usr/bin/env bash
# Snapshot the desktop's configuration; application accounts, history and recordings stay local.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
copy_file() {
    local src="$1" dst="$2"
    if [ -f "$src" ] && ! [ "$src" -ef "$dst" ]; then
        mkdir -p "$(dirname -- "$dst")"
        cp -p -- "$src" "$dst"
    fi
}
for name in hyprland.lua hyprland.conf hypridle.conf hyprlock.conf; do
    copy_file "$HOME/.config/hypr/$name" "hypr/$name"
done
for name in config style.css colors.css; do copy_file "$HOME/.config/waybar/$name" "waybar/$name"; done
for name in config.rasi apps.rasi; do copy_file "$HOME/.config/rofi/$name" "rofi/$name"; done
copy_file "$HOME/.config/ghostty/config" ghostty/config
copy_file "$HOME/.config/alacritty/alacritty.toml" alacritty/alacritty.toml
copy_file "$HOME/.config/nvim/init.lua" nvim/init.lua
copy_file "$HOME/.config/nvim/lazy-lock.json" nvim/lazy-lock.json
if [ -d "$HOME/.config/nvim/lua" ]; then
    while IFS= read -r -d '' src; do
        copy_file "$src" "nvim/lua/${src#"$HOME/.config/nvim/lua/"}"
    done < <(find "$HOME/.config/nvim/lua" -type f -print0)
fi
for dst in scripts/*; do copy_file "$HOME/.local/bin/${dst##*/}" "$dst"; done
copy_file "$HOME/.local/bin/oled-protect" scripts/oled-protect.py
for name in oled-idle.service oled-blank.service ydotoold.service; do
    copy_file "$HOME/.config/systemd/user/$name" "systemd/user/$name"
done
# Keep the service portable across home directories. The voice installer regenerates it.
python3 - <<'PYTHON'
import json,os
from pathlib import Path
home=Path.home()
units=['oled-idle.service','ydotoold.service','openhyprwhisper.service']
state={name:any((home/'.config/systemd/user'/target/name).exists() for target in ['default.target.wants','graphical-session.target.wants']) for name in units}
Path('systemd/enabled.json').write_text(json.dumps(state,indent=2)+'\n')
p=home/'.config/systemd/user/openhyprwhisper.service'
if p.exists(): Path('systemd/user/openhyprwhisper.service').write_text(p.read_text().replace(str(home),'%h'))
p=home/'.config/desktop-theme/current.json'
if p.exists(): Path('themes/desktop-current.json').write_text(json.dumps({'name':json.loads(p.read_text())['name']},indent=2)+'\n')
PYTHON
if [ -d "$HOME/.config/desktop-theme/custom" ]; then
    for src in "$HOME/.config/desktop-theme/custom/"*.json; do copy_file "$src" "themes/omarchy-custom/${src##*/}"; done
fi
copy_file "$HOME/.config/mimeapps.list" themes/mimeapps.list
copy_file "$HOME/.config/gtk-3.0/settings.ini" themes/gtk3-settings.ini
copy_file "$HOME/.config/gtk-4.0/settings.ini" themes/gtk4-settings.ini
copy_file /etc/sddm.conf sddm/sddm.conf
copy_file /etc/modprobe.d/rodecaster-usb-sync.conf system/rodecaster-usb-sync.conf
for name in config replacements; do copy_file "$HOME/.config/openhyprwhisper/$name" "openhyprwhisper/$name"; done
# Official and foreign lists must be disjoint for their respective installers.
pacman -Qqen > packages.txt
pacman -Qqem > aur-packages.txt
# Screenshots are opt-in: they can contain private conversations and app data.
if [[ "${1:-}" == --screenshots ]]; then
    mkdir -p screenshots
    find "$HOME/Pictures/screenshots" -type f \( -name '*.png' -o -name '*.jpg' \) -printf '%T@ %p\n' |
        sort -rn | head -5 | cut -d' ' -f2- |
        while IFS= read -r file; do cp -- "$file" screenshots/; done
fi
echo 'Desktop configs, service enablement, selected theme and package lists saved. Review git diff before committing.'
