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

    def tree(self, board="J71AP", data=4, cellular=False, product="iPad4,1"):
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
        tree = {"device-tree":[prop("name","device-tree"), prop("model",product),
                               prop("compatible",board+"\0"+product+"\0AppleARM"),
                               [prop("name","filesystems"), fstab]]}
        return parse(repack(tree))

    def test_roundtrip(self):
        self.assertEqual(check_tree(self.tree())["model"], "iPad4,1")
        for bad in (self.tree("J72AP"), self.tree(product="iPad4,2"), self.tree("J71AP\0J72AP"),self.tree(data=2),self.tree(cellular=True)):
            with self.assertRaises(ValueError):
                check_tree(bad)

    def test_board_identity_is_exact(self):
        for model in ("J71AP-extra", "J72AP", ""):
            tree = self.tree(model)
            tree["device-tree"].append(dict(name="comment", value="J71AP"))
            with self.subTest(model=model), self.assertRaises(ValueError):
                check_tree(tree)
        tree = self.tree()
        tree["device-tree"].insert(0, dict(name="model", value="iPad4,1"))
        with self.assertRaises(ValueError):
            check_tree(tree)

    def test_conflicting_volume(self):
        from patches.lib.devicetree import find_node_by_path
        tree = self.tree()
        table = find_node_by_path(tree["device-tree"], ["filesystems", "fstab"])
        table.insert(1, [dict(name="vol.fs_name", value="Data"),
                         dict(name="vol.fs_spec", value="/dev/disk0s1s2")])
        with self.assertRaises(ValueError):
            check_tree(tree)
