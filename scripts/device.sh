#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
# Normal-mode identification is independent of Refract and never falls back to DFU.
if [[ "${1:-}" == identify && $# -gt 1 ]]; then
  if [[ $# -ne 2 || "$2" != --normal ]]; then
    echo "Usage: bash scripts/device.sh identify [--normal]" >&2
    exit 2
  fi
  exec python3 "$HERE/j71_inventory.py" --normal
fi
source "$HERE/upstream.sh"
[[ -x "$REFRACT_DIR/.venv/bin/python" ]] || { echo "Run scripts/prepare.sh first."; exit 1; }
[[ "$(git -C "$REFRACT_DIR" rev-parse HEAD)" == "$REFRACT_COMMIT" ]] || { echo "Wrong upstream revision."; exit 1; }
cd "$REFRACT_DIR"
PY="$REFRACT_DIR/.venv/bin/python"
# Upstream requires privileged Linux USB/system operations.
r() { sudo env REFRACT_DOWNLOAD_IPSW=1 "$PY" refract.py --device j72 "$@"; }
dfu() { sudo "$PY" "$HERE/device_guard.py" dfu "$REFRACT_DIR"; }
if [[ "$(uname -s)" != Linux ]]; then echo "This launcher is for Linux or experimental WSL2."; exit 1; fi
if [[ "$(ps -p 1 -o comm=)" != systemd ]]; then
  echo "systemd is required by the upstream USB mux flow."; exit 1
fi
case "${1:-}" in
  identify)
    dfu
    r slots identify
    r slots list
    ;;
  install)
    [[ "${2:-13}" =~ ^(13|14|15)$ ]] || { echo "Choose 13, 14 or 15."; exit 1; }
    version="${2:-13}"
    [[ -t 0 ]] || { echo "Interactive confirmation required."; exit 1; }
    echo "Back up the iPad first. Refract creates system/data volumes; interrupted writes can lose data."
    read -r -p "Have you made a separate backup? Type BACKED-UP: " agree
    [[ "$agree" == BACKED-UP ]] || exit 1
    dfu
    r slots identify
    pair="$(sudo "$PY" "$HERE/device_guard.py" plan "$REFRACT_DIR")"
    [[ "$pair" =~ ^[0-9]+/[0-9]+$ ]] || { echo "Invalid plan."; exit 1; }
    r slots list
    echo "Install iPadOS $version into unused APFS slots $pair. Original s1/s2 are excluded."
    echo "No LLB modification will be requested (A7 upstream blocks forced DFU LLB)."
    read -r -p "Type INSTALL-$version-$pair to begin: " agree
    [[ "$agree" == "INSTALL-$version-$pair" ]] || exit 1
    # Re-check immediately before entering upstream write flow; it checks ECID again.
    [[ "$(sudo "$PY" "$HERE/device_guard.py" plan "$REFRACT_DIR")" == "$pair" ]] || exit 1
    r all --system "new:$version" --slices "$pair"
    ;;
  boot)
    [[ "${2:-}" =~ ^(13|14|15)(-[0-9]+)?$ ]] || { echo "Pass installed slot ID (e.g. 13)."; exit 1; }
    dfu
    r boot --system "$2"
    ;;
  list) r slots list ;;
  gui) "$PY" gui.py ;;
  *) echo "Usage: bash scripts/device.sh {identify [--normal]|install [13|14|15]|boot ID|list|gui}"; exit 2 ;;
esac
