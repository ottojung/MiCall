#!/bin/sh
# Generated NONCLINICAL end-to-end checks for the repaired IDBA-UD image.
# Issue Ko9Dluh1TsVNXWSNw5VuZp-ostermann.
#
# Run ONLY under the same named UNZbw slot as the guarded build, after P1 and
# the missing methods are complete. Every container action goes through the
# shared exploratory_runtime CLI. No live registry/frozen/receipt mutation.
#
# Required environment:
#   PX_NAMED_GRANT, PX_COORDINATOR_AUTHORIZED=yes, PX_P1_REMAP_CLEAR=yes
#   PX_IMAGE_TAG       the NEW image identity from the guarded build
#   PX_CONTROL_ROOT, PX_ROOT, PX_REGISTRY, PX_BASELINE, PX_DONOR_DIR
#   PX_E2E_OUT         host-local output directory for logs/contigs
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
for v in PX_NAMED_GRANT PX_IMAGE_TAG PX_CONTROL_ROOT PX_ROOT PX_REGISTRY \
         PX_BASELINE PX_DONOR_DIR PX_E2E_OUT; do
    eval "test -n \"\${$v:?}\"" || { echo "missing $v" >&2; exit 1; }
done
test "$PX_COORDINATOR_AUTHORIZED" = yes || { echo 'not coordinator-authorized' >&2; exit 1; }
test "$PX_P1_REMAP_CLEAR" = yes || { echo 'P1/remap not cleared' >&2; exit 1; }
PY="$PX_CONTROL_ROOT:$PX_CONTROL_ROOT/benchmarks"
mkdir -p "$PX_E2E_OUT"

# Regenerate both deterministic synthetic profiles (no clinical data).
FIX="$PX_DONOR_DIR/e2e-fixtures"
rm -rf "$FIX"
python3 "$SCRIPT_DIR/generate_e2e_fixtures.py" "$FIX/invalid_insert" "$FIX/valid_insert"

run_case() {
    profile=$1
    fixdir="$FIX/$profile"
    outdir="$PX_E2E_OUT/$profile"
    mkdir -p "$outdir"
    status_file="$PX_DONOR_DIR/e2e-$profile.guard.txt"
    if PYTHONPATH="$PY" python3 -m assembler_bench.exploratory_runtime.cli \
        --registry "$PX_REGISTRY" --baseline "$PX_BASELINE" \
        --tool idba-ud --mode build --reserve-bytes 1073741824 -- \
        podman run --pull=never --network=none --rm \
        -v "$fixdir:/fix:ro" -v "$outdir:/out" --entrypoint /bin/sh \
        "$PX_IMAGE_TAG" -c 'set -eu
cd /work 2>/dev/null || mkdir -p /work && cd /work
/usr/local/bin/fq2fa --merge --filter /fix/R1.fastq /fix/R2.fastq /work/idba-reads.fa
/usr/local/bin/idba_ud -r /work/idba-reads.fa -o /work/idba-out >/out/assembler.log 2>&1
test -s /work/idba-out/contig.fa
cp /work/idba-out/contig.fa /out/contig.fa' \
        > "$status_file" 2>&1; then
        echo "$profile guarded run finished"
    else
        rc=$?; cat "$status_file" >&2; exit "$rc"
    fi
    log="$outdir/assembler.log"
    test -s "$log" || { echo "$profile: no assembler log" >&2; exit 1; }
    test -s "$outdir/contig.fa" || { echo "$profile: no native contigs" >&2; exit 1; }
}

run_case invalid_insert
run_case valid_insert

# Exact outcome assertions (no swallowed exit, no fabricated output).
if ! grep -Fq 'invalid insert distance' "$PX_E2E_OUT/invalid_insert/assembler.log"; then
    echo 'invalid profile did not reach the invalid-insert branch' >&2; exit 1
fi
if grep -Fq 'edgs ' "$PX_E2E_OUT/invalid_insert/assembler.log"; then
    echo 'invalid profile produced scaffolding edges (expected skip)' >&2; exit 1
fi
if grep -Fq 'SIGSEGV' "$PX_E2E_OUT/invalid_insert/assembler.log"; then
    echo 'invalid profile crashed (expected exit 0)' >&2; exit 1
fi
if grep -Fq 'invalid insert distance' "$PX_E2E_OUT/valid_insert/assembler.log"; then
    echo 'valid profile unexpectedly rejected its library' >&2; exit 1
fi
if ! grep -Fq 'edgs ' "$PX_E2E_OUT/valid_insert/assembler.log"; then
    echo 'valid profile produced no scaffolding edges' >&2; exit 1
fi

echo "E2E_PASS image=$PX_IMAGE_TAG invalid=exit0/no-edgs valid=exit0/edgs contigs=present"
