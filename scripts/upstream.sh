#!/usr/bin/env bash
# Pin the uploaded Refract 1.0.2 snapshot, including its gitlinks.
set -euo pipefail
REFRACT_COMMIT=9fc4f699f9899c92853d9d11a74b252a41afce5f
REFRACT_URL=https://github.com/CelestialSayuki/refract.git
REFRACT_DIR="${REFRACT_DIR:-$HOME/airbridge-refract/upstream}"
export REFRACT_DIR
prepare_checkout() {
  if [[ ! -d "$REFRACT_DIR/.git" ]]; then
    if [[ -e "$REFRACT_DIR" ]]; then
      echo "Target already exists without a Git checkout: $REFRACT_DIR" >&2; return 1
    fi
    mkdir -p "$(dirname "$REFRACT_DIR")"
    git init -q "$REFRACT_DIR"
    git -C "$REFRACT_DIR" remote add origin "$REFRACT_URL"
    git -C "$REFRACT_DIR" fetch --depth 1 origin "$REFRACT_COMMIT"
    git -C "$REFRACT_DIR" checkout --detach FETCH_HEAD
  fi
  [[ "$(git -C "$REFRACT_DIR" rev-parse HEAD)" == "$REFRACT_COMMIT" ]] || {
    echo "Wrong upstream revision; use a separate REFRACT_DIR." >&2; return 1;
  }
  [[ -z "$(git -C "$REFRACT_DIR" status --porcelain --untracked-files=no --ignore-submodules=all)" ]] || {
    echo "Unexpected tracked source edits in upstream; use a clean checkout." >&2; return 1;
  }
}
