"""Exercise upstream KC patch chain in CI without USB, IM4M, rootfs or device state.
No Apple binaries are included in the report. This does not produce a bootable image.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--report", required=True, type=Path)
    args = p.parse_args()
    root, report = args.source.resolve(), args.report.resolve()
    report.parent.mkdir(parents=True, exist_ok=True)
    os.chdir(root)
    sys.path.insert(0, str(root))
    os.environ["REFRACT_DEVICE"] = "j72"
    import refract_deps
    refract_deps.prepend_sys_path()
    from core import target, patch
    from core.context import Context
    from core.tools import Tools
    target.use("j72")
    result = {"target": "j72-ios13", "bootable": False, "steps": [], "success": False}
    try:
        with tempfile.TemporaryDirectory(prefix="airbridge-kc-") as work:
            ctx = Context("j72-ios13", workdir=work)
            ctx.tools = Tools(ctx)
            selected = patch.select(ctx.t)["kc"]
            base = next(p for p in selected if p.role == "base")
            chain = [base] + [p for p in selected if p.role == "transform"]
            art = None
            try:
                for stage in chain:
                    print("KC:", stage.id, flush=True)
                    art = stage.apply(ctx) if art is None else stage.apply(ctx, art)
                    out = Path(art)
                    if not out.is_file() or not out.stat().st_size:
                        raise RuntimeError(f"{stage.id}: missing output")
                    with out.open("rb") as f:
                        digest = hashlib.file_digest(f, "sha256").hexdigest()
                    result["steps"].append({"patch": stage.id, "bytes": out.stat().st_size, "sha256": digest})
                result["success"] = True
            finally:
                ctx.close_source_mounts()
    finally:
        report.write_text(json.dumps(result, indent=2) + "\n")
if __name__ == "__main__":
    main()
