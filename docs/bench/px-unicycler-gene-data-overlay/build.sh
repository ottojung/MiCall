#!/bin/sh
# Prospective guard-authorized gene-data overlay build. NOT EXECUTED here.
# Do not run without an explicit named coordinator boundary token, STOP and
# zero active leases. No available-space query or gate (Intent018).
set -eu

: "${UNICYCLER_REPAIR_TOKEN:?require exact named coordinator boundary token}"
: "${UNICYCLER_REPAIR_STOP:?require exact coordinator STOP text}"
: "${PX_ROOT:?require PX root}"

CONTEXT=$(cd "$(dirname "$0")" && pwd)
STORE=/workspace/ivanka-exploratory-podman-20261121/store
RUNROOT=/workspace/ivanka-exploratory-podman-20261121/run
BASE=bec004a8d0e134a06c39d45ee17d38dd53d1e536783ae61e80242143501c2a9a

test "$(cat "$PX_ROOT/STOP" 2>/dev/null || true)" = "$UNICYCLER_REPAIR_STOP"
case "$UNICYCLER_REPAIR_STOP" in *"$UNICYCLER_REPAIR_TOKEN"*) ;; *) exit 1 ;; esac

# Fail closed on live PX state. Helper import paths are coordinator-provided.
PYTHONPATH="${PY_CONTROL:-/workspace/ivanka-px-control-cutover:/workspace/ivanka-px-control-cutover/benchmarks}" python3 - "$PX_ROOT" <<'PY'
import sys
from pathlib import Path
from fail_closed_guard import lease
root = Path(sys.argv[1])
active = {k: v for k, v in lease.latest(lease.events(root)).items()
          if v.get("state") not in lease.CLOSED}
if active:
    raise SystemExit("active PX leases: " + ",".join(sorted(active)))
PY
for p in $(pgrep -f 'python3 -m assembler_bench.px_execution.*--supervise' || true); do
  echo "PX supervisor still running: $p" >&2; exit 1
done

sha256sum -c "$CONTEXT/SHA256SUMS" >/dev/null
podman --root "$STORE" --runroot "$RUNROOT" --storage-driver overlay \
  image exists "$BASE"
podman --root "$STORE" --runroot "$RUNROOT" --storage-driver overlay build \
  --pull=never -f "$CONTEXT/Containerfile" -t \
  "localhost/ivanka-exploratory-unicycler:gene-data-repair-20261129-r1" "$CONTEXT"
