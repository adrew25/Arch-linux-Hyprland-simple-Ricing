#!/usr/bin/python3
"""Samsung-only blanking. No window/workspace dispatchers; DPMS is opt-in."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import sys
import time

DESCRIPTION = "Samsung Electric Company Odyssey G61SH"
SERIAL = "HNAL700386"
STATE = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "oled-protect"
APPROVAL = Path.home() / ".config/hypr/oled-dpms-verified.json"
SCRIPT = Path(__file__).resolve()


def run(*args, check=True):
    result = subprocess.run(args, capture_output=True, text=True, timeout=8)
    if check and result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or str(args))
    return result


def query(*args):
    result = run("hyprctl", "-j", *args)
    try:
        return json.loads(result.stdout)
    except ValueError as error:
        raise RuntimeError(f"Invalid hyprctl response: {result.stdout.strip()}") from error


def oled(monitors=None):
    matches = [m for m in (query("monitors", "all") if monitors is None else monitors)
               if m.get("description", "").startswith(DESCRIPTION)
               and (m.get("serial") == SERIAL or SERIAL in m.get("description", ""))
               and not m.get("disabled", False)]
    if len(matches) > 1:
        raise RuntimeError("Ambiguous OLED identity; refusing to affect a display")
    return matches[0] if matches else None


def evaluate(code):
    result = run("hyprctl", "eval", code)
    if any(word in result.stdout.lower() for word in ("error", "invalid", "failed")):
        raise RuntimeError(result.stdout.strip())


def read_state(name, default=None):
    try:
        return json.loads((STATE / name).read_text())
    except (OSError, ValueError):
        return default


def write_state(name, value):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = STATE / (name + f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value) + "\n")
    temporary.replace(STATE / name)


def clear(name):
    (STATE / name).unlink(missing_ok=True)


def dpms(action, target):
    # Resolve the current connector immediately before each operation.
    evaluate("hl.dispatch(hl.dsp.dpms({monitor=" + json.dumps(target["name"])
             + ',action="' + action + '"}))')


def quarantine(reason):
    APPROVAL.unlink(missing_ok=True)
    write_state("dpms-failure.json", {"reason": str(reason), "time": time.time()})
    print("Automatic OLED DPMS disabled: " + str(reason), file=sys.stderr)


def cleanup():
    """Never leave our cursor setting behind; only wake a display we powered off."""
    cursor = read_state("cursor.json")
    if cursor:
        try:
            if cursor.get("instance") == os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
                evaluate("hl.config({cursor={invisible=" + str(cursor["previous"]).lower() + "}})")
            clear("cursor.json")
        except (RuntimeError, subprocess.SubprocessError) as error:
            print("Cursor restoration failed: " + str(error), file=sys.stderr)
    clear("ready.json")

    failure = None
    pending = read_state("powered-off.json")
    if pending and pending.get("instance") == os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        # If the driver hangs and systemd kills cleanup, subsequent DPMS stays gated off.
        write_state("wake-pending.json", {"instance": pending["instance"]})
        for attempt in range(3):
            try:
                target = oled()
                if target is None:  # disconnected: do not wake another output
                    clear("powered-off.json")
                    clear("wake-pending.json")
                    break
                dpms("enable", target)
                time.sleep(0.25 * (attempt + 1))  # bounded wake verification, not a startup delay
                target = oled()
                if target is None or target.get("dpmsStatus", True):
                    clear("powered-off.json")
                    clear("wake-pending.json")
                    break
                raise RuntimeError("OLED still reports DPMS off")
            except (RuntimeError, subprocess.SubprocessError) as error:
                failure = error
        else:
            quarantine(failure)


def hide_resting_cursor(target):
    position = query("cursorpos")
    width = target["width"] / target["scale"]
    height = target["height"] / target["scale"]
    if not (target["x"] <= position["x"] < target["x"] + width
            and target["y"] <= position["y"] < target["y"] + height):
        return
    previous = bool(query("getoption", "cursor:invisible").get("int", 0))
    if not previous:
        write_state("cursor.json", {"previous": previous,
                    "instance": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")})
        evaluate("hl.config({cursor={invisible=true}})")


class ActivityWatch:
    """Read-only ext-idle-notify-v1 v2 client; receives no keys or pointer events.

    A short-timeout input-idle notification reports the next seat activity even
    when a game holds an inhibitor. Inhibitors still govern hypridle's timers.
    The few core wire messages avoid adding a Python Wayland binding dependency.
    """
    @staticmethod
    def string(value):
        data = value.encode() + b"\0"
        return struct.pack("=I", len(data)) + data + b"\0" * (-len(data) % 4)

    @staticmethod
    def message(object_id, opcode, payload=b""):
        return struct.pack("=II", object_id, ((8 + len(payload)) << 16) | opcode) + payload

    def __init__(self, resumed):
        self.resumed = resumed
        self.buffer = b""
        self.seat = self.notifier = None
        self.bound = False
        self.armed = False
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(3)
        display = os.environ.get("WAYLAND_DISPLAY", "wayland-0")
        path = display if display.startswith("/") else str(STATE.parent / display)
        self.sock.connect(path)
        self.send(1, 1, struct.pack("=I", 2))  # wl_display.get_registry
        self.sock.setblocking(False)

    def send(self, object_id, opcode, payload):
        self.sock.sendall(self.message(object_id, opcode, payload))

    def receive(self):
        chunk = self.sock.recv(65536)
        if not chunk:
            raise RuntimeError("Wayland activity connection closed")
        self.buffer += chunk
        while len(self.buffer) >= 8:
            object_id, header = struct.unpack_from("=II", self.buffer)
            size, opcode = header >> 16, header & 65535
            if size < 8 or size % 4:
                raise RuntimeError("Invalid Wayland event framing")
            if len(self.buffer) < size:
                break
            payload = self.buffer[8:size]
            self.buffer = self.buffer[size:]
            if object_id == 1 and opcode == 0:
                bad_object, code, length = struct.unpack_from("=III", payload)
                message = payload[12:12 + length - 1].decode(errors="replace")
                raise RuntimeError(f"Wayland activity error on object {bad_object}, code {code}: {message}")
            if object_id == 2 and opcode == 0:
                name, length = struct.unpack_from("=II", payload)
                interface = payload[8:8 + length - 1].decode()
                version = struct.unpack_from("=I", payload, 8 + ((length + 3) & ~3))[0]
                if interface == "wl_seat" and self.seat is None:
                    self.seat = name
                if interface == "ext_idle_notifier_v1" and version >= 2:
                    self.notifier = name
                if self.seat is not None and self.notifier is not None and not self.bound:
                    self.send(2, 0, struct.pack("=I", self.seat) + self.string("wl_seat") + struct.pack("=II", 1, 3))
                    self.send(2, 0, struct.pack("=I", self.notifier) + self.string("ext_idle_notifier_v1") + struct.pack("=II", 2, 4))
                    self.send(4, 2, struct.pack("=III", 5, 30, 3))
                    self.bound = True
            if object_id == 5 and opcode == 0:
                self.armed = True
            if object_id == 5 and opcode == 1:
                self.resumed()


def notify_ready():
    address = os.environ.get("NOTIFY_SOCKET")
    if address:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.connect("\0" + address[1:] if address.startswith("@") else address)
            sock.sendall(b"READY=1")


def overlay():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gdk, GLib, GLibUnix, Gtk, GtkLayerShell
    import cairo

    if not Gtk.init_check()[0]:
        raise RuntimeError("Cannot connect GTK to the Wayland display")
    target = oled()
    if target is None:
        raise RuntimeError("OLED is disconnected")
    if not GtkLayerShell.is_supported():
        raise RuntimeError("Wayland layer-shell is unavailable")
    display = Gdk.Display.get_default()
    candidates = [display.get_monitor(i) for i in range(display.get_n_monitors())]
    matches = [m for m in candidates if m.get_geometry().x == target["x"]
               and m.get_geometry().y == target["y"]
               and "Odyssey G61SH" in (m.get_model() or "")]
    if len(matches) != 1:
        raise RuntimeError("Cannot unambiguously match OLED to a GDK output")
    monitor = matches[0]
    window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    window.set_decorated(False)
    window.set_accept_focus(False)
    window.set_focus_on_map(False)
    window.set_app_paintable(True)
    Gtk.Widget.set_opacity(window, 1.0)
    GtkLayerShell.init_for_window(window)
    GtkLayerShell.set_namespace(window, "oled-protect")
    GtkLayerShell.set_respect_close(window, True)
    GtkLayerShell.set_monitor(window, monitor)
    GtkLayerShell.set_layer(window, GtkLayerShell.Layer.OVERLAY)
    GtkLayerShell.set_keyboard_mode(window, GtkLayerShell.KeyboardMode.NONE)
    GtkLayerShell.set_exclusive_zone(window, -1)  # cover bars without changing their zones
    for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                 GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
        GtkLayerShell.set_anchor(window, edge, True)

    def realized(widget):
        widget.get_window().input_shape_combine_region(cairo.Region(), 0, 0)

    def draw(widget, context):
        context.set_operator(cairo.OPERATOR_SOURCE)
        context.set_source_rgba(0, 0, 0, 1)
        context.paint()
        return True

    stopping = False

    def stop():
        nonlocal stopping
        if not stopping:
            stopping = True
            clear("ready.json")
            subprocess.Popen([str(SCRIPT), "resume"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        return False

    activity = ActivityWatch(stop)

    def input_ready(*_):
        try:
            activity.receive()
            return not stopping
        except Exception as error:
            print(error, file=sys.stderr)
            stop()
            return False

    def ready():
        if stopping:
            return False
        if not activity.armed:
            return True
        hide_resting_cursor(target)
        write_state("ready.json", {"output": target["name"], "serial": SERIAL,
                    "instance": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"),
                    "input_region": "empty", "keyboard_mode": "none"})
        notify_ready()
        return False

    def removed(_, removed_monitor):
        if removed_monitor == monitor:
            window.hide()  # never let GTK move the surface onto an LCD
            stop()

    def quit_loop(*_):
        if Gtk.main_level() > 0:
            Gtk.main_quit()
        return False

    window.connect("realize", realized)
    window.connect("draw", draw)
    window.connect("destroy", quit_loop)
    display.connect("monitor-removed", removed)
    GLib.io_add_watch(activity.sock.fileno(), GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, input_ready)
    GLib.timeout_add(50, ready)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, quit_loop)
    GLibUnix.signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, quit_loop)
    window.show_all()
    try:
        Gtk.main()
    finally:
        activity.sock.close()
        window.destroy()
        cleanup()


def idle_managers():
    result = run("pgrep", "-u", str(os.getuid()), "-x", "hypridle|swayidle|xidlehook|wayoled", check=False)
    return result.stdout.strip()


def service(action, name, check=True):
    return run("systemctl", "--user", action, name, check=check)


def resume():
    # Hide surface even if the driver does not wake. LCDs and input stay usable.
    service("stop", "oled-blank.service", check=False)
    cleanup()


def blank():
    if oled() is not None:
        service("start", "oled-blank.service")


def display_signature(target):
    return [target.get(key) for key in ("name", "width", "height", "refreshRate", "scale")]


def power_off():
    if not APPROVAL.exists() or (STATE / "dpms-failure.json").exists() or (STATE / "wake-pending.json").exists():
        return  # black overlay remains the safe fallback
    certificate = json.loads(APPROVAL.read_text())
    if certificate.get("serial") != SERIAL or certificate.get("driver") != driver_version():
        quarantine("DPMS approval does not match this monitor/driver")
        return
    target = oled()
    if target is None:
        return
    if certificate.get("display") != display_signature(target):
        quarantine("OLED connector or mode changed; repeat the wake test")
        return
    # Never power off without a verified running blanker/activity wake observer.
    ready = read_state("ready.json", {})
    if ready.get("instance") != os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return
    write_state("powered-off.json", {"instance": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")})
    try:
        dpms("disable", target)
    except Exception as error:
        quarantine(error)
        cleanup()


def driver_version():
    return Path("/sys/module/nvidia/version").read_text().strip()


def test_dpms():
    resume()
    before = query("monitors", "all")
    desktop = desktop_snapshot()
    target = oled(before)
    if target is None:
        raise RuntimeError("OLED is disconnected")
    try:
        for cycle in range(3):
            write_state("powered-off.json", {"instance": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")})
            dpms("disable", oled())
            time.sleep(2)
            cleanup()
            time.sleep(1)
            after = query("monitors", "all")
            current = oled(after)
            if current is None or not current.get("dpmsStatus", False):
                raise RuntimeError("OLED did not report awake")
            for old in before:
                new = next((m for m in after if m["name"] == old["name"]), None)
                fields = ("width", "height", "refreshRate", "x", "y", "scale", "activeWorkspace")
                if new is None or any(old.get(k) != new.get(k) for k in fields):
                    raise RuntimeError("Display mode, position or active workspace changed")
                if old["name"] != target["name"] and old.get("dpmsStatus") != new.get("dpmsStatus"):
                    raise RuntimeError("LCD power state changed")
            if desktop != desktop_snapshot():
                raise RuntimeError("Focus, windows or workspaces changed during DPMS test")
            print(f"Cycle {cycle + 1}/3: OLED reports awake; display layout/workspaces preserved", flush=True)
    except BaseException as error:
        quarantine(error)
        raise
    finally:
        cleanup()
    write_state("dpms-test.json", {"serial": SERIAL, "driver": driver_version(),
                "display": display_signature(target), "time": time.time()})
    print("Software checks passed. Automatic DPMS remains OFF pending visual confirmation.")


def desktop_snapshot():
    monitors = query("monitors", "all")
    fields = ("name", "width", "height", "refreshRate", "x", "y", "scale", "activeWorkspace")
    return {
        "monitors": sorted([{k: m.get(k) for k in fields} for m in monitors], key=lambda m: m["name"]),
        "workspaces": sorted(query("workspaces"), key=lambda w: w["id"]),
        "focus": query("activewindow").get("address"),
        "windows": sorted([{k: w.get(k) for k in ("address", "at", "size", "workspace", "monitor")}
                           for w in query("clients")], key=lambda w: w["address"]),
    }


def test_blank():
    screenshot = STATE / "black-test.png"
    resume()
    before = desktop_snapshot()
    try:
        blank()
        time.sleep(0.4)
        if not read_state("ready.json"):
            raise RuntimeError("Blanker was dismissed; do not touch input during this test")
        target = oled()
        run("grim", "-o", target["name"], str(screenshot))
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        image = GdkPixbuf.Pixbuf.new_from_file(str(screenshot))
        pixels, stride, channels = image.get_pixels(), image.get_rowstride(), image.get_n_channels()
        black = all(pixels[y * stride + x * channels + c] == 0
                    for y in range(image.get_height()) for x in range(image.get_width()) for c in range(3))
        screenshot.unlink(missing_ok=True)
        if not black:
            raise RuntimeError("OLED capture contains non-black pixels")
        if before != desktop_snapshot():
            raise RuntimeError("Desktop layout, focus or windows changed while blanked")
        print("PASS: OLED capture is black; modes, workspaces, focus and windows unchanged", flush=True)
        time.sleep(2)
        if not read_state("ready.json"):
            raise RuntimeError("Activity observer stopped during the no-input retention test")
    finally:
        screenshot.unlink(missing_ok=True)
        resume()
    if before != desktop_snapshot():
        raise RuntimeError("Desktop state differs after unblanking")
    write_state("blank-test.json", {"serial": SERIAL, "observer_revision": 2,
                "instance": os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"), "time": time.time()})
    print("PASS: overlay removed and desktop state preserved; input passthrough still needs a manual check")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["blank", "resume", "status", "dpms", "setup-test", "activate", "enable", "test-input", "test-blank", "test-dpms",
                        "confirm-dpms", "disable-dpms", "check-idle-manager", "_overlay", "_cleanup"])
    args = parser.parse_args()
    if args.command == "activate":
        # The owner confirms physical wake first; this combines the final host actions.
        run(str(SCRIPT), "confirm-dpms")
        run(str(SCRIPT), "enable")
        result = run(str(SCRIPT), "status")
        print(result.stdout, end="")
        return
    if args.command == "test-input":
        print("Blanking in 3 seconds. Stop input now; once black, move the mouse or type to restore.", flush=True)
        time.sleep(3)
        args.command = "blank"
    if args.command == "check-idle-manager":
        # systemd invokes this while the enabling CLI may hold the control lock.
        if idle_managers():
            raise RuntimeError("Another idle manager is already running; refusing a second one")
        return
    if args.command == "_overlay":
        overlay()
        return
    if args.command == "_cleanup":
        cleanup()
        return
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / "control.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        command = args.command
        if command == "blank":
            blank()
        elif command == "resume":
            resume()
        elif command == "dpms":
            power_off()
        elif command == "setup-test":
            run("systemctl", "--user", "import-environment", "WAYLAND_DISPLAY",
                "HYPRLAND_INSTANCE_SIGNATURE", "XDG_CURRENT_DESKTOP")
            run("systemctl", "--user", "daemon-reload")
            run("hyprctl", "reload", "config-only")
            errors = query("configerrors")
            if any(str(error).strip() for error in errors):
                raise RuntimeError("Hyprland configuration errors: " + str(errors))
            test_blank()
        elif command == "enable":
            verified = read_state("blank-test.json", {})
            if (verified.get("observer_revision") != 2
                    or verified.get("instance") != os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
                    or time.time() - verified.get("time", 0) > 3600):
                raise RuntimeError("Run setup-test before enabling idle protection")
            if service("is-active", "oled-idle.service", check=False).returncode != 0 and idle_managers():
                raise RuntimeError("Another idle manager is already running; refusing to enable a second")
            run("systemctl", "--user", "enable", "--now", "oled-idle.service")
            print("Enabled one OLED idle manager; automatic DPMS is " + ("on" if APPROVAL.exists() else "off"))
        elif command == "test-blank":
            test_blank()
        elif command == "test-dpms":
            test_dpms()
        elif command == "confirm-dpms":
            test = read_state("dpms-test.json", {})
            if test.get("driver") != driver_version() or time.time() - test.get("time", 0) > 3600:
                raise RuntimeError("Run test-dpms first; confirmation expires after one hour")
            current = oled()
            if current is None:
                raise RuntimeError("OLED is disconnected")
            if test.get("display") is not None and test["display"] != display_signature(current):
                raise RuntimeError("OLED connector or mode changed since the wake test")
            test["display"] = display_signature(current)
            APPROVAL.write_text(json.dumps(test) + "\n")
            clear("dpms-failure.json")
            clear("wake-pending.json")
            print("Automatic OLED-only DPMS enabled at 900 seconds")
        elif command == "disable-dpms":
            APPROVAL.unlink(missing_ok=True)
            resume()
        else:
            target = oled()
            layers = query("layers")
            block = layers.get(target["name"], layers.get(str(target.get("id")))) if target else None
            def contains_bar(value):
                if isinstance(value, dict):
                    return value.get("namespace") == "waybar" or any(contains_bar(v) for v in value.values())
                return isinstance(value, list) and any(contains_bar(v) for v in value)
            print(json.dumps({"oled": {key: target.get(key) for key in
                  ("name", "width", "height", "refreshRate", "scale", "dpmsStatus")} if target else None,
                  "waybar_on_oled": contains_bar(block) if block is not None else "unverified",
                  "overlay": read_state("ready.json"),
                  "automatic_dpms": APPROVAL.exists() and not (STATE / "dpms-failure.json").exists() and not (STATE / "wake-pending.json").exists(),
                  "idle_service": service("is-active", "oled-idle.service", check=False).stdout.strip(),
                  "idle_manager_pids": idle_managers(), "dpms_failure": read_state("dpms-failure.json")}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError) as error:
        print(f"oled-protect: {error}", file=sys.stderr)
        sys.exit(1)
