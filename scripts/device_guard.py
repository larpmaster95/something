"""Local-only guard and volume planner for pinned upstream. No device writes."""
import argparse

import os
from pathlib import Path
import re
import subprocess
import sys

def parse_dfu(text):
    fields = dict((k.lower(), v.strip().lower()) for k, v in
                  re.findall(r"(?m)^([A-Za-z0-9_]+):\s*([^\r\n]+)", text))
    # libirecovery prints PRODUCT and MODEL for known device IDs.
    if fields.get("mode") != "dfu":
        raise ValueError("Expected DFU mode (not recovery or normal iOS).")
    product, model = fields.get("product"), fields.get("model")
    if product != "ipad4,2" or model != "j72ap":
        raise ValueError(f"Unsupported/unidentified device: PRODUCT={product}, MODEL={model}. Expected iPad4,2/J72AP.")
    return True

def plan_from_state(state, live, free):
    if not live:
        raise ValueError("Fresh APFS identification required; reconnect in DFU and identify again.")
    native = live.get("1", live.get(1, {}))
    if native.get("build") != "16H88":
        raise ValueError("Original System volume is not verified iOS 12.5.8 (16H88).")
    if not state.get("device_id"):
        raise ValueError("No device identity in upstream state.")
    used = {int(k) for k in live}
    pair = free(state, live, 2)
    if len(pair) != 2 or len(set(pair)) != 2 or any(n <= 2 or n in used for n in pair):
        raise ValueError("No safe pair of unused volumes.")
    return f"{pair[0]}/{pair[1]}"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=("dfu", "plan"))
    p.add_argument("upstream", type=Path)
    args = p.parse_args()
    root = args.upstream.resolve()
    sys.path.insert(0, str(root))
    os.environ["REFRACT_DEVICE"] = "j72"
    os.chdir(root)
    import refract_deps
    refract_deps.prepend_sys_path()
    from core import target
    target.use("j72")
    if args.action == "dfu":
        from core.context import Context
        ctx = Context("j72-ios13")
        r = subprocess.run([ctx.tool("irecovery"), "-q"], capture_output=True, text=True, timeout=15)
        if r.returncode:
            raise ValueError("irecovery could not see the iPad. Check USB and DFU.")
        parse_dfu(r.stdout)
        print("Verified J72 (iPad4,2) in DFU.")
    else:
        from core import slots, slots_cli
        state = slots_cli._state()
        print(plan_from_state(state, slots.current_identification(state), slots.free_slices))
if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
