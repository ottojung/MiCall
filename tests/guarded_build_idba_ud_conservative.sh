#!/bin/sh
# EXACT reproducible guarded build for the signed conservative IDBA-UD fix.
# Issue Ko9Dluh1TsVNXWSNw5VuZp-ostermann (Ivanka PX, P1).
#
# EXECUTE ONLY inside a NAMED UNZbw slot, after P1 final-MAX and the missing
# methods (SAVAGE / Unicycler / remap) are complete. This script does NOT
# acquire a slot, arm a STOP, touch the live registry/guard/lease, or edit any
# frozen MiCall code. Every OCI action goes through the shared
# exploratory_runtime CLI, which owns the worker lock, lease, watchdog,
# storage.conf binding, wall/RSS guard, teardown and job-temp cleanup.
#
# Required environment (no defaults that could bypass a gate):
#   PX_NAMED_GRANT        exact token issued by UNZbw for THIS build
#   PX_COORDINATOR_AUTHORIZED=yes
#   PX_P1_REMAP_CLEAR=yes  set only after the coordinator confirms priority
#   PX_PINNED_SOURCE      clean checkout at a1bafe6b...
#   PX_PATCH              path to patch sha256 5e5155c0...
#   PX_ADAPTER_CHECKOUT   clean checkout at ea51b503... (read-only)
#   PX_CONTROL_ROOT       deployed PX control root (guarded CLI + verifier)
#   PX_ROOT               exploratory project root owning storage.conf
#   PX_REGISTRY           absolute path to exploratory_candidates.json
#   PX_BASELINE           absolute path to storage budget-baseline.json
#   PX_DONOR_DIR          empty host-local work dir for context/status files
#   PX_RECEIPT_PATH       host-local receipt output path
#   PX_NEW_TAG            NEW image identity (must NOT be the frozen tag)
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

EXPECTED_SOURCE=a1bafe6b012912cd9a76926ec75a98aee6213af6
EXPECTED_PATCH_SHA=5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc
EXPECTED_ADAPTER=ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9
FROZEN_BASE=sha256:da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad
MICALL_BASE_COMMIT=8458f9e5d34c39a6694b1fb6a40e055d7ce89553
MICALL_ADAPTER_SHA=fb38bfded362ec773e9a09252216b16fb8ba63cf99060a9b79573b533eccd750
MICALL_DENOVO_SHA=7cfac4f3a4f4033aa39794a7ba479793ea4d75ef79e98f0ddf612509e60b1694
FROZEN_TAG=localhost/ivanka-exploratory-idba-ud:frozen-8458f9e5
DONOR_TAG=localhost/ivanka-exploratory-idba-ud-donor:5e5155c0-conservative-1JGa3tEhF-20261129

for v in PX_NAMED_GRANT PX_PINNED_SOURCE PX_PATCH PX_ADAPTER_CHECKOUT \
         PX_CONTROL_ROOT PX_ROOT PX_REGISTRY PX_BASELINE PX_DONOR_DIR \
         PX_RECEIPT_PATH PX_NEW_TAG; do
    eval "test -n \"\${$v:?}\"" || { echo "missing $v" >&2; exit 1; }
done
test "$PX_COORDINATOR_AUTHORIZED" = yes || { echo 'not coordinator-authorized' >&2; exit 1; }
test "$PX_P1_REMAP_CLEAR" = yes || { echo 'P1/remap not cleared' >&2; exit 1; }
test "$PX_NEW_TAG" != "$FROZEN_TAG" || { echo 'new identity equals frozen tag' >&2; exit 1; }

# Read-only preflight: exact pins, clean checkouts, guard verifier present.
test "$(git -C "$PX_PINNED_SOURCE" rev-parse HEAD)" = "$EXPECTED_SOURCE" \
    || { echo 'pinned source HEAD mismatch' >&2; exit 1; }
test -z "$(git -C "$PX_PINNED_SOURCE" status --porcelain)" \
    || { echo 'pinned source dirty' >&2; exit 1; }
