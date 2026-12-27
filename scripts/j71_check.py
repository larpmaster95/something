"""Offline iPad4,1 bring-up. No USB, installation, signing or device state."""
from pathlib import Path
import argparse, hashlib, json, os, sys, tempfile, ssl

def profile():
    from core import target
    from ports import ipsw_sources
    ipsw_sources.FAMILY["j71"] = "iPad_64bit"
    # Use the Air hardware family, with the Wi-Fi-only feature set from mini 2.
    t = target.load("j72-ios13")
    t.update(name="j71-ios13", experimental=True, default_placement="new",
             features=target.ports("j85")["ios13"]["features"])
    dev = t["device"]
    dev.update(id="j71", model="j71ap", product="iPad4,1", touch="multi-touch,j71")
    for key in ("product_id", "cl_platform"):
        dev.pop(key, None)  # never inherit unverified J72 identifiers
    t["native"]["profile"] = "j71"
    t["source_profiles"]["j71"] = t["source_profiles"].pop("j72")
    t["derived"]["native_dt"] = "j71-16H88/DeviceTree.jsonc"
    t["derived"].pop("j72_kernel12", None)
    t["derived"]["j71_kernel12"] = "j71-16H88/kernel.raw"
    t["mounts"].update(system_b=3, data_b=4)  # synthetic test fixture only
    t.pop("ramdisk_dir", None)
    if "baseband" in t["features"] or "baseband" in t["slices"]:
        raise ValueError("Cellular settings detected")
    return t

def fingerprint(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def check_tree(tree):
    from patches.lib.devicetree import props, find_node_by_path
    root = tree["device-tree"]
    meta = props(root)
    # Apple's model is the product. The board is a separate compatible token.
    def one(name):
        values = [p.get("value") for p in root if isinstance(p, dict) and p.get("name") == name]
        if len(values) != 1 or not isinstance(values[0], str):
            raise ValueError(f"Missing or ambiguous root {name}")
        return values[0]

    if one("model") != "iPad4,1":
        raise ValueError(f"Unexpected product: {meta.get('model')!r}")
    tokens = one("compatible").replace(r"\x00", "\0").casefold().split("\0")
    boards = [t for t in tokens if t.endswith("ap") and t.startswith("j")]
    if boards != ["j71ap"]:
        raise ValueError(f"Unexpected compatible list: {tokens!r}")
    fstab = find_node_by_path(root, ["filesystems","fstab"]) or []
    entries = [props(n) for n in fstab if isinstance(n,list)]
    volumes = {}
    for entry in entries:
        name = entry.get("vol.fs_name")
        if name is None:
            continue
        if name in volumes:
            raise ValueError(f"Duplicate volume name: {name}")
        volumes[name] = entry.get("vol.fs_spec")
    if "Baseband-Data" in volumes or volumes.get("System") != "/dev/disk0s1s3" or volumes.get("Data") != "/dev/disk0s1s4":
        raise ValueError("Unexpected test fstab: " + str(volumes))
    return {"model":meta.get("model"), "board":boards[0], "test_volumes":volumes,
            "product_id":props(find_node_by_path(root,["product"]) or []).get("product-id")}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=Path.home()/"airbridge-refract/upstream")
    p.add_argument("--report",type=Path,default=Path("reports/j71.json"))
    args=p.parse_args()
    root, report=args.source.resolve(),args.report.resolve()
    report.parent.mkdir(parents=True,exist_ok=True)
    os.chdir(root)
    sys.path.insert(0,str(root))
    import refract_deps
    refract_deps.prepend_sys_path()
    from core import firmware, patch
    from core.context import Context
    from core.tools import Tools
    from tools.devicetree_parse import parse
    from tools.fetch_checkra1n import ssl_context
    if ssl_context().verify_mode != ssl.CERT_REQUIRED:
        raise RuntimeError("CA bundle unavailable. Set SSL_CERT_FILE before retrying.")
    result=dict(target="j71-ios13",bootable=False,scope="offline dt and kc only",synthetic_volumes=True,rootfs_built=False,success=False,steps=[])
    try:
        with tempfile.TemporaryDirectory(prefix="j71-") as work:
            ctx=Context(profile(),workdir=work)
            ctx.tools=Tools(ctx)
            selection=patch.select(ctx.t)
            if any(p.feature=="baseband" for group in selection.values() for p in group):
                raise ValueError("Cellular patch in Wi-Fi build")
            # The upstream A7 engine uses J72 symbol offsets. Prove kernel parity first.
            j71=firmware.get("j71-16H88/kernel.raw")
            j72=firmware.get("j72-16H88/kernel.raw")
            result["kernel_match"]=fingerprint(j71)==fingerprint(j72)
            if not result["kernel_match"]:
                raise ValueError("J71 and J72 kernel bytes differ. Independent offset audit required.")
            print("J71/J72 native kernel parity confirmed",flush=True)
            for layer in ("dt","kc"):
                stages=selection[layer]
                base,=[s for s in stages if s.role=="base"]
                art=None
                for stage in [base]+[s for s in stages if s.role=="transform"]:
                    print("J71",stage.id,flush=True)
                    art=stage.apply(ctx) if art is None else stage.apply(ctx,art)
                    path=Path(art)
                    if not path.stat().st_size:
                        raise ValueError("Empty output from "+stage.id)
                    result["steps"].append(dict(name=stage.id,sha256=fingerprint(path)))
                if layer=="dt":
                    result["tree"]=check_tree(parse(path.read_bytes()))
                    print("J71 DeviceTree round trip passed",flush=True)
            if not any(s["name"]=="kc.a7_kexts" for s in result["steps"]):
                raise ValueError("Missing A7 driver transplant")
            result["success"]=True
            print("J71 offline checks passed. Hardware boot remains unverified.")
    finally:
        report.write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":
    main()
