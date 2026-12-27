import os, sys, unittest
from pathlib import Path
root = Path(os.environ.get("REFRACT_DIR", Path.home()/"airbridge-refract/upstream"))
sys.path[:0] = [str(root), str(Path(__file__).resolve().parents[1]/"scripts")]
from j71_check import profile, check_tree

@unittest.skipUnless((root / 'tools/devicetree_parse.py').exists(), "requires pinned Refract")
class Board(unittest.TestCase):
    def test_j71_profile(self):
        from ports.ipsw_sources import ipsw_for
        from core import target
        t = profile()
        self.assertEqual(t["device"]["product"], "iPad4,1")
        self.assertEqual(t["device"]["model"], "j71ap")
        self.assertEqual(t["derived"]["native_dt"], "j71-16H88/DeviceTree.jsonc")
        self.assertEqual(ipsw_for("j71", "16H88"), t["native"]["ipsw"])
        self.assertNotIn("baseband", t["features"])
        self.assertIn("baseband", target.load("j72-ios13")["features"])
        self.assertTrue(t["experimental"])
        self.assertEqual(t["default_placement"], "new")

    def tree(self, board="J71AP", data=4, cellular=False):
        from tools.devicetree_parse import parse
        from tools.devicetree_repack import repack
        def prop(name, value):
            return dict(name=name, value=value, length=len(value)+1)
        def volume(label, number):
            return [prop("name",label), prop("vol.fs_name",label),
                    prop("vol.fs_spec",f"/dev/disk0s1s{number}")]
        fstab = [prop("name","fstab"), volume("System",3), volume("Data",data)]
        if cellular:
            fstab.append(volume("Baseband-Data",5))
        tree = {"device-tree":[prop("name","device-tree"), prop("model",board),
                               [prop("name","filesystems"), fstab]]}
        return parse(repack(tree))

    def test_roundtrip(self):
        self.assertEqual(check_tree(self.tree())["model"], "J71AP")
        for bad in (self.tree("J72AP"),self.tree(data=2),self.tree(cellular=True)):
            with self.assertRaises(ValueError):
                check_tree(bad)
