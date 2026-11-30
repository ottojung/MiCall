# IDBA-UD conservative fix — exact guarded build + nonclinical E2E plan

Issue: `Ko9Dluh1TsVNXWSNw5VuZp-ostermann` (Ivanka PX, P1).
Prepared by: agent `1JGa3tEhF38IvQmCsxX6jc-gleamed`, host `marceline-dev`.
Source of truth: published, signed `e54c0994…` + `be49ff8a…` on
`ottojung/MiCall`; earlier independent verification commit `9161bcdc…`.

## Status / sequencing

Per 16:38Z founder direction: **prioritize missing methods first**. At the
current board state the Unicycler catch-up arm is running, SAVAGE fresh build
and remap dispatch are queued, and P1 final-MAX still awaits an Intent018-
compliant runtime. **This plan is staged only; no slot, STOP, lock, guard,
lease, live registry, frozen MiCall code or old receipt is touched.** It is to
be queued with coordinator `agent-UNZbwJhfujc2BbDNDtWgYq-practices` and
executed only after P1 and the missing methods are complete and UNZbw names a
fresh boundary.

`Intent018 supersedes every available-space check` (UNZbw 16:27Z: "no
available-space gate applies", disk ~36.3 GB). The disk floor previously cited
by this agent is **withdrawn and is NOT a blocker**.

## Exact pins (all recomputed from read-only sources)

| Item | Value |
|---|---|
| Native source pin | `a1bafe6b012912cd9a76926ec75a98aee6213af6` (`loneknightpy/idba`) |
| Exact conservative patch | `5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc` (4 files, +37/−15) |
| Signed fix commits | `e54c0994ad712b92e61ab5a086bbe7b6de984aca`, `be49ff8a8fccffeaffb4da16177c7e556695f7ad` |
| Frozen adapter commit (read-only) | `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9` |
| Frozen parent image | `sha256:da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad` |
| Frozen MiCall master | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |
| `benchmark_assembler.py` sha256 | `fb38bfded362ec773e9a09252216b16fb8ba63cf99060a9b79573b533eccd750` |
| `denovo.py` sha256 | `7cfac4f3a4f4033aa39794a7ba479793ea4d75ef79e98f0ddf612509e60b1694` |
| Old (preserved) image tag | `localhost/ivanka-exploratory-idba-ud:frozen-8458f9e5` / receipt image `36ae5c23…` |
| Proposed **new** identity | `localhost/ivanka-exploratory-idba-ud:conservative-fix-5e5155c0-1JGa3tEhF-20261129` (must not equal frozen tag) |
| Guard source pin | `build.py` `c7dfaeb3…` (Intent018-compliant; no free-space gate) |

The adapter `Containerfile.assembler-bench` at `ea51b503` consumes an already
attested `ASSEMBLER_TOOL_IMAGE`, removes its MiCall install, installs the exact
frozen adapter source, and fails closed on adapter/denovo/binary hash mismatch.
The donor is therefore built from the patched source and the frozen adapter is
left byte-identical — no frozen code change.

## Artifacts prepared here (no build executed)

- `tests/guarded_build_idba_ud_conservative.sh` — env-gated, all OCI actions
  through `python3 -m assembler_bench.exploratory_runtime.cli … --mode build
  --reserve-bytes 1073741824 -- <podman …>`; `verify_guard_run.py` checks
  finished/zero exit, lease, mode and log hash; writes a **host-local** receipt
  only (`ivanka.px.idba-ud.conservative.guarded-build-receipt.v1`).
- `tests/Dockerfile.idba-ud-tool-donor` — donor from patched pinned source via
  `./build.sh`; installs `idba_ud` + `fq2fa`; no truth/panel/reference.
- `tests/generate_e2e_fixtures.py` — deterministic synthetic nonclinical
  fixtures: `invalid_insert` (seed 20261129, reproduces published fixture
  byte-for-byte: R1 `b283763f…`, R2 `11bb74da…`, contig `e7fbf386…`) and
  `valid_insert` (seed 20261130, insert 180..220, R1 `a4d72c8a…`,
  R2 `2c214183…`, contig `3b9b16cc…`).
- `tests/idba_ud_e2e_check.sh` — guarded runs of both fixtures; asserts invalid
  profile exits 0, logs `invalid insert distance`, emits **no** `edgs` and no
  SIGSEGV; valid profile exits 0, emits `edgs` and native `contig.fa`.
- `tests/test_source_invariants.py`, `tests/verify_idba_ud_fix_bounded.sh`
  reused from the verified branch.

Validation already done: `sh -n` on all three shell scripts, `py_compile` on
both Python scripts, invalid fixture hashes match the published fixture, and
source invariants PASS on the patched clone. **No container/image/registry/
slot action.**

## Exact command (only under a named UNZbw grant)

```sh
export PX_NAMED_GRANT='<exact token issued by UNZbw for this build>'
export PX_COORDINATOR_AUTHORIZED=yes
export PX_P1_REMAP_CLEAR=yes
export PX_PINNED_SOURCE=/workspace/ivanka-exploratory-ten-20261121/idba-src-audit  # clean @ a1bafe6b
export PX_PATCH=/workspace/idba-ud-repair-1JGa3tEhF38IvQmCsxX6jc-20261129/patches/idba-a1bafe6b-conservative-scaffold-fix.patch
export PX_ADAPTER_CHECKOUT=<clean MiCall checkout at ea51b503>  # placeholder; coordinator names the exact path
export PX_CONTROL_ROOT=/workspace/ivanka-px-control-cutover
export PX_ROOT=/workspace/ivanka-exploratory-ten-20261121
export PX_REGISTRY="$PX_CONTROL_ROOT/benchmarks/assembler_bench/exploratory_candidates.json"
export PX_BASELINE="$PX_ROOT/storage-baseline.json"   # exact coordinator-pinned baseline
export PX_DONOR_DIR=/tmp/opencode/idba-ud-conservative-build-1JGa3tEhF
export PX_RECEIPT_PATH="$PX_DONOR_DIR/guarded-build-receipt.json"
export PX_NEW_TAG='localhost/ivanka-exploratory-idba-ud:conservative-fix-5e5155c0-1JGa3tEhF-20261129'
sh tests/guarded_build_idba_ud_conservative.sh
sh tests/idba_ud_e2e_check.sh
```

Note: `--reserve-bytes 1073741824` is the CLI's mandatory **memory** reservation
argument (1–4 GiB); per Intent018 no free-space query or gate is applied. The
authoritative no-space invocation/path must be the one named by O4Sa/UNZbw —
this plan does not invent a guard bypass. `PX_BASELINE` must be the exact
coordinator-pinned baseline; the example path is a placeholder to be confirmed
by UNZbw before execution, not an asserted hash.

## Queue request to UNZbw (posted separately, no slot taken)

Queue one named, bounded IDBA-UD conservative rebuild + nonclinical E2E after
P1 final-MAX and the SAVAGE/Unicycler/remap work, with exact owner, slot, STOP,
rollback, unexpired epoch and the new image identity above; report real image
ID/digest, binary hash, fixture exit codes/logs and receipts. No promotion,
qualification, registry change or frozen-image change is requested.

## Blockers (current)

1. P1 final-MAX not complete (awaiting Intent018-compliant runtime).
2. SAVAGE fresh build and remap dispatch queued ahead; Unicycler catch-up live.
3. No named UNZbw slot/STOP/rollback for this lane yet. These are sequencing
   and authority blockers only — **not** disk/space.

No clinical data, no fabricated outcome, no old-receipt mutation.
