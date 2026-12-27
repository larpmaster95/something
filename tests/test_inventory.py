import contextlib
import io
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from j71_inventory import inventory


class Inventory(unittest.TestCase):
    def simulate(self, **values):
        info = dict(ProductType="iPad4,1", HardwareModel="j71ap", ProductVersion="12.5.8",
                    BuildVersion="16H88", TotalDataAvailable="3140000000", devices="private-id")
        info.update(values)

        def run(*args):
            if args == ("idevice_id", "-l"):
                return info["devices"]
            self.assertEqual(args[:3], ("ideviceinfo", "-u", "private-id"))
            if args[-1] == "TotalDataAvailable":
                self.assertEqual(args[3:-1], ("-q", "com.apple.disk_usage", "-k"))
            else:
                self.assertEqual(args[3:-1], ("-k",))
            return info[args[-1]]

        with contextlib.redirect_stdout(io.StringIO()) as output:
            inventory(run)
        self.assertNotIn("private-id", output.getvalue())
        return output.getvalue()

    def test_storage(self):
        self.assertIn("3.14 GB", self.simulate())

    def test_rejections(self):
        for case in [dict(HardwareModel="J72AP"), dict(ProductType="iPad4,2"),
                     dict(BuildVersion="16H81"), dict(ProductVersion="12.5.7"),
                     dict(devices="a\nb"), dict(devices=""), dict(TotalDataAvailable="?")]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.simulate(**case)
