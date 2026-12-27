#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/upstream.sh"
if [[ "$EUID" == 0 ]]; then echo "Run prepare as your regular user, not sudo." >&2; exit 1; fi
prepare_checkout
cd "$REFRACT_DIR"
bash tools/bootstrap.sh
.venv/bin/python tools/doctor.py --target j72-ios13
.venv/bin/python refract.py --device j72 list --target j72-ios13
echo "Host ready. No iPad system has been installed."
