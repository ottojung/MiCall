#!/usr/bin/env bash
# Bounded, offline verification for the conservative IDBA-UD scaffolding fix.
#
# Issue: Ko9Dluh1TsVNXWSNw5VuZp-ostermann (Ivanka PX).
#
# Scope: source-level invariants, syntax-only compilation of the four modified
# translation units, a tiny runtime regression against the real ScaffoldGraph,
# and deterministic regeneration of the synthetic nonclinical fixture.
#
# OUT OF SCOPE (deliberately NOT performed here): full autotools/idba_ud build,
# end-to-end fixture run, image rebuild, rebenchmark, identity binding, and any
# live registry / guard / STOP / lease / receipt mutation. Those require an
# explicit named coordinator grant and a disk floor that currently is not met.
#
# Usage:
#   verify_idba_ud_fix_bounded.sh <PRISTINE_A1BAFE6B_TREE> <PATCHED_TREE>
#
# Exit 0 only if every bounded check passes; nonzero otherwise. No output is
# fabricated: failures are printed verbatim and propagated.

set -u

PRISTINE=${1:?usage: $0 <pristine-tree> <patched-tree>}
PATCHED=${2:?usage: $0 <pristine-tree> <patched-tree>}
HERE=$(cd "$(dirname "$0")" && pwd)
PATCH_FILE="$HERE/../patches/idba-a1bafe6b-conservative-scaffold-fix.patch"
EXPECTED_PATCH_SHA=5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc
rc=0

note() { printf '[verify] %s\n' "$*"; }
fail() { printf '[verify] FAIL: %s\n' "$*"; rc=1; }
pass() { printf '[verify] PASS: %s\n' "$*"; }

note "pristine=$PRISTINE patched=$PATCHED"

# 1. Exact patch identity and applicability to the pinned source.
actual=$(sha256sum "$PATCH_FILE" | awk '{print $1}')
if [ "$actual" = "$EXPECTED_PATCH_SHA" ]; then
    pass "patch sha256 $actual"
else
    fail "patch sha256 $actual != $EXPECTED_PATCH_SHA"
fi
if git -C "$PRISTINE" apply --check "$PATCH_FILE" >/dev/null 2>&1; then
    pass "patch applies cleanly to pristine tree"
else
    fail "patch does not apply cleanly to pristine tree"
fi
phead=$(git -C "$PRISTINE" rev-parse HEAD 2>/dev/null || echo none)
note "pristine HEAD=$phead (expected a1bafe6b012912cd9a76926ec75a98aee6213af6)"

# 2. Source invariants: red on pristine, green on patched.
INV="$PATCHED/tests/test_source_invariants.py"
if python3 "$INV" "$PRISTINE" >/tmp/idba_inv_pristine.$$ 2>&1; then
    fail "source invariants unexpectedly PASS on pristine (expected red)"
else
    n=$(grep -c '^FAIL:' /tmp/idba_inv_pristine.$$ || true)
    pass "source invariants red on pristine ($n failing invariants)"
fi
if python3 "$INV" "$PATCHED" >/tmp/idba_inv_patched.$$ 2>&1; then
    pass "source invariants green on patched"
else
    fail "source invariants failed on patched"; cat /tmp/idba_inv_patched.$$
fi

# 3. Bounded C++ compile + runtime regression (no full build).
CC=${CC:-cc}
hdr=$(find /gnu/store -maxdepth 2 -path '*linux-libre-headers-6.12.17/include' -type d 2>/dev/null | head -1)
if [ -z "$hdr" ]; then
    fail "no linux-libre-headers-6.12.17 include dir found"
else
    out=/tmp/idba_runtime_regression.$$
    if (cd "$PATCHED" && "$CC" -std=c++11 -fopenmp -w -Isrc -idirafter "$hdr" \
          tests/regression_valid_library_stats.cpp \
          src/graph/scaffold_graph.cpp src/basic/math.cpp src/sequence/sequence.cpp \
          -lstdc++ -lm -o "$out") >/tmp/idba_compile.$$ 2>&1; then
        pass "bounded runtime harness compiled"
        if "$out" >/tmp/idba_runtime.$$ 2>&1; then
            pass "runtime valid-library stats regression"
        else
            fail "runtime regression failed"; cat /tmp/idba_runtime.$$
        fi
    else
        fail "bounded runtime harness compile failed"; cat /tmp/idba_compile.$$
    fi
    # 4. Syntax-only check of all four modified translation units.
    for f in src/release/idba.cpp src/release/idba_ud.cpp \
             src/release/idba_hybrid.cpp src/tools/scaffold.cpp; do
        if (cd "$PATCHED" && "$CC" -std=c++11 -fopenmp -w -Isrc -idirafter "$hdr" \
              -fsyntax-only "$f") >/dev/null 2>&1; then
            pass "syntax-only $f"
        else
            fail "syntax-only $f"
        fi
    done
fi

# 5. Deterministic regeneration of the synthetic nonclinical fixture.
FIXDIR="$PATCHED/tests/fixture_invalid_insert"
tmp=$(mktemp -d)
if python3 "$PATCHED/tests/generate_fixture.py" "$tmp" >/dev/null 2>&1; then
    ok=1
    for f in R1.fastq R2.fastq contig.fa; do
        want=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["files"][sys.argv[2]])' "$FIXDIR/fixture_manifest.json" "$f")
        got=$(sha256sum "$tmp/$f" | awk '{print $1}')
        if [ "$want" = "$got" ]; then
            pass "fixture $f deterministic ($got)"
        else
            fail "fixture $f hash $got != manifest $want"; ok=0
        fi
    done
else
    fail "fixture generator did not run"; ok=0
fi
rm -rf "$tmp"

rm -f /tmp/idba_inv_pristine.$$ /tmp/idba_inv_patched.$$ /tmp/idba_compile.$$ \
      /tmp/idba_runtime.$$ /tmp/idba_runtime_regression.$$

if [ "$rc" -eq 0 ]; then
    note "ALL BOUNDED CHECKS PASSED (no heavy build performed)"
else
    note "SOME BOUNDED CHECKS FAILED"
fi
exit "$rc"
