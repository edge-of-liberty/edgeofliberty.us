#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
source "$ROOT/_src/unattended.sh"
# Isolated organizer operation: never enter Gmail import or order approval.
if [[ "${1:-}" == --resend-vendor-page-email ]]; then
  py=("$ROOT/.venv-sheets/bin/python")
  if [[ "$(uname -s)" == Darwin && "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null || true)" == 1 ]]; then
    py=(/usr/bin/arch -arm64 "${py[@]}")
  fi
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
PYTHON="$ROOT/.venv-sheets/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  echo 'Missing .venv-sheets; install the existing Sheets environment first.' >&2
  exit 1
fi
if [[ "$(uname -s)" == Darwin ]] && [[ "$(/usr/sbin/sysctl -n hw.optional.arm64 2>/dev/null || true)" == 1 ]]; then
  /usr/bin/arch -arm64 "$PYTHON" -B "$ROOT/_src/import_gmail_orders.py" "$@"
  /usr/bin/arch -arm64 "$PYTHON" -B "$ROOT/_src/online_orders.py" "$@"
  exit 0
fi
"$PYTHON" -B "$ROOT/_src/import_gmail_orders.py" "$@"
"$PYTHON" -B "$ROOT/_src/online_orders.py" "$@"