test "$(git -C "$PX_ADAPTER_CHECKOUT" rev-parse HEAD)" = "$EXPECTED_ADAPTER" \
    || { echo 'frozen adapter HEAD mismatch' >&2; exit 1; }
test -z "$(git -C "$PX_ADAPTER_CHECKOUT" status --porcelain)" \
    || { echo 'frozen adapter dirty' >&2; exit 1; }
test "$(sha256sum "$PX_PATCH" | cut -d' ' -f1)" = "$EXPECTED_PATCH_SHA" \
    || { echo 'patch sha256 mismatch' >&2; exit 1; }
test -f "$PX_ROOT/storage.conf" || { echo 'storage.conf missing' >&2; exit 1; }
test -f "$PX_ADAPTER_CHECKOUT/Containerfile.assembler-bench" \
    || { echo 'adapter Containerfile missing' >&2; exit 1; }
VERIFIER="$PX_CONTROL_ROOT/benchmarks/assembler_bench/exploratory_runtime/verify_guard_run.py"
test -f "$VERIFIER" || VERIFIER=/workspace/micall-operator-savage-launcher-20261129T0743Z/assembler-bench/lowspace/verify_guard_run.py
test -f "$VERIFIER" || { echo 'guard verifier missing' >&2; exit 1; }
PY="$PX_CONTROL_ROOT:$PX_CONTROL_ROOT/benchmarks"

# Apply the patch ONLY to an isolated copy; the pinned tree stays clean.
CTX="$PX_DONOR_DIR/idba-patched"
rm -rf "$CTX"
mkdir -p "$CTX"
cp -a "$PX_PINNED_SOURCE/." "$CTX/"
git -C "$CTX" apply --check "$PX_PATCH"
git -C "$CTX" apply "$PX_PATCH"
python3 "$SCRIPT_DIR/test_source_invariants.py" "$CTX" >/dev/null
echo "preflight OK: pinned=$EXPECTED_SOURCE patch=$EXPECTED_PATCH_SHA adapter=$EXPECTED_ADAPTER"

guard_and_verify() {
    label=$1
    shift
    marker="$PX_DONOR_DIR/$label.marker"
    status_file="$PX_DONOR_DIR/$label.guard.txt"
    find "$PX_ROOT" -maxdepth 1 -type f -name 'run-idba-ud-*.json' -print > "$marker"
    if PYTHONPATH="$PY" python3 -m assembler_bench.exploratory_runtime.cli \
        --registry "$PX_REGISTRY" --baseline "$PX_BASELINE" \
        --tool idba-ud --mode build --reserve-bytes 1073741824 -- \
        "$@" > "$status_file" 2>&1; then
        summary=$(python3 "$VERIFIER" --root "$PX_ROOT" --marker "$marker" \
            --status "$status_file" --tool idba-ud --label "$label" \
            --expect-mode build) || { cat "$status_file" >&2; exit 1; }
    else
        rc=$?; cat "$status_file" >&2; exit "$rc"
    fi
    printf '%s\n' "$summary"
    case "$summary" in
        *" log="*) rest=${summary#*" log="}; GUARD_LOG="$PX_ROOT/${rest%% *}" ;;
        *) echo 'guarded log path missing' >&2; exit 1 ;;
    esac
    test -f "$GUARD_LOG" || { echo 'guarded log unavailable' >&2; exit 1; }
}

# 1) Native tool donor: patched a1bafe6b, built with ./build.sh.
guard_and_verify donor \
    podman build --pull=never --layers=false --isolation=chroot --jobs=1 \
    --build-arg BASE_IMAGE="$FROZEN_BASE" \
    -f "$SCRIPT_DIR/Dockerfile.idba-ud-tool-donor" \
    --tag "$DONOR_TAG" "$CTX"
DONOR_ID=$(CONTAINERS_STORAGE_CONF="$PX_ROOT/storage.conf" \
    podman image inspect "$DONOR_TAG" --format '{{.Id}}')
echo "DONOR_IMAGE=$DONOR_ID"

# 2) In-image attestation: exact binary hash, executable, no crash on startup.
guard_and_verify donor_attest \
    podman run --pull=never --network=none --rm --entrypoint /bin/sh \
    "$DONOR_ID" -c 'set -eu
