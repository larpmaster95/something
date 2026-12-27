"""Merge J71 settings with stock iPadOS 13.7 model configuration directories locally.
Requires the pinned Refract source at REFRACT_DIR. No USB or system writes.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile
from j71_resources import (native_resources, convert_configs, process_image,
                           copy_data, read_plist, THERMAL_OUT)

GROUPS = ("Library/Audio/Tunings",
          "System/Library/Frameworks/MediaToolbox.framework",
          "System/Library/PrivateFrameworks/ACTFramework.framework")
MEMORY = "System/Library/LaunchDaemons/com.apple.jetsamproperties.J71.plist"
CAMERA = GROUPS[1] + "/J71/AVCaptureSession.plist"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


TOUCH = "usr/share/firmware/multitouch/J71.mtprops"


def stage_inputs(native, staging):
    from patches.device.s5l8960x.ios13.rootfs.model_files import OSCAR
    inputs = {}
    for name in (TOUCH, OSCAR):
        source = native / name
        if source.is_symlink() or not source.is_file() or not source.stat().st_size:
            raise ValueError(f"Missing or invalid native input resource {name}")
        copy_data(source, staging / name)
        inputs[name] = digest(source)
        if digest(staging / name) != inputs[name]:
            raise ValueError(f"Native input copy mismatch {name}")
    return inputs


def merge_inputs(stock, staging, dest, inputs, report):
    # Follow Refract's copy-if-missing policy. Preserve stock bytes on collision.
    decisions = {}
    for name, native_hash in inputs.items():
        path = stock / name
        present = path.exists()
        if path.is_symlink() or (present and (not path.is_file() or not path.stat().st_size)):
            raise ValueError(f"Invalid stock input resource {name}")
        source = path if present else staging / name
        expected = digest(path) if present else native_hash
        copy_data(source, dest / name)
        if digest(dest / name) != expected:
            raise ValueError(f"Input copy mismatch {name}")
        if present:
            report["unchanged_stock_files"] += 1
        else:
            report["additions"][name] = expected
        decisions[name] = dict(source_build="17H35" if present else "16H88",
                               selected_sha256=expected, native_sha256=native_hash)
        print(name, "preserved from 17H35" if present else "added from 16H88")
    report["input_resources"] = decisions


WIFI = "usr/share/firmware/wifi/4324b5"


def stage_wifi(native, staging):
    # Read just the shared A7 radio data. No daemons or launch configuration.
    folder = native / WIFI
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Missing native BCM4324B5 directory")
    files = {}
    seen = set()
    for source in sorted(folder.rglob("*")):
        if source.is_symlink():
            raise ValueError(f"Unexpected Wi-Fi link: {source}")
        if source.is_dir():
            continue
        name = source.relative_to(native).as_posix()
        if not source.is_file() or name.casefold() in seen:
            raise ValueError(f"Invalid Wi-Fi resource: {name}")
        seen.add(name.casefold())
        copy_data(source, staging / name)
        files[name] = digest(source)
        if digest(staging / name) != files[name]:
            raise ValueError(f"Wi-Fi resource mismatch: {name}")
    if not files:
        raise ValueError("Empty native Wi-Fi folder")
    return files


def merge_wifi(stock, staging, dest, files, report):
    # Never mix 12.x and 13.x data in the same chipset directory.
    current = stock / WIFI
    if current.is_symlink() or (current.exists() and not current.is_dir()):
        raise ValueError("Invalid stock Wi-Fi directory")
    present = current.is_dir()
    selected = stage_wifi(stock, dest) if present else files
    if present:
        report["unchanged_stock_files"] += len(selected)
    else:
        for name, sha in files.items():
            copy_data(staging / name, dest / name)
            if digest(dest / name) != sha:
                raise ValueError(f"Wi-Fi output mismatch: {name}")
        report["additions"].update(files)
    report["wifi"] = dict(chipset="4324b5", source_build="17H35" if present else "16H88",
                          files=selected, runtime_verified=False, loader_included=False)
    print("Wi-Fi resource files:", len(selected), "from", report["wifi"]["source_build"])


LOADER = "usr/libexec/wifiFirmwareLoaderLegacy"
LOADER_CONFIG = "System/Library/LaunchDaemons/com.apple.wifiFirmwareLoaderLegacy.plist"
BLUE_TOOL = "usr/sbin/BlueTool"
BT_SERVICE = "usr/sbin/bluetoothd"


def stage_radio_tools(native, staging):
    """Read stock files only. No changes to signed bytes or service registration."""
    config = read_plist(native / LOADER_CONFIG)
    argv = config.get("ProgramArguments") or []
    program = config.get("Program") or (argv[0] if argv else "")
    if program != "/" + LOADER or not config.get("Label"):
        raise ValueError("Unexpected Wi-Fi loader configuration")
    records = {}
    for name in (LOADER, LOADER_CONFIG, BLUE_TOOL, BT_SERVICE):
        path = native / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Invalid radio input {name}")
        records[name] = digest(path)
        if name != BT_SERVICE:
            copy_data(path, staging / name)
    return records


def merge_radio_tools(stock, staging, dest, records, report):
    # Keep any existing 13.7 service. Never mix a loader with a different plist.
    occupied = [(stock / n).exists() or (stock / n).is_symlink()
                for n in (LOADER, LOADER_CONFIG)]
    selected = [] if any(occupied) else [LOADER, LOADER_CONFIG]
    if not (stock / BLUE_TOOL).exists() and not (stock / BLUE_TOOL).is_symlink():
        selected.append(BLUE_TOOL)
    for name in selected:
        target = dest / name
        copy_data(staging / name, target)
        target.chmod(0o644 if name == LOADER_CONFIG else 0o755)
        if digest(target) != records[name]:
            raise ValueError(f"Radio file copy mismatch: {name}")
        report["additions"][name] = records[name]
    report["wifi"].update(loader_included=LOADER in selected, service_registered=False)
    report["bluetooth"] = dict(tool_added=BLUE_TOOL in selected,
                               native_service_sha256=records[BT_SERVICE],
                               service_replaced=False, runtime_verified=False)
    print("Stock radio files added:", selected, "Bluetooth service unchanged")


def stage_regulatory(native, staging):
    from patches.device.s5l8960x.ios13.rootfs.model_files import IMAGES
    from patches.shared.impl.rootfs.regulatory_image import names
    light, dark = names("J71")
    selected = {}
    for basename in (light, dark):
        name = IMAGES + "/" + basename
        path = native / name
        if basename == dark and not path.exists():
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing J71 regulatory image: {name}")
        with path.open("rb") as stream:
            if stream.read(8) != bytes.fromhex("89504e470d0a1a0a"):
                raise ValueError(f"Invalid image: {name}")
        copy_data(path, staging / name)
        selected[name] = digest(path)
    return selected


def write_archive(archive, merged, report):
    # Normalize ZIP timestamps and permissions for repeatable local builds.
    with zipfile.ZipFile(archive, "x") as z:
        for name in sorted(report["additions"]):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = (0o100755 if name in (LOADER, BLUE_TOOL) else 0o100644) << 16
            z.writestr(item, (merged / name).read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as z:
        if z.namelist() != sorted(report["additions"]):
            raise ValueError("Unexpected archive layout")
        for item in z.infolist():
            if hashlib.sha256(z.read(item)).hexdigest() != report["additions"][item.filename]:
                raise ValueError(f"Unexpected contents: {item.filename}")
    report["archive_sha256"] = digest(archive)
    report["archive_bytes"] = archive.stat().st_size


def verify_local(folder, reference):
    # Compare a local package with a separate GitHub Actions report, without downloading.
    expected = json.loads(reference.read_text())
    if (expected.get("board"), expected.get("product"), expected.get("build"),
        expected.get("bootable")) != ("J71AP", "iPad4,1", "17H35", False):
        raise ValueError("Expected a J71AP resource report for 17H35")
    archive = folder / "J71-settings.zip"
    if digest(archive) != expected["archive_sha256"]:
        raise ValueError("Local archive differs from the reference")
    with zipfile.ZipFile(archive) as z:
        if not expected["additions"] or z.namelist() != sorted(expected["additions"]):
            raise ValueError("Wrong file list")
        for name, sha in expected["additions"].items():
            if hashlib.sha256(z.read(name)).hexdigest() != sha:
                raise ValueError(f"Archive entry mismatch: {name}")
    print("Verified", len(expected["additions"]), "resource files offline.")


def merge(stock, delta, dest):
    # Include stock sibling models, never framework executables or launch services.
    for group in GROUPS:
        parent = stock / group
        if not parent.is_dir():
            raise ValueError(f"Missing 13.7 resource parent {group}")
        for model in sorted(parent.iterdir()):
            if model.name.startswith("J") and model.name[1:].isdigit() and model.is_dir():
                copy_data(model, dest / group / model.name)
    for name in (MEMORY, THERMAL_OUT):
        path = stock / name
        for item in sorted(path.parent.glob(path.name.replace("J71", "J[0-9]*"))):
            if item.is_file():
                copy_data(item, dest / item.relative_to(stock))
    before = {p.relative_to(dest): digest(p) for p in dest.rglob("*") if p.is_file()}
    names = {str(p).casefold() for p in before}
    added = {}
    for p in sorted(delta.rglob("*")):
        if not p.is_file():
            continue
        name = p.relative_to(delta).as_posix()
        if name not in (MEMORY, THERMAL_OUT) and not any(name.startswith(g + "/J71/") for g in GROUPS):
            raise ValueError(f"Unexpected model file {name}")
        if name.casefold() in names or (stock / name).exists():
            raise ValueError(f"Destination conflict {name}")
        names.add(name.casefold())
        copy_data(p, dest / name)
        added[name] = digest(dest / name)
        if added[name] != digest(p):
            raise ValueError(f"Copy mismatch {name}")
    for name, sha in before.items():
        if digest(dest / name) != sha:
            raise ValueError(f"Stock configuration changed {name}")
    for group in GROUPS:
        if not any(n.startswith(group + "/J71/") for n in added):
            raise ValueError(f"Empty J71 group {group}")
    if read_plist(dest / MEMORY)["Version4"]["PListDevice"]["MemoryCapacity"] != "1024":
        raise ValueError("Incorrect memory class")
    cameras = read_plist(dest / CAMERA)["AVCaptureDevices"]
    if {c["position"] for c in cameras if c.get("mediaType") == "vide" and c.get("MultiStream")} != {1, 2}:
        raise ValueError("Incomplete camera settings")
    read_plist(dest / THERMAL_OUT)
    return dict(board="J71AP", product="iPad4,1", build="17H35", bootable=False,
                scope="model configuration, input and stock radio resources only",
                unchanged_stock_files=len(before), additions=added)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--ipsw-dir", type=Path)
    mode.add_argument("--download", action="store_true", help="download 6.66 GB from Apple")
    parser.add_argument("--out", type=Path, default=Path("j71-resources"))
    mode.add_argument("--verify", type=Path, metavar="REPORT", help="check an existing output against integration.json without downloading")
    args = parser.parse_args()
    if args.verify:
        return verify_local(args.out, args.verify)
    sys.path.insert(0, os.environ.get("REFRACT_DIR", str(Path.home() / "airbridge-refract/upstream")))
    from core import target
    specs = target.load("j72-ios13")["source_profiles"]
    if (specs["j72"]["build"], specs["j96"]["build"]) != ("16H88", "17H35"):
        raise ValueError("Unexpected firmware release")
    if args.out.exists() or args.out.is_symlink():
        parser.error("Select a new directory with --out")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as work:
        delta, result = Path(work) / "delta", Path(work) / "result"
        result.mkdir()
        merged = result / "settings"
        staging = Path(work) / "inputs"

        def prepare(source):
            inputs = stage_inputs(source, staging)
            inputs.update(stage_regulatory(source, staging))
            return native_resources(source, delta), inputs, stage_wifi(source, staging), stage_radio_tools(source, staging)

        native, inputs, wifi, radio = process_image(specs["j72"], prepare, args.ipsw_dir)

        def combine(stock):
            convert_configs(native, stock, delta)
            report = merge(stock, delta, merged)
            merge_inputs(stock, staging, merged, inputs, report)
            merge_wifi(stock, staging, merged, wifi, report)
            merge_radio_tools(stock, staging, merged, radio, report)
            return report

        report = process_image(specs["j96"], combine, args.ipsw_dir)
        archive = result / "J71-settings.zip"
        write_archive(archive, merged, report)
        (result / "integration.json").write_text(json.dumps(report, indent=2) + "\n")
        verify_local(result, result / "integration.json")
        result.rename(args.out)
        print("Merged", len(report["additions"]), "J71 files. Preserved",
              report["unchanged_stock_files"], "stock settings. No boot image created.")


if __name__ == "__main__":
    main()
