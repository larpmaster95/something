# AirBridge-Refract R1 — J72 boot bring-up

An independent orchestration layer, not a prebuilt IPSW, based on the user's supplied Refract 1.0.2 source archive (Git revision `9fc4f699f9899c92853d9d11a74b252a41afce5f`). Original project: https://github.com/CelestialSayuki/refract (GPL-3.0). The uploaded GitHub ZIP has empty submodule directories; the launcher checks out the actual pinned Git revision so the upstream setup can obtain pinned submodules. This package contains new scripts only, not Apple's firmware or a copy of Refract itself.

## Compatibility and limits

- **Only iPad Air 1 A1475 / iPad4,2 / J72AP** is enabled. A1474 and A1476 are not adapted in the supplied version. Do not override the guard.
- Original OS must be iOS 12.5.8 (16H88). Back up with Apple Devices/iTunes before testing.
- Upstream reports iPadOS 13.7, 14.8, 15.8.8 tested on J72. Start with 13.7.
- Use native Ubuntu 24.04 x86-64 (or a persistent Ubuntu environment with enough storage). Upstream 1.0.2 includes Linux clang/ld64.lld cross compilation with its minimal SDK; no Xcode is necessary for this path.
- WSL2 is experimental; DFU/recovery/ramdisk USB re-enumeration may fail. Native Ubuntu is the recommended fallback. Native Windows / iTunes cannot install this modified system.
- Keep at least 40 GB available on the Linux host as a planning allowance; actual needs vary. The iPad must also have enough unused APFS container space for another system. Do not delete the original OS to make room.
- This is an experimental port with real storage writes. A backup is required, even when using separate new volumes. No LLB forced-DFU modification is requested: the upstream J72 configuration explicitly blocks it.
- No hardware test, upstream tool compilation or firmware build was performed in this environment. The source checkout could not be fetched here (TLS trust failure); the pinned commit comes from the uploaded archive's ZIP metadata. Do not disable TLS verification.

## A. GitHub Actions (optional validation)

1. Create your own GitHub repository and upload **the contents** of this folder including the hidden `.github/workflows/refract-build.yml`.
2. In Actions select **AirBridge Refract - host and offline kernel build** > Run workflow.
3. Leave `kernel_check` checked to attempt the actual unsigned 13.7 KC patch chain with the upstream patcher on Linux. Turn it off for host tooling/patch selection alone.
4. Read the job logs and download the text build report. The kernel step is intentionally unsigned and does not publish Apple binaries, device secrets, or a bootable image.

CI cannot access your connected iPad, derive its iBoot state, obtain its IM4M, create APFS volumes or construct its final installed TrustCache. It therefore validates the build; the actual flash and device-specific build remain local. A successful CI run is not proof of a successful device boot.

## B. First local host setup (recommended native Ubuntu)

Extract this ZIP to your Linux home folder, open a terminal there:
```bash
bash scripts/host-deps.sh
bash scripts/prepare.sh
```
The default Refract checkout is `~/airbridge-refract/upstream`. The two scripts install dependencies, get the pinned source and prepare its host tools. They do not install iPad firmware. If setup fails, send the last 50 lines of the terminal output. If an interrupted initial clone leaves an incomplete checkout, choose a fresh `REFRACT_DIR`; do not delete any directory containing device state.

The upstream installer automatically downloads required Apple IPSWs when needed. Optionally put legitimately acquired originals in the checkout's `ipsw/` directory to save download time:
- iPad_64bit_12.5.8_16H88_Restore.ipsw
- iPad_64bit_TouchID_13.7_17H35_Restore.ipsw
- for 14: iPad_64bit_TouchID_14.8_18H17_Restore.ipsw
- for 15: iPad_64bit_TouchID_15.8.8_19H422_Restore.ipsw

## C. Windows PC, experimental WSL2

If you already have Ubuntu WSL2, use that; otherwise in administrator PowerShell use `wsl --install -d Ubuntu-24.04`, restart if prompted, then open Ubuntu. Ensure it is WSL2 via `wsl -l -v`. Enable systemd in the distro if absent (Microsoft WSL documentation). Install usbipd-win using its official Microsoft guide: https://learn.microsoft.com/windows/wsl/connect-usb . Open Ubuntu before attaching a device.

Copy the ZIP into the Linux filesystem, not the Windows mount, for building:
```bash
mkdir -p ~/airbridge
cd ~/airbridge
# Copy the downloaded ZIP into this directory first, then:
unzip AirBridge-Refract-R1.zip
cd AirBridge-Refract-R1
bash scripts/host-deps.sh
bash scripts/prepare.sh
```

Put the backed-up iPad in DFU and in administrator PowerShell run `usbipd list`. Select the Apple DFU device bus ID, then run the bundled `Attach-iPad.ps1 -BusId <actual bus ID>` from PowerShell (or use Microsoft's documented manual bind/attach commands). In WSL, check `lsusb`. If USB disconnects/reappears during a phase transition and the tool times out, stop; do not repeatedly run install with a partial state. Use native Ubuntu for reliable hardware troubleshooting.

## D. Device install and boot

Unplug other iOS devices. Enter DFU on the J72 before starting: use the Power/Home buttons, and confirm the screen is black. Do not use iTunes Restore for the port. First run:
```bash
bash scripts/device.sh identify
```
This calls the upstream ramdisk and APFS inventory. It may write upstream's NVRAM identity marker and cache local device-specific data; it does not install new system volumes. If it succeeds, copy the partition list and firmware build into your notes. Avoid sharing ECID/serial/tickets.

To install, return to DFU first (the ramdisk from identify may still be running; hold Power and Home to reboot, then repeat DFU entry). Run:
```bash
bash scripts/device.sh install 13
```
The launcher verifies J72 in DFU, requests your backup confirmation, freshly identifies APFS volumes, requires original 16H88, asks upstream for two unused slots (never s1/s2), shows them and requires explicit confirmation. It then calls upstream's real all stage with those explicit volume numbers. Follow its prompts, including DFU for the final boot. If install fails, gather the logs and use `bash scripts/device.sh list` to check the local slot record before attempting anything again.

After successful installation, put the iPad in DFU each time you want to tether-boot the new OS:
```bash
bash scripts/device.sh list
bash scripts/device.sh boot 13
```
Use the actual slot ID reported (e.g. 13-2 if applicable). Normal boot should use the original OS because this launcher does not change LLB. If the original fails to boot, seek help before restoring; a stock restore erases device data. Save the upstream state and boot bundle locally, never upload private device files to GitHub. You can also start the upstream UI with `bash scripts/device.sh gui`, but it has its own controls and you must manually choose new volumes; it is not protected by this launcher's guards.

## Status
Local tests cover model/DFU rejection, stale volume inventory, original build verification, and rejection of occupied or original slots. Bash syntax and Python syntax checks are included. Physical USB, WSL and cloud compilation have not been verified.
