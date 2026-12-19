#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/_src/unattended.sh"
exec python3 "$ROOT/_src/site_build.py" "$@"
