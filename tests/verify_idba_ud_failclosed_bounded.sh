#!/usr/bin/env bash
# Bounded, source-level before/after reproduction for issue
# Ko9Dluh1TsVNXWSNw5VuZp-ostermann.  No container image, no registry, no
# benchmark worker, no clinical data.  Compiles only the real ScaffoldGraph
# translation units plus a focused driver; captures exit codes and SHA256s.
#
# Usage:
#   verify_idba_ud_failclosed_bounded.sh <pristine_src> <patched_src> <outdir> [g++] [linux_headers_include]
set -uo pipefail

PRISTINE_SRC="${1:?pristine source dir required}"
PATCHED_SRC="${2:?patched source dir required}"
OUTDIR="${3:?output dir required}"
GXX="${4:-g++}"
KH="${5:-}"
DRIVER_DIR="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$OUTDIR"
COMMON_SRC=(src/graph/scaffold_graph.cpp src/basic/math.cpp src/sequence/sequence.cpp)
CXXFLAGS=(-std=gnu++11 -O2 -DNDEBUG -w -fopenmp -pthread)
KHFLAG=()
if [ -n "$KH" ]; then KHFLAG=(-idirafter "$KH"); fi

run_case() {
    local label="$1" src="$2" driver="$3" log="$4"
    local bin="$OUTDIR/${label}_bin"
    (
        cd "$src" || exit 90
        "$GXX" "${CXXFLAGS[@]}" -I src "${KHFLAG[@]}" \
            "$DRIVER_DIR/$driver" "${COMMON_SRC[@]}" -o "$bin"
    ) >"$log.build" 2>&1 || { echo "$label BUILD_FAIL" | tee -a "$log"; return 1; }

    set +e
    "$bin" >"$log.stdout" 2>"$log.stderr"
    local rc=$?
    set -e
    {
        echo "=== $label ==="
        echo "SOURCE_HEAD: $(git -C "$src" rev-parse HEAD 2>/dev/null || echo unknown)"
        echo "DRIVER: $driver"
        echo "EXIT: $rc"
        echo "--- stderr ---"
        cat "$log.stderr"
        echo "--- stdout ---"
        cat "$log.stdout"
    } >"$log"
    echo "$label exit=$rc"
}

set -e
run_case pristine "$PRISTINE_SRC" idba_ud_pristine_crash.cpp "$OUTDIR/run_pristine.log"
run_case patched  "$PATCHED_SRC"  idba_ud_failclosed_guard.cpp "$OUTDIR/run_patched.log"

echo "=== SHA256 of captured runner logs ==="
sha256sum "$OUTDIR/run_pristine.log" "$OUTDIR/run_patched.log" | tee "$OUTDIR/SHA256SUMS"
