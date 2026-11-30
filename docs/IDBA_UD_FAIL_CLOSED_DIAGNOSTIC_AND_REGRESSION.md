# IDBA-UD fail-closed diagnostic and focused regression

Issue `Ko9Dluh1TsVNXWSNw5VuZp-ostermann`. Owner `agent-WF5m2YyS7uYbb2ZYoTkiWK-later`,
host `marceline-dev`. PX nonqualifying assembler backfill; no Viche/billy-dev work,
no P1 slot taken, no shared benchmark worker touched.

## Provenance (exact pins)

- Native source: `/workspace/ivanka-exploratory-ten-20261121/idba-src-audit`,
  HEAD `a1bafe6b012912cd9a76926ec75a98aee6213af6` (read-only; untouched).
- Base fix: `patches/idba-a1bafe6b-conservative-scaffold-fix.patch`, SHA256
  `5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc`
  (published earlier as commit `e54c0994`, branches `bench/…-conservative-fix-…`
  and `antonina/idba-ud-guarded-build-prep-…`).
- This increment: `patches/idba-a1bafe6b-failclosed-diagnostic.patch`, SHA256
  `e0db04d4fe03806a71df2c0b2478e7896779f56f2ccfa1054e0962695bb6adb1`.
  It applies cleanly **on top of** the base fix on the exact pin.
- Compiler: GCC 15.2.0 at
  `/gnu/store/pdsp8rhjj3vwjw01wv2555rfdxkgph7j-gcc-15.2.0/bin/g++`,
  linux-libre headers `-idirafter`, `-std=gnu++11 -O1 -fopenmp` (binary) and
  `-O2 -DNDEBUG` (bounded harness).
- Fixtures: deterministic synthetic **nonclinical** data; no clinical export,
  no truth/reference guidance, no live-registry mutation.
- Original receipts preserved read-only; R004 hashes verified unchanged
  (`a304dbfc…` assembler.log, `0cf6de82…` runner log).

## Root cause (independently re-derived from the pin)

`src/release/idba_ud.cpp`:

1. `Scaffold()` (around line 521) calls `AddPairs(level, …)` for every read level.
2. `AddPairs()` calls `EstimateDistance()`; when the distance histogram is empty
   (`mean == NaN`, `sd == NaN`) or `sd > 2*median`, it prints
   `invalid insert distance` and returns **before** `set_library_info()` (line 637).
3. `set_library_info()` is the only writer that sizes `read_length_`,
   `expected_coverage_`, `mean_` and `sd_`. After the early return those vectors
   are empty (or too short) for that level.
4. The second `Scaffold()` loop (line 526) unconditionally evaluates
   `scaffold_graph.FilterEdges(min_pairs, scaffold_graph.sd(level) * 4)`.
   `sd(level)` is `sd_[level]` — a raw `std::vector::operator[]` past the end:
   undefined behaviour. On the pinned, optimized launcher build this is a
   SIGSEGV (signal 11), exactly the terminal status in the R004 receipt
   (`run-idba-ud-1795670736054820114.log`: `CalledProcessError … <Signals.SIGSEGV: 11>`),
   with `assembler.log` ending in `distance mean -nan sd -nan` /
   `invalid insert distance` and no `edgs` line.
5. `ExpectedEdges()` in `scaffold_graph.cpp` also indexes the four vectors raw,
   so a bounds-only accessor patch would not protect that path. The robust fix
   must make the invalid level produce **no pairs and no edges**, so neither
   `sd(level)` nor `ExpectedEdges()` is ever reached with unregistered stats.

The adapter consumes `contig.fa`, which `Scaffold()` writes only **after** the
level loop; on the pristine crash it is left empty (`0` bytes). Hence the crash
destroys the native contigs the adapter needs.

## The fix

Base (conservative) fix — already published: `AddPairs()` returns `bool`
(`false` only on the invalid-estimate early return, `true` after
`set_library_info()`); all four callers skip a `false` level so no edges or
statistics are produced for it. `ExpectedEdges()` is never reached for an
unregistered level. Valid-library behaviour and the native assembly arm are
unchanged.

This increment — fail-closed diagnostic and a correct, testable guard:

- `ScaffoldGraph::has_library_info(level)` plus a `library_registered_` bitmap
  set only by `set_library_info()`. Vector *size* is deliberately not used as
  the registration test: `set_library_info(1, …)` resizes all vectors to length
  2, which would otherwise make an invalid level 0 look registered (the
  multi-library gap case, representative of generic error cases).
- The four accessors now route through `require_library(level, what)`, which
  emits a genuine `stderr` diagnostic and returns a neutral value for an
  unregistered level; registered levels return exactly the stored values. This
  is a defense-in-depth safety net, not the primary guard.
