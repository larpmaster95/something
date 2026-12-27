"""AirBridge J71 inventory only. Never calls the boot or install tools."""
import argparse
import ast
import os
from pathlib import Path
import subprocess
import sys

EXPECTED = ("iPad4,1", "J71AP", "12.5.8", "16H88")


def query(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=12)
    except FileNotFoundError:
        raise ValueError(f"Missing {args[0]}. On Arch install libimobiledevice and usbmuxd.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("USB query timed out. Unlock the iPad and check USB trust.") from None
    if result.returncode or not result.stdout.strip():
        raise ValueError(f"{args[0]} unavailable or no data. Connect one unlocked, trusted iPad and check usbmuxd.")
    return result.stdout.strip()


def inventory(run=query):
    devices = run("idevice_id", "-l").splitlines()
    if len(devices) != 1:
        raise ValueError("Connect exactly one iPad via USB.")
    base = ("ideviceinfo", "-u", devices[0])
    keys = ("ProductType", "HardwareModel", "ProductVersion", "BuildVersion")
    for key, expected in zip(keys, EXPECTED):
        if run(*base, "-k", key).casefold() != expected.casefold():
            raise ValueError(f"{key} mismatch. Expected {expected}. Stopping.")
    print("Verified", *EXPECTED)
    amount = run(*base, "-q", "com.apple.disk_usage", "-k", "TotalDataAvailable")
    if not amount.isdecimal():
        raise ValueError("Cannot verify free data space.")
    print(f"Data space available: {int(amount)/1e9:.2f} GB. No verified J71 installation threshold.")


def audit(root):
    def paths(board, version):
        file = root / "patches" / "device" / board / "donor_whitelist.py"
        tree = ast.parse(file.read_text())
        expr, = [n.value for n in tree.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == "WHITELIST" for t in n.targets)]
        return set(ast.literal_eval(expr)[version])

    air = paths("j72", "ios13")
    wifi = paths("j85", "ios15")
    print("Upstream J71 device and port files:",
          [d for d in ("devices", "ports") if (root / d / "j71.py").is_file()] or "none")
    print("Reference comparison only: J72 iOS 13 vs J85 iOS 15.")
    print("Shared literal paths:", len(air & wifi))
    for path in sorted(air - wifi):
        kind = "board-specific" if "J72" in path else "J72-only"
        print(kind, path)
    # Historical ls -ld observations only. Never used as a source or install list.
    observed = {
        "Library/Audio/Tunings/J71": "directory",
        "System/Library/Frameworks/MediaToolbox.framework/J71": "directory",
        "System/Library/LaunchDaemons/com.apple.jetsamproperties.J71.plist": "file, 42454 bytes",
        "System/Library/PrivateFrameworks/ACTFramework.framework/J71": "directory",
        "System/Library/Watchdog/ThermalMonitor.bundle/J71AP.bundle/Info.plist": "file, 13315 bytes",
    }
    print("Prior manual observations on one J71AP running 12.5.8 (16H88).")
    print("This command does not inspect the connected device's filesystem.")
    for path, kind in observed.items():
        print(f"/{path} ({kind})")
    expected = {p.replace("J72", "J71") for p in air - wifi if "J72" in p}
    print(f"Board path names matched against observations: {len(expected & observed.keys())}/{len(expected)}")
    for missing in sorted(expected - observed.keys()):
        print("Unconfirmed candidate:", missing)
    print("File contents and iPadOS 13.7 boot compatibility remain unverified.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--normal", action="store_true", help="only read product, OS and space over USB")
    mode.add_argument("--offline", action="store_true", help="skip USB inventory")
    args = parser.parse_args()
    root = Path(os.environ.get("REFRACT_DIR", Path.home() / "airbridge-refract/upstream"))
    try:
        if not args.normal:
            audit(root)
        if not args.offline:
            inventory()
            if args.normal:
                print("J71 Wi-Fi identified in normal mode. J71 boot and install are unavailable.")
    except (OSError, ValueError, SyntaxError, KeyError) as e:
        sys.exit(f"Inventory incomplete: {e}")


if __name__ == "__main__":
    main()