test -x /usr/local/bin/idba_ud
test -x /usr/local/bin/fq2fa
sha256sum /usr/local/bin/idba_ud'
TOOL_BINARY_SHA=$(awk '$2=="/usr/local/bin/idba_ud" && length($1)==64 {print $1}' "$GUARD_LOG" | tail -1)
test "${#TOOL_BINARY_SHA}" -eq 64 || { echo 'tool binary hash missing' >&2; exit 1; }
echo "TOOL_BINARY_SHA256=$TOOL_BINARY_SHA"

# 3) Final frozen-adapter image over the attested donor (read-only adapter).
guard_and_verify final \
    podman build --pull=never --layers=false --isolation=chroot --jobs=1 \
    -f "$PX_ADAPTER_CHECKOUT/Containerfile.assembler-bench" \
    --tag "$PX_NEW_TAG" \
    --build-arg ASSEMBLER_TOOL_IMAGE="$DONOR_ID" \
    --build-arg TOOL_IMAGE_ID="$DONOR_ID" \
    --build-arg TOOL_BINARY_SHA256="$TOOL_BINARY_SHA" \
    --build-arg MICALL_BASE_COMMIT="$MICALL_BASE_COMMIT" \
    --build-arg MICALL_SOURCE_COMMIT="$EXPECTED_ADAPTER" \
    --build-arg MICALL_ADAPTER_SHA256="$MICALL_ADAPTER_SHA" \
    --build-arg MICALL_DENOVO_SHA256="$MICALL_DENOVO_SHA" \
    "$PX_ADAPTER_CHECKOUT"
FINAL_ID=$(CONTAINERS_STORAGE_CONF="$PX_ROOT/storage.conf" \
    podman image inspect "$PX_NEW_TAG" --format '{{.Id}}')
FINAL_REV=$(CONTAINERS_STORAGE_CONF="$PX_ROOT/storage.conf" \
    podman image inspect "$PX_NEW_TAG" \
    --format '{{index .Config.Labels "org.opencontainers.image.revision"}}')
test "$FINAL_REV" = "$EXPECTED_ADAPTER" || { echo 'final revision mismatch' >&2; exit 1; }

# 4) Final smoke through the same guard.
guard_and_verify final_smoke \
    podman run --pull=never --network=none --rm --entrypoint /bin/sh \
    "$FINAL_ID" -c 'set -eu
test -x /usr/local/bin/idba_ud
test "$(sha256sum /usr/local/bin/idba_ud | cut -d" " -f1)" = "'"$TOOL_BINARY_SHA"'"'

# Host-local receipt only; no live registry/frozen/receipt mutation.
mkdir -p "$(dirname "$PX_RECEIPT_PATH")"
python3 - "$PX_RECEIPT_PATH" "$FINAL_ID" "$DONOR_ID" "$TOOL_BINARY_SHA" \
    "$PX_NAMED_GRANT" "$PX_NEW_TAG" <<'PY'
import json, sys
path, final, donor, tool, grant, tag = sys.argv[1:7]
d = {
    "schema": "ivanka.px.idba-ud.conservative.guarded-build-receipt.v1",
    "grant": grant,
    "issue": "Ko9Dluh1TsVNXWSNw5VuZp-ostermann",
    "source_commit": "a1bafe6b012912cd9a76926ec75a98aee6213af6",
    "patch_sha256": "5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc",
    "fix_commits": ["e54c0994ad712b92e61ab5a086bbe7b6de984aca",
                    "be49ff8a8fccffeaffb4da16177c7e556695f7ad"],
    "adapter_commit": "ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9",
    "frozen_parent": "sha256:da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad",
    "tool_binary_sha256": tool,
    "donor_image": donor, "final_image": final, "new_image_tag": tag,
    "qualifying": False, "seven_way_inclusion": False,
}
with open(path, "w") as f:
    json.dump(d, f, indent=2, sort_keys=True); f.write("\n")
PY
echo "GUARDED_BUILD_DONE final_image=$FINAL_ID tag=$PX_NEW_TAG receipt=$PX_RECEIPT_PATH"
