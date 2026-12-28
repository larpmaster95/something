import os
from pathlib import Path
import sys
import unittest

root = Path(os.environ.get("REFRACT_DIR", Path.home()/"airbridge-refract/upstream"))
sys.path[:0] = [str(root), str(Path(__file__).resolve().parents[1] / "scripts")]


@unittest.skipUnless((root / "ports/j72.py").exists(), "requires pinned Refract")
class IntegratedPort(unittest.TestCase):
    def test_registered_profile(self):
        from j71_port import profile
        from core import target
        from ports.ipsw_sources import ipsw_for
        port = profile()
        self.assertEqual(port["device"]["product"], "iPad4,1")
        self.assertEqual(port["device"]["model"], "j71ap")
        self.assertEqual(port["native"]["profile"], "j71")
        self.assertEqual(port["native"]["ipsw"], ipsw_for("j71", "16H88"))
        self.assertNotIn("baseband", port["features"])
        self.assertNotIn("product_id", port["device"])
        self.assertIsNone(port["mounts"]["system_b"])
        self.assertTrue(port["experimental"])
        self.assertIn("baseband", target.load("j72-ios13")["features"])

    def test_resource_integration(self):
        from j71_port import profile, rootfs_plan
        plan = rootfs_plan(profile())
        files = {p["destination"] for p in plan["resources"]}
        self.assertIn("usr/share/firmware/multitouch/J71.mtprops", files)
        self.assertIn("usr/share/firmware/wifi/4324b5", files)
        self.assertIn("System/Library/ThermalMonitor/J71AP-Info.plist", files)
        self.assertNotIn("Library/Audio/Tunings/J72", files)
        self.assertTrue(plan["cellular_profile_unchanged"])
        self.assertFalse(any("baseband" in p.casefold() for p in plan["snapshot_paths"]))
