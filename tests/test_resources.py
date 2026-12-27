"""Tests using generated plists only, no IPSWs or connected iPad."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

root = Path(os.environ.get("REFRACT_DIR", Path.home() / "airbridge-refract/upstream"))
sys.path[:0] = [str(root), str(Path(__file__).resolve().parents[1] / "scripts")]
import j71_resources as resources


@unittest.skipUnless((root / "ports/j72.py").exists(), "requires pinned Refract")
class ModelResources(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        base = Path(work.name)
        self.source, self.output = base / "source", base / "output"

    def test_native_layout(self):
        from patches.shared.impl.rootfs.jetsam import PLIST
        from patches.device.s5l8960x.ios13.rootfs.camera_config import RELATIVE
        for path in ("Library/Audio/Tunings/J71/sample.plist",
                     "System/Library/PrivateFrameworks/ACTFramework.framework/J71/sample.plist",
                     resources.THERMAL, PLIST.format("J71"), RELATIVE.format("J71")):
            resources.save(self.source, path, {"sample": path})
        memory, camera = resources.native_resources(self.source, self.output)
        self.assertEqual(memory["sample"], PLIST.format("J71"))
        self.assertEqual(camera["sample"], RELATIVE.format("J71"))
        self.assertEqual(resources.read_plist(self.output / resources.THERMAL_OUT)["sample"],
                         resources.THERMAL)
        self.assertFalse((self.output / PLIST.format("J71")).exists())
        self.assertFalse(any("J72" in str(p) for p in self.output.rglob("*")))

    def test_foreign_source(self):
        resources.save(self.source, "Library/Audio/Tunings/J72/sample.plist", {"foreign": True})
        with self.assertRaises(ValueError):
            resources.native_resources(self.source, self.output)

    def test_reject_links(self):
        self.source.symlink_to(Path(__file__))
        with self.assertRaises(ValueError):
            resources.copy_data(self.source, self.output)

    def test_reject_wrong_ram(self):
        from patches.shared.impl.rootfs.jetsam import PLIST
        resources.save(self.source, PLIST.format("J81"), {"Version4": {}})
        wrong = {"Version4": {"PListDevice": {"MemoryCapacity": "2048"}}}
        with self.assertRaises(ValueError):
            resources.convert_configs((wrong, {}), self.source, self.output)
