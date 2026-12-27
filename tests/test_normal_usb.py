"""Normal USB identification must run without a Refract checkout or privilege changes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

launcher = Path(__file__).resolve().parents[1] / "scripts/device.sh"


class NormalUSB(unittest.TestCase):
    def call(self, *args, **settings):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            commands = {
                "idevice_id": 'printf "%b" "$DEVICES"',
                "ideviceinfo": """
case "${!#}" in
    ProductType) echo iPad4,1 ;;
    HardwareModel) echo "$BOARD" ;;
    ProductVersion) echo 12.5.8 ;;
    BuildVersion) echo 16H88 ;;
    TotalDataAvailable) echo 5190000000 ;;
    *) exit 1 ;;
esac""",
                "sudo": 'touch "$MARKER"; exit 90',
            }
            for name, body in commands.items():
                path = root / name
                path.write_text("#!/bin/bash\n" + body + "\n")
                path.chmod(0o755)
            marker = root / "sudo-attempt"
            env = dict(os.environ, PATH=tmp + ":" + os.environ["PATH"],
                       REFRACT_DIR=str(root / "missing"), MARKER=str(marker),
                       DEVICES="private-identifier", BOARD="j71ap")
            env.update(settings)
            result = subprocess.run(["bash", str(launcher), "identify", *args],
                                    capture_output=True, text=True, env=env, timeout=10)
            self.assertFalse(marker.exists())
            self.assertNotIn("private-identifier", result.stdout + result.stderr)
            return result

    def test_wifi(self):
        result = self.call("--normal")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("J71AP", result.stdout)
        self.assertIn("5.19 GB", result.stdout)

    def test_fail_closed(self):
        for case in ({"BOARD": "j72ap"}, {"DEVICES": ""}, {"DEVICES": "first\nsecond"}):
            with self.subTest(case=case):
                self.assertNotEqual(self.call("--normal", **case).returncode, 0)
        self.assertEqual(self.call("--typo").returncode, 2)
