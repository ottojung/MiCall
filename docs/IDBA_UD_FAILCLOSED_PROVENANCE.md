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
no unregistered level is used for scaffolding. `check_idba_ud_conservative_fix.py`
now accepts either the raw or the guarded form (and the `library_ok` guard
spelling in `idba_hybrid.cpp`), with the guarded form required to carry the
diagnostic + registration semantics. New `check_idba_ud_failclosed.py` asserts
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

## 2026-12-07 continuation: effective fixture and bounded end-to-end A/B

The original fixture (uniform inserts 40..2000) did **not** reach the invalid
path: a real `idba_ud` run on it reported `distance mean 463.726 sd 265.687`
(valid) and exited 0. It was replaced by a deterministic bimodal fixture
(seed `20261129`, 500 pairs, 100 bp reads: 450 pairs at 100 bp insert and 50
pairs at 2000 bp). `tests/test_idba_ud_fixture.py` reconstructs the insert
sizes from the synthetic contigs, mirrors `Histgram::Trim(0.01)`, and asserts
the exact `AddPairs()` rejection condition `sd > 2 * median`; the generator
also refuses to write a fixture that does not satisfy it.

Bounded A/B (a diagnostic build, **not** the autotools release build and not a
qualifying image): the pinned pristine `a1bafe6b` tree and the stacked patched
tree were compiled manually with `cc` (GCC 15.2.0, C++11, `-O0`, `-fopenmp`)
over all 20 library translation units plus `src/release/idba_ud.cpp` and
`src/release/fq2fa.cpp`, with linux-libre 5.15.49 headers via `-idirafter`.
Running the regenerated nonclinical fixture with one thread:

- pristine: `distance mean 211.297 sd 446.181`, `invalid insert distance`,
  then abort in `std::vector<double>::operator[]` out of bounds (exit 134).
  This local libstdc++ enables `_GLIBCXX_ASSERTIONS`; the production build
  without assertions is the same undefined read observed as SIGSEGV in R004.
- stacked: exit 0 with `error: library level 0 has an invalid insert distance;
  skipping scaffolding for this level (fail closed, no scaffold produced)`,
  and `contig.fa` byte-identical to `contig-100.fa` (native contig
  pass-through, nothing fabricated).

No image, registry, receipt, STOP/lease or benchmark was touched; this is
bounded local diagnostic evidence only.

## 2026-12-09 continuation: assembler tool preflight and generic-image CI gap

The fail-closed adapter called `/usr/local/bin/fq2fa` and
`/usr/local/bin/idba_ud` directly. In the generic MiCall image neither binary
exists (the root `Dockerfile` installs IVA only), so the first
`subprocess.run` died with a raw
`FileNotFoundError: /usr/local/bin/fq2fa`. Only the native-tool donor consumed
by `Containerfile.assembler-bench` installs both binaries under
`/usr/local/bin`; this is an image-scope absence, not PATH, Python dependency
or packaging.

`assemble()` now runs an explicit `_require_tools()` preflight: every missing
or non-executable tool is named in one `RuntimeError` together with the
required `Containerfile.assembler-bench` image. It never falls back to
another assembler, swallows the error or fabricates an empty assembly. Unit
tests install executable stand-ins and separately prove the missing,
non-executable and both-missing cases fail before any subprocess.

The `docker-test` and `singularity-test` jobs remain structurally red: they
run the full microtest on the generic image, that microtest always runs the
denovo stage, and its denovo golden expectations are IVA-specific (for
example the `2-HCV-1a` region name). Installing IDBA-UD in that image would
therefore not make those jobs validate this branch. Exempting bench branches
from the generic jobs, or wiring a dedicated assembler-bench microtest, is a
coordinator-owned integration decision; no frozen image or workflow was
changed here.
