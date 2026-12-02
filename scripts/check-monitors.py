#!/usr/bin/env python3
"""Read-only live Hyprland display check; run inside the graphical session."""
import json
import subprocess
import sys


def query(command):
    result = subprocess.run(["hyprctl", "-j", *command], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return json.loads(result.stdout) if result.stdout.strip() else None


def main():
    try:
        monitors = query(["monitors", "all"])
        workspaces = query(["workspaces"])
        errors = query(["configerrors"])
        binds = query(["binds"])
    except (RuntimeError, ValueError) as error:
        print(f"Unable to query Hyprland: {error}", file=sys.stderr)
        return 2
    # Hyprland 0.57 can return [""] for an empty error buffer.
    if isinstance(errors, list):
        errors = [str(error).strip() for error in errors if str(error).strip()]
    elif isinstance(errors, str):
        errors = errors.strip()
    profiles = {
        "Odyssey G61SH": (2560, 1440, 240, range(1, 6)),
        "LG ULTRAWIDE": (2560, 1080, 60, range(6, 11)),
        "LF24T35": (1920, 1080, 60, range(11, 16)),
    }
    failures = []
    absent = []
    print("Detected displays:")
    for monitor in monitors:
        print(f"  {monitor['name']}: {monitor.get('description', '')}\n"
              f"    {monitor['width']}x{monitor['height']}@{monitor['refreshRate']:.3f}Hz "
              f"at {monitor['x']}x{monitor['y']}, scale {monitor['scale']}, "
              f"format {monitor.get('currentFormat', '?')}, VRR {monitor.get('vrr', '?')}")
    for model, (width, height, refresh, slots) in profiles.items():
        found = [m for m in monitors if model in m.get("description", "") and not m.get("disabled", False)]
        if not found:
            absent.append(model)
            print(f"  ABSENT: {model} (allowed when intentionally unplugged)")
            continue
        monitor = found[0]
        if (monitor["width"], monitor["height"]) != (width, height) or abs(monitor["refreshRate"] - refresh) > 1 or monitor["scale"] != 1:
            failures.append(f"{model}: unexpected resolution/refresh/scale")
        for workspace in workspaces:
            if workspace["id"] in slots and workspace["monitor"] != monitor["name"]:
                failures.append(f"workspace {workspace['id']} is on {workspace['monitor']}; expected {monitor['name']}")
    print("Workspaces:")
    for workspace in workspaces:
        print(f"  {workspace['name']}: {workspace['monitor']}")
    if errors:
        failures.append(f"Hyprland configuration errors: {errors}")
    print(f"Config errors: {errors or 'none'}")
    for key in ("left", "right", "up", "down"):
        for modifiers in (64, 65):  # SUPER, SUPER+SHIFT
            found = [b for b in binds if b.get("key", "").lower() == key and b.get("modmask") == modifiers and not b.get("submap")]
            if len(found) != 1:
                failures.append(f"expected one binding for modifier {modifiers} + {key}, found {len(found)}")
    for failure in failures:
        print(f"FAIL: {failure}")
    print("Full triple-monitor check: " + ("PENDING (absent: " + ", ".join(absent) + ")" if absent else "all three detected"))
    print("Connected-display data checks: " + ("FAIL" if failures else "PASS"))
    print("Manual tests still needed: directional focus/movement, independent workspace switching, hotplug, wake, suspend/resume and cold boot.")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
