"""J71 Wi-Fi hardware port for Refract 1.0.2, used by the offline builder.

Register the device, port and resource list in the build process only.
Do not modify upstream boot code, USB handling, slot state or installation guards.
"""
from copy import deepcopy
from types import ModuleType, SimpleNamespace
import sys

BOARD = "j71"
PRODUCT = "iPad4,1"
MODEL = "j71ap"


def candidate():
    from devices.j72 import DEVICE as air
    from ports.j72 import PORTS as cellular
    from ports.j85 import PORTS as wifi
    from patches.device.j72.donor_whitelist import WHITELIST as source

    device = deepcopy(air)
    device.update(id=BOARD, name="iPad Air Wi-Fi", product=PRODUCT,
                  model=MODEL, touch="multi-touch,j71")
    # Avoid borrowing unverified identifiers from the cellular variant.
    for key in ("product_id", "cl_platform"):
        device.pop(key, None)
    device["native"]["profile"] = BOARD
    device["donor_whitelist"] = "patches.device.j71.donor_whitelist"

    port = deepcopy(cellular["ios13"])
    port.update(experimental=True, default_placement="new",
                features=deepcopy(wifi["ios13"]["features"]))
    port["derived"]["native_dt"] = "j71-16H88/DeviceTree.jsonc"
    port["derived"].pop("j72_kernel12", None)
    port["derived"]["j71_kernel12"] = "j71-16H88/kernel.raw"

    paths = tuple(p.replace("J72", "J71")
                  for p in source["ios13"]
                  if "baseband" not in p.casefold())
    return device, {"ios13": port}, {"ios13": paths}


def register():
    from ports import ipsw_sources
    device, ports, whitelist = candidate()
    for name, attribute, value in (
        ("devices.j71", "DEVICE", device),
        ("ports.j71", "PORTS", ports),
        ("patches.device.j71.donor_whitelist", "WHITELIST", whitelist),
    ):
        module = ModuleType(name)
        setattr(module, attribute, value)
        sys.modules[name] = module
    ipsw_sources.FAMILY[BOARD] = "iPad_64bit"


def profile():
    from core import target
    register()
    info = target.load("j71-ios13")
    if info["device"]["model"] != MODEL or info["device"]["product"] != PRODUCT:
        raise ValueError("Unexpected board")
    if "baseband" in info["features"] or "baseband" in info["slices"]:
        raise ValueError("Cellular settings detected")
    if not info["experimental"] or info["default_placement"] != "new":
        raise ValueError("Missing experimental/new-volume flags")
    return info


def rootfs_plan(info, selection=None):
    """Resolve upstream resource declarations for J71 without executing overlays."""
    from core import donors, target
    from patches.device.s5l8960x.ios13.rootfs.model_files import ModelFiles
    from patches.device.s5l8960x.ios13.rootfs.wifi_firmware import WifiFirmware
    from patches.device.s5l8960x.ios13.rootfs.bluetooth_userland import BluetoothUserland
    from patches.device.s5l8960x.ios13.rootfs.camera_config import CameraConfig
    from core.overlay import SourceOverlay
    selected = selection if selection is not None else {"rootfs": [ModelFiles(), WifiFirmware(), BluetoothUserland(), CameraConfig()]}
    whitelist = donors.whitelist("j71")
    paths = []
    ctx = SimpleNamespace(t=info)
    for item in selected["rootfs"]:
        if item.feature == "baseband":
            raise ValueError("Cellular resource selected")
        if item.id not in {"rootfs.model_files", "rootfs.wifi_firmware", "rootfs.bluetooth_userland", "rootfs.camera_config"}:
            continue
        if not isinstance(item, SourceOverlay):
            raise ValueError("Unexpected resource declaration type")
        for entry in item.items_for(ctx):
            src = entry.source
            if src.startswith("device_s1:"):
                native = src.removeprefix("device_s1:")
                if not any(native == p or native.startswith(p + "/") for p in whitelist):
                    raise ValueError(f"Resource missing from J71 inventory: {native}")
            if "J72" in (src + entry.dest) or "baseband" in (src + entry.dest).casefold():
                raise ValueError("Cellular resource leaked into Wi-Fi plan")
            paths.append(dict(patch=item.id, source=src, destination=entry.dest,
                              operation=entry.op))
    for required in ("rootfs.model_files", "rootfs.wifi_firmware", "rootfs.bluetooth_userland", "rootfs.camera_config"):
        if required not in {p["patch"] for p in paths}:
            raise ValueError(f"Missing {required}")
    return dict(board=MODEL, product=PRODUCT, experimental=True,
                rootfs_patches=[p.id for p in selected["rootfs"]],
                resources=paths, snapshot_paths=whitelist,
                cellular_profile_unchanged=target.device("j72")["product"] == "iPad4,2")
