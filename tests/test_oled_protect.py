"""Safety tests without touching a compositor, display or service manager."""
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("oled_protect", Path(__file__).parents[1] / "scripts/oled-protect.py")
oled = importlib.util.module_from_spec(spec)
spec.loader.exec_module(oled)


class ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = patch.object(oled, "STATE", Path(self.temp.name))
        self.state.start()
        self.addCleanup(self.state.stop)
        self.approval = patch.object(oled, "APPROVAL", Path(self.temp.name) / "approval.json")
        self.approval.start()
        self.addCleanup(self.approval.stop)
        self.target = {"name": "DP-3", "description": oled.DESCRIPTION + " " + oled.SERIAL,
                       "serial": oled.SERIAL, "dpmsStatus": True}

    def test_identity_follows_connector_and_never_uses_other_samsung(self):
        lcd = {"name": "HDMI-A-2", "description": "Samsung Electric Company LF24T35 H4ZR102251"}
        self.assertEqual(oled.oled([lcd, self.target])["name"], "DP-3")
        self.assertIsNone(oled.oled([lcd]))
        with self.assertRaises(RuntimeError):
            oled.oled([self.target, dict(self.target, name="DP-1")])

    def test_automatic_dpms_is_inert_without_confirmation(self):
        with patch.object(oled, "dpms") as change, patch.object(oled, "query") as query:
            oled.power_off()
        change.assert_not_called()
        query.assert_not_called()

    def test_dpms_driver_change_revokes_confirmation(self):
        oled.APPROVAL.write_text(json.dumps({"serial": oled.SERIAL, "driver": "old"}))
        with patch.object(oled, "driver_version", return_value="new"), patch.object(oled, "dpms") as change:
            oled.power_off()
        self.assertFalse(oled.APPROVAL.exists())
        change.assert_not_called()

    def test_connector_change_revokes_dpms_without_affecting_either_output(self):
        oled.APPROVAL.write_text(json.dumps({"serial": oled.SERIAL, "driver": "current",
                                           "display": oled.display_signature(dict(self.target, name="HDMI-A-1"))}))
        with patch.object(oled, "driver_version", return_value="current"), patch.object(oled, "oled", return_value=self.target), patch.object(oled, "dpms") as change:
            oled.power_off()
        change.assert_not_called()
        self.assertFalse(oled.APPROVAL.exists())

    def test_systemd_preflight_never_takes_controller_lock(self):
        with patch.object(oled.sys, "argv", ["oled-protect", "check-idle-manager"]), patch.object(oled, "idle_managers", return_value=""), patch.object(oled.fcntl, "flock") as lock:
            oled.main()
        lock.assert_not_called()

    def test_unplugged_oled_cleanup_does_not_wake_lcd(self):
        oled.write_state("powered-off.json", {"instance": "session"})
        with patch.dict(oled.os.environ, HYPRLAND_INSTANCE_SIGNATURE="session"), patch.object(oled, "oled", return_value=None), patch.object(oled, "dpms") as change:
            oled.cleanup()
        change.assert_not_called()
        self.assertFalse((oled.STATE / "powered-off.json").exists())

    def test_failed_wake_is_bounded_and_revokes_approval(self):
        oled.APPROVAL.write_text("{}")
        oled.write_state("powered-off.json", {"instance": "session"})
        with patch.dict(oled.os.environ, HYPRLAND_INSTANCE_SIGNATURE="session"), patch.object(oled, "oled", return_value=dict(self.target, dpmsStatus=False)), patch.object(oled, "dpms") as change, patch.object(oled.time, "sleep"):
            oled.cleanup()
        self.assertEqual(change.call_count, 3)
        self.assertFalse(oled.APPROVAL.exists())
        self.assertTrue((oled.STATE / "dpms-failure.json").exists())

    def test_disconnected_old_session_cannot_change_current_cursor(self):
        oled.write_state("cursor.json", {"instance": "old", "previous": False})
        with patch.dict(oled.os.environ, HYPRLAND_INSTANCE_SIGNATURE="new"), patch.object(oled, "evaluate") as evaluate:
            oled.cleanup()
        evaluate.assert_not_called()

    def test_native_activity_wire_requests_input_notifications_without_input_capture(self):
        watch = oled.ActivityWatch.__new__(oled.ActivityWatch)
        watch.buffer, watch.seat, watch.notifier, watch.bound = b"", None, None, False
        watch.sock, watch.resumed = Mock(), Mock()
        seat = struct.pack("=I", 12) + watch.string("wl_seat") + struct.pack("=I", 9)
        notifier = struct.pack("=I", 13) + watch.string("ext_idle_notifier_v1") + struct.pack("=I", 2)
        frame = watch.message(2, 0, seat) + watch.message(2, 0, notifier)
        watch.armed = False
        watch.sock.recv.side_effect = [frame[:11], frame[11:], watch.message(5, 0), watch.message(5, 1)]
        watch.receive()
        self.assertFalse(watch.bound)
        watch.receive()
        self.assertTrue(watch.bound)
        self.assertEqual(watch.sock.sendall.call_count, 3)
        self.assertEqual(watch.sock.sendall.call_args.args[0], watch.message(4, 2, struct.pack("=III", 5, 30, 3)))
        self.assertEqual(struct.unpack_from("=I", watch.sock.sendall.call_args_list[0].args[0], -4)[0], 3)
        self.assertEqual(struct.unpack_from("=I", watch.sock.sendall.call_args_list[1].args[0], -4)[0], 4)
        self.assertFalse(watch.armed)
        watch.receive()
        self.assertTrue(watch.armed)
        watch.resumed.assert_not_called()
        watch.receive()
        watch.resumed.assert_called_once()

    def test_dpms_without_a_live_blanker_cannot_power_off(self):
        oled.APPROVAL.write_text(json.dumps({"serial": oled.SERIAL, "driver": "current", "display": oled.display_signature(self.target)}))
        with patch.object(oled, "driver_version", return_value="current"), patch.object(oled, "oled", return_value=self.target), patch.dict(oled.os.environ, HYPRLAND_INSTANCE_SIGNATURE="session"), patch.object(oled, "dpms") as change:
            oled.power_off()
        change.assert_not_called()


if __name__ == "__main__":
    unittest.main()