- Every `Scaffold()` skip branch emits a genuine fail-closed diagnostic, e.g.
  `error: library level 0 has an invalid insert distance; skipping scaffolding
  for this level (fail closed, no scaffold produced)`. No exit status is
  swallowed and no scaffold output is fabricated; the native contigs written
  from the assembly arm are preserved.

All four modified translation units pass `-fsyntax-only` with GCC 15.2.0.

## Reproduction and validation (genuine, bounded, local)

No container image, registry, frozen tag, guard/STOP/lease or old receipt was
touched. A full `idba_ud` and `fq2fa` binary were compiled directly from the
exact pin in an isolated directory and run on generated nonclinical fixtures.

Before/after evidence logs (SHA256 in `tests/evidence/SHA256SUMS`):

- `e2e_invalid_nan_before.log` — SHA256
  `31c2443de4e4d35c20ee128f0978c15c8d679f0511dd34c75b1b80591f29b88a`.
  Pristine `idba_ud` on the NaN fixture: `exit=139 (SIGSEGV / signal 11)`,
  log ends `distance mean -nan sd -nan` / `invalid insert distance`, native
  `contig-100.fa` sha256 `293dbc33…`, post-Scaffold `contig.fa` EMPTY, no clean
  `end` marker. This matches the pinned R004 launcher record.
- `e2e_invalid_nan_after.log` — SHA256
  `782605ce4ec52608823c76495c95309cd9f10033bf33cf26df50d3e0d39dceb7`.
  Patched binary on the same fixture: `exit=0`, no SIGSEGV, genuine stderr
  diagnostic, no `edgs` line, `contig.fa` sha256 `293dbc33…` (equals the native
  `contig-100.fa`), clean `end` marker present.
- `e2e_valid_control.log` — SHA256
  `14baf7efdcc27bb6661ca2b08c30e4881ef4c2bc6ffb1f6b315078c2b8e54aa1`.
  On the valid-insert control fixture (seed 20261130, insert 180..220,
  deterministic synthetic NONCLINICAL: `R1` sha256 `a4d72c8a…`, `R2` `2c214183…`,
  native `contig.fa` `3b9b16cc…`) pristine and patched produce byte-identical
  `contig.fa`, `contig-100.fa` and `graph-100.fa`; both reach the `edgs 0`
  scaffolding line and exit 0. Successful arm unchanged.

  Provenance correction (`review-idba-d6c6721`): this control was previously
  labelled `R1=b283763f…`, which is the `invalid_insert` fixture (seed 20261129,
  insert 40..2000), not the valid control. Regenerating both profiles with
  `tests/generate_e2e_fixtures.py` reproduces the hashes above; the
  byte-identical outputs described above were produced by the seed-20261130
  `valid_insert` profile, so the "successful arm unchanged" conclusion stands.
  Only the fixture label was misattributed; no source, clinical path or old
  receipt was changed.
- Bounded harness `harness_run_pristine.log` (SHA256
  `c646d99f89256ddd0327a56884ec629d8f806d5abcbdccacade3929b37fec7f6`) shows the
  isolated `sd(0)` OOB at the exact `idba_ud.cpp:526` expression crashing with
  exit 139; `harness_run_patched.log` (SHA256
  `94f0db71b8146e79e364e661e707ba0f4bc901d86aceaca9f74a851268ca3dd0`) shows the
  guard and diagnostic, exit 0, and exact valid-level statistics.

Fixture (`tests/generate_invalid_nan_fixture.py`) regenerates byte-identically:
R1 `41999ad7…`, R2 `8cbef214…`, contig `93498064…`.

`python3 -m unittest tests.test_idba_ud_failclosed -v`: 7 tests OK.

## Algorithm/adapter segmentation vs guard failures

- The **38 native `failed`/exit-1** cases share the algorithmic/adapter
  mechanism reproduced above: `invalid insert distance` → unchecked `sd(level)`
  → SIGSEGV inside the assembler, surfaced by the launcher as
  `CalledProcessError … SIGSEGV: 11`. The source fix addresses this class: they
  now fail closed (diagnostic, no scaffold, native contigs preserved) instead of
  crashing.
- The **4 `killed`/exit-137 `teardown_unverified`** cases are watchdog/teardown
  guard events with measurement/binding records — infrastructure, not a
  segmentation fault. A native source patch cannot and must not "fix" them or
  reclassify them; they remain `teardown_unverified` and are listed as still
  failing (out of scope for this source fix).
- The exact-log-hash join from the 22:42Z audit (`runner_receipt_sha256 ==
  log_sha256`) is used, not chronological guessing. Original receipts preserved.

## What this does not claim

This is source-only evidence from a bounded local build. It does **not** claim
assembler operational completion. A container image rebuild and rebenchmark under
a **new identity**, with a named coordinator boundary (owner/slot/STOP/rollback/
epoch), is still required before any production cutover; frozen images, live
registry and old receipts remain untouched. The issue stays open and no merge is
performed without separate review.
