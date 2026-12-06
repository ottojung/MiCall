# IDBA-UD stacked fail-closed scaffolding fix — integration provenance

Issue: `Ko9Dluh1TsVNXWSNw5VuZp-ostermann`.
Branch base: `be49ff8a8fccffeaffb4da16177c7e556695f7ad`
(`bench/assembler-idba-ud-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129`),
itself a child of the frozen adapter base `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9`
(`bench/assembler-idba-ud-frozen-8458f9e5`, the `adapter_commit` on the R004 receipt).
No upstream push; origin is the Otto Jung MiCall fork only.

## Native source provenance

- Pinned upstream: `https://github.com/loneknightpy/idba`,
  commit `a1bafe6b012912cd9a76926ec75a98aee6213af6`
  (local audit `/workspace/ivanka-exploratory-ten-20261121/idba-src-audit`).
- `patches/idba-a1bafe6b-conservative-scaffold-fix.patch`,
  sha256 `5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc`
  (inherited from the base branch, unchanged).
- `patches/idba-a1bafe6b-failclosed-diagnostic.patch` (added here),
  sha256 `e0db04d4fe03806a71df2c0b2478e7896779f56f2ccfa1054e0962695bb6adb1`.
  Applies only after the conservative patch (stacked hunks); `git apply --check`
  of the failclosed patch alone against pristine `a1bafe6b` fails by design.

## Crash mechanism (unchanged)

`AddPairs()` returns early on an invalid insert-distance estimate before
`set_library_info()`, the sole writer sizing the library statistics vectors.
`Scaffold()` then evaluated `scaffold_graph.sd(level)` on an unregistered level:
out-of-bounds read → SIGSEGV. The adapter consumes `contig.fa`, which is written
before `Scaffold()`, so native contigs survive the crash path.

## Stacked repair (this commit)

1. Conservative layer (base): `AddPairs()` returns `bool`; every caller records
   per-level validity and skips unregistered levels (no `BuildEdges`,
   `FilterEdges`, `ParseEdges`, stats reads, or `last_contig_file` overwrite).
2. Fail-closed layer (added): each skipped level emits a genuine stderr
   diagnostic (`error: library level … has an invalid insert distance; skipping
   scaffolding for this level (fail closed, no scaffold produced)`); exit stays
   0, no `edgs` fabricated, `contig.fa == contig-100.fa` pass-through.
3. Defense-in-depth header guard: `scaffold_graph.h` gains explicit
   `library_registered_` tracking with `has_library_info()` /
   `require_library()`. Registered levels return exactly the stored values
   (valid path unchanged); unregistered reads emit
   `refusing to fabricate scaffolding` and return a neutral value that callers
   never consume for scaffolding (they skip the level first).

## Test changes (why the base test was touched)

The base branch test asserted the pure-conservative accessor contract
(`double sd(int level) const { return sd_[level]; }`). The stacked header guard
intentionally changes the accessor spelling while preserving the invariant that
no unregistered level is used for scaffolding. `test_idba_ud_conservative_fix.py`
now accepts either the raw or the guarded form (and the `library_ok` guard
spelling in `idba_hybrid.cpp`), with the guarded form required to carry the
diagnostic + registration semantics. New `test_idba_ud_failclosed.py` asserts
the stacked diagnostics, registration, neutral-return dominance, and that the
conservative bool/return/ordering invariants still hold. Both tests pass against
the stacked tree; the updated conservative test also still passes against the
pure-conservative tree.

## Verification actually executed (isolated, read-only)

- Fresh `a1bafe6b` tree: conservative applies cleanly, failclosed applies after
  it; resulting tree byte-identical (`cmp`) to the A/B-tested `src-patched`
  tree on all 5 files (`src/release/idba_ud.cpp`, `src/release/idba.cpp`,
  `src/release/idba_hybrid.cpp`, `src/tools/scaffold.cpp`,
  `src/graph/scaffold_graph.h`).
- Bounded regression `test_idba_ud_bounded.py`: 7 passed (pin, binaries, fixture
  hashes, pristine SIGSEGV 139, patched fail-closed exit 0, valid 1-thread
  byte-identical, 5/5 patch→tree).
- Preflight `test_preflight_horns.py`: 8 passed (hostname, overlay hashes,
  tree identity, binary pins, exit codes/logs, valid-library identity,
  R004 success binding read-only, no-build/no-pilot).
- R004 observed read-only: terminal success under image
  `25787095fa9584f61542d0ce774adac37d97b2cf7202f0d06bb0e50dc0f536ee`
  (adapter `ea51b503`); already repiloted successfully, no further diagnosis.
- Frozen MiCall HEAD observed read-only via `ls-remote`: `8458f9e5…`.

## Not done — no false success

No full `idba_ud`/autotools build, no image rebuild, no end-to-end fixture run
under a new image, no rebenchmark, no new identity binding, no canary, no live
registry/guard/STOP/lease mutation and no old receipt change. Policy: binding
Dec-01 P0-passed / P1-active / PX-backfill; Intent 021 RAM rules unchanged.
Image rebuild/rebenchmark remains a coordinator-owned guarded-boundary decision
(requires `PX_STOP_OWNER`, armed watchdog, idle lanes — none held here).
Acceptance gate: coordinator integration decision on these staged patches.
