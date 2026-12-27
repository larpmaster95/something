"""Build J71 Wi-Fi model resources offline. No USB, executable patches or installation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import ssl
import sys
import tempfile
import zipfile
from types import SimpleNamespace

THERMAL = "System/Library/Watchdog/ThermalMonitor.bundle/J71AP.bundle/Info.plist"
THERMAL_OUT = "System/Library/ThermalMonitor/J71AP-Info.plist"
VERSION = "System/Library/CoreServices/SystemVersion.plist"


def read_plist(path):
    value = plistlib.loads(path.read_bytes())
    if not isinstance(value, dict) or not value:
        raise ValueError(f"Invalid configuration {path}")
    return value


def save(root, name, obj):
    dest = root / name
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_bytes(plistlib.dumps(obj, fmt=plistlib.FMT_BINARY, sort_keys=False))
    if read_plist(dest) != obj:
        raise ValueError(f"Configuration did not round-trip: {name}")


def copy_data(src, dst):
    if src.is_symlink():
        raise ValueError(f"Unexpected link: {src}")
    if src.is_dir():
        dst.mkdir(parents=True, exist_ok=True)
        for item in src.iterdir():
            copy_data(item, dst / item.name)
    elif src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == ".plist":
            plistlib.loads(src.read_bytes())
        shutil.copyfile(src, dst)
    else:
        raise ValueError(f"Missing resource: {src}")


def native_resources(native, output):
    from patches.device.s5l8960x.ios13.rootfs.model_files import ModelFiles
    from patches.device.s5l8960x.ios13.rootfs.camera_config import RELATIVE
    from patches.shared.impl.rootfs.jetsam import PLIST
    ctx = SimpleNamespace(t={"device": {"model": "j71ap"}})
    mappings = {item.source.removeprefix("device_s1:"): item.dest
                for item in ModelFiles().items_for(ctx) if item.source.startswith("device_s1:")}
    directories = ("Library/Audio/Tunings/J71",
                   "System/Library/Frameworks/MediaToolbox.framework/J71",
                   "System/Library/PrivateFrameworks/ACTFramework.framework/J71")
    memory = PLIST.format("J71")
    if mappings.get(THERMAL) != THERMAL_OUT or mappings.get(memory) != memory:
        raise ValueError("Unexpected J71 resource mapping")
    for name in directories:
        if mappings.get(name) != name or not (native / name).is_dir():
            raise ValueError(f"Missing J71 resource directory: {name}")
        copy_data(native / name, output / name)
    save(output, THERMAL_OUT, read_plist(native / THERMAL))
    return read_plist(native / memory), read_plist(native / RELATIVE.format("J71"))


def convert_configs(native, template, output):
    from patches.shared.impl.rootfs import jetsam
    from patches.device.s5l8960x.ios13.rootfs import camera_config as camera
    memory, capture = native
    table = jetsam.compose(memory, read_plist(template / jetsam.PLIST.format("J81")))
    save(output, jetsam.PLIST.format("J71"), table)
    config = camera.convert(capture, read_plist(template / camera.RELATIVE.format("J81")))
    save(output, camera.RELATIVE.format("J71"), config)


def process_image(spec, operation, local):
    from core import dmg, ipsw_download
    from ports.ipsw_sources import SOURCES
    from tools.fetch_checkra1n import ssl_context
    with tempfile.TemporaryDirectory(prefix="airbridge-image-") as temp:
        folder = Path(temp)
        name = spec["ipsw"]
        info = SOURCES[name]
        archive = (local or folder) / name
        if local is None:
            if ssl_context().verify_mode != ssl.CERT_REQUIRED:
                raise RuntimeError("CA bundle unavailable")
            ipsw_download.fetch(str(archive), **info)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != info["sha256"]:
                raise ValueError(f"Unexpected SHA-256 for {name}")
        image = folder / "source.dmg"
        with zipfile.ZipFile(archive) as z, z.open(spec["rootfs_entry"]) as src, image.open("xb") as dest:
            shutil.copyfileobj(src, dest, 8 << 20)
        point = folder / "mnt"
        source = Path(dmg.attach(image, point, verify=True))
        try:
            if read_plist(source / VERSION)["ProductBuildVersion"] != spec["build"]:
                raise ValueError(f"Incorrect source build for {name}")
            print("Verified read-only input", name, flush=True)
            return operation(source)
        finally:
            dmg.detach(point)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ipsw-dir", type=Path, help="directory with both original IPSWs")
    mode.add_argument("--download", action="store_true", help="fetch 6.66 GB from Apple")
    parser.add_argument("--out", type=Path, default=Path("j71-resources"))
    args = parser.parse_args()
    sys.path.insert(0, os.environ.get("REFRACT_DIR", str(Path.home() / "airbridge-refract/upstream")))
    from core import target
    output = args.out.resolve()
    if output.exists():
        parser.error("Choose a new output folder")
    output.parent.mkdir(parents=True, exist_ok=True)
    specs = target.load("j72-ios13")["source_profiles"]
    if (specs["j72"]["build"], specs["j96"]["build"]) != ("16H88", "17H35"):
        raise ValueError("Unexpected upstream builds")
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        root = Path(work) / "resources"
        root.mkdir()
        native = process_image(specs["j72"], lambda p: native_resources(p, root), args.ipsw_dir)
        process_image(specs["j96"], lambda p: convert_configs(native, p, root), args.ipsw_dir)
        hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in sorted(root.rglob("*")) if p.is_file()}
        manifest = dict(board="J71AP", builds=["16H88", "17H35"], bootable=False,
                        scope="model resources only", files=hashes)
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
        root.rename(output)
        print(f"Built {len(hashes)} model resource files. No device accessed.")


if __name__ == "__main__":
    main()
