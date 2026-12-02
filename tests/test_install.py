"""Restore checks in a temporary home; no real desktop or package changes."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    def test_restore_configs_palette_and_service_enablement(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            tools = home / "tools"
            tools.mkdir()
            for name in ("systemctl", "gsettings"):
                p = tools / name
                p.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$HOME/' + name + '.log"\n')
                p.chmod(0o755)
            env = dict(os.environ, HOME=str(home), PATH=str(tools) + ":" + os.environ["PATH"],
                       XDG_CONFIG_HOME=str(home / ".config"), XDG_DATA_HOME=str(home / ".local/share"),
                       XDG_STATE_HOME=str(home / ".local/state"))
            result = subprocess.run(["bash", str(ROOT / "install.sh"), "--skip-dictation"],
                                    cwd="/tmp", env=env, input="n\n", text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for src, dst in [("hypr/hyprland.lua", "hypr/hyprland.lua"),
                             ("waybar/config", "waybar/config"), ("waybar/colors.css", "waybar/colors.css"),
                             ("ghostty/config", "ghostty/config")]:
                self.assertEqual((ROOT / src).read_bytes(), (home / ".config" / dst).read_bytes())
            selected = json.loads((ROOT / "themes/desktop-current.json").read_text())["name"]
            self.assertEqual(json.loads((home / ".config/desktop-theme/current.json").read_text())["name"], selected)
            calls = (home / "systemctl.log").read_text()
            self.assertIn("--user enable oled-idle.service", calls)
            self.assertIn("--user enable ydotoold.service", calls)
            self.assertNotIn("openhyprwhisper.service", calls)
            self.assertTrue((home / ".local/bin/oled-protect").is_symlink())


if __name__ == "__main__":
    unittest.main()
