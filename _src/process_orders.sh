#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/_src/unattended.sh"
# Lambda imports verified captures into DOWNLOAD orders. Never replay inbox mail.
py=("$ROOT/.venv-sheets/bin/python")
if [[ "$(uname -s)" == Darwin && "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null || true)" == 1 ]]; then
  py=(/usr/bin/arch -arm64 "${py[@]}")
fi
# Isolated organizer operation: never enter order approval.
if [[ "${1:-}" == --resend-vendor-page-email ]]; then
  exec "${py[@]}" -B "$ROOT/_src/online_orders.py" "$@"
fi
order_exit() {
  local rc=$?
  if (( rc != 0 )); then
    local state=FAILED
    if (( rc == 75 )); then state=PENDING; fi
    echo "Orders: $state | Backend, Pages, Sheets build, snapshot and notices: not run | Overall $state" >&2
  fi
}
trap order_exit EXIT
mkdir -p "$ROOT/_local"
rm -f "$EOL_COUNTS"
"${py[@]}" -B "$ROOT/_src/online_orders.py" "$@"
