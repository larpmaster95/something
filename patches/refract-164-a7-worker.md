# Refract #164 — A7 native worker dependency propagation and diagnostics

Base: CelestialSayuki/refract@50c732c0a6e9589903c11c9ae3d3cdecca401238.

The issue report ends with CalledProcessError from family_port, not the original worker exception. The patch addresses a concrete host-side gap (repo-local dependencies are not inherited through sys.path by fresh Python subprocesses), checks NumPy during setup and doctor, and writes the original worker error to family-port-error.txt. It does not disable validation, change driver offsets, modify the device, or claim to fix an unidentified kernel error.

## Apply to Refract

From a clean checkout of the upstream revision, with this repository cloned separately:

```sh
git apply --check /path/to/something/patches/refract-164-a7-worker.patch
git apply /path/to/something/patches/refract-164-a7-worker.patch
.venv/bin/python -m unittest discover -s tests -p test_a7_worker_diagnostics.py -v
.venv/bin/python tools/host/doctor.py --target j71-ios13
```

If host dependency checks fail, repair the reported host dependency before attempting a new device operation.

## Offline regression using the previously generated input (iPadOS 13)

If the failed build still contains build/systems/13/kc.native_drivers/kernel.stats.raw, a separate output directory allows the same failing worker to be checked without running the installer or touching the iPad:

```sh
out=$(mktemp -d)
REFRACT_BOARD=j71 REFRACT_PORT=patches.device.s5l8960x.ios13.kc.native \
  .venv/bin/python -m patches.lib.epitaxy.classes.family_port \
  --input build/systems/13/kc.native_drivers/kernel.stats.raw --out "$out"
```

Review the terminal output and, if present, "$out/family-port-error.txt". Redact personal paths before sharing logs. For the normal iPadOS 14/15 build the worker report is in the native subdirectory of the corresponding kc.native_drivers work directory. Never treat an unsuccessful validation as a successful build.

## Verification

- Patch applies cleanly to the relevant source files at the stated upstream revision.
- 5 offline unit tests passed using Python 3.12 on Linux, including the fresh-process dependency regression.
- Changed Python files compile and git diff --check passes.
- No actual firmware synthesis, macOS hardware test, iPad installation or GitHub Actions run was performed. The original issue's precise root cause remains unconfirmed until the full worker error is obtained.
