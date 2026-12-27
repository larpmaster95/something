#!/usr/bin/env bash
set -euo pipefail
if [[ "$(uname -s)" != Linux ]] || ! command -v apt-get >/dev/null; then
  echo "Use Ubuntu 24.04 x86-64 (native is preferred)." >&2; exit 1
fi
sudo apt-get update
sudo apt-get install -y git build-essential pkg-config clang lld cmake p7zip-full curl unzip zip   openssh-client usbutils libssl-dev libusb-1.0-0-dev libplist-dev libfuse3-dev fuse3   python3 python3-pip python3-venv libimobiledevice-utils usbmuxd
