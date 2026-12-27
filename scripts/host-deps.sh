#!/usr/bin/env bash
set -euo pipefail
if [[ "$(uname -s)" != Linux ]] || ! command -v apt-get >/dev/null; then
  echo "Use Ubuntu 24.04 x86-64 (native is preferred)." >&2; exit 1
fi
sudo apt-get update
sudo apt-get install -y git build-essential pkg-config clang lld llvm ca-certificates cmake p7zip-full curl unzip zip   openssh-client usbutils libssl-dev libusb-1.0-0-dev libplist-dev libfuse3-dev fuse3   python3 python3-pip python3-venv libimobiledevice-utils usbmuxd

# Ubuntu packages the Mach-O driver with a version suffix, unlike GNU ld.lld.
# Refract checks specifically for the unversioned ld64.lld executable.
if ! command -v ld64.lld >/dev/null 2>&1; then
  linker=""
  for candidate in $(printf '%s\n' /usr/lib/llvm-*/bin/ld64.lld | sort -Vr); do
    if [[ -x "$candidate" ]]; then linker="$candidate"; break; fi
  done
  if [[ -z "$linker" ]]; then
    linker="$(command -v ld64.lld-18 || true)"
  fi
  if [[ -z "$linker" ]]; then
    echo "Missing LLVM Mach-O linker (ld64.lld). Check the installed lld package." >&2
    exit 1
  fi
  sudo ln -s "$linker" /usr/local/bin/ld64.lld
fi
command -v ld64.lld
ld64.lld --version

# The KPF Linux Makefile also extracts and reads Mach-O sections/symbols.
for tool in llvm-objdump llvm-nm; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    found=""
    for candidate in $(printf '%s\n' /usr/lib/llvm-*/bin/"$tool" | sort -Vr); do
      if [[ -x "$candidate" ]]; then found="$candidate"; break; fi
    done
    if [[ -z "$found" ]]; then
      echo "Missing $tool after installing llvm." >&2
      exit 1
    fi
    sudo ln -s "$found" "/usr/local/bin/$tool"
  fi
  command -v "$tool"
  "$tool" --version
done
