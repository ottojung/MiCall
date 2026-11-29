# Independent verification of the conservative IDBA-UD scaffolding fix

Issue: `Ko9Dluh1TsVNXWSNw5VuZp-ostermann` (Ivanka PX, P1).
Verifier: agent `1JGa3tEhF38IvQmCsxX6jc-gleamed` (host `marceline-dev`, verified).
Branch base: published fork head `be49ff8a8fccffeaffb4da16177c7e556695f7ad`
(`bench/assembler-idba-ud-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129`,
`https://github.com/ottojung/MiCall.git`).

## 1. Placement / ownership

Read the full issue and all comments before acting. No host-placement directive
moves this work off `marceline-dev`; the delegated task names this host. Host
verified as `marceline-dev`. All work done in a NEW isolated clone
`/workspace/idba-ud-repair-1JGa3tEhF38IvQmCsxX6jc-20261129`; the pinned source
`/workspace/ivanka-exploratory-ten-20261121/idba-src-audit` (HEAD
`a1bafe6b012912cd9a76926ec75a98aee6213af6`) was read-only and left clean, and
the earlier producer checkouts were not edited.

## 2. Root cause (independently re-derived from the pinned source)

- `src/release/idba_ud.cpp:545` `AddPairs()` calls `EstimateDistance()` and, on
  `median < 0 || median != median || sd != sd || sd > 2*median`, prints
  `invalid insert distance` and `return`s at `:557` — **before**
  `set_library_info()` at `:637`.
- `set_library_info()` (`src/graph/scaffold_graph.h:255`) is the only writer that
  sizes `read_length_`, `expected_coverage_`, `mean_`, `sd_`.
- `Scaffold()` at `:526` still evaluates `scaffold_graph.sd(level) * 4`, and the
  accessor at `scaffold_graph.h:252` is a raw `sd_[level]` — out-of-bounds read
  on an empty/short vector → UB → the recorded SIGSEGV:11 for R004.
- `contig.fa` is written before `Scaffold()`, so a fix that leaves contig output
  and the launcher exit-status check intact preserves native contigs.

## 3. Verification of the prior agent's published work

| Claim | Independent result |
|---|---|
| Conservative fix commit `e54c0994ad712b92e61ab5a086bbe7b6de984aca` | Present; tree `725f6c5b…`, parent `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9`; author/committer Otto Jung `<otto.jung@vauplace.com>`; `%G?=U`, signer Otto Jung, key `1BEDDF96D7B1BA2B`; one genuine `Co-authored-by` for the producer agent |
| Remote branch head | **Corrected:** `git ls-remote` shows `be49ff8a8fccffeaffb4da16177c7e556695f7ad`, not `e54c0994…`. `be49ff8a` is a one-commit follow-up ("Correct provenance diffstat for conservative IDBA-UD fix") ON TOP of `e54c0994…`; both are Otto-signed. No content discrepancy — the producer's claim was accurate when posted. |
| Patch sha256 `5e5155c0…` | Confirmed `5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc`; `git apply --check` against the exact pinned `a1bafe6b` tree succeeds |
| All callers covered | Exactly four `AddPairs` definitions/callers and four `sd(level)` sites exist in the pinned tree; the patch guards all four (`idba.cpp`, `idba_ud.cpp`, `idba_hybrid.cpp`, `tools/scaffold.cpp`). `tools/scaffold.cpp` previously had no invalid-estimate guard at all. |
| No fabricated stats | `scaffold_graph.h` accessors untouched. `BuildEdges`/`ParseEdges`/`FilterEdges` iterate only pairs/edges, and `ExtendPathMulti`'s cross-level loop reads only edges — none exist for an unregistered level, so `ExpectedEdges()` raw indexing is never reached there. |

## 4. Bounded checks actually re-run (exact results)

Reproduce with:
`tests/verify_idba_ud_fix_bounded.sh <pristine-a1bafe6b-tree> <patched-tree>`

- Patch sha256 and `git apply --check`: PASS.
- Source invariants (`tests/test_source_invariants.py`): **pristine exit 1 with 37
  failing invariants; patched exit 0**.
- Bounded C++ harness (real header + `scaffold_graph.cpp` + `basic/math.cpp` +
  `sequence/sequence.cpp`, GCC 15.2, C++11, `-fopenmp`): compiled and
  `PASS: conservative valid-library stats regression`, exit 0.
- `-fsyntax-only` on all four modified translation units: exit 0 each.
- Synthetic nonclinical fixture regenerated deterministically: `R1.fastq`
  `b283763f…`, `R2.fastq` `11bb74da…`, `contig.fa` `e7fbf386…` — all match
  `fixture_manifest.json` (seed 20261129; `clinical_data: false`).
- Captured log: `tests/evidence/independent_bounded_verification_1JGa3tEhF38IvQmCsxX6jc.log`
  sha256 `a5ad612a82de2a9ea7463a1ee22e67bc949022740a7b200a17f4f42e937e4648`.

## 5. Blocker — why the heavy path was NOT taken

- The founder's issue says **no heavy build outside a coordinator grant**. The
  producer requested a named guarded rebuild from UNZbw and no grant has been
  posted on this issue (issue `updatedAt` still `2026-11-29T10:13:55.883Z`).
- Global disk floor: `df -B1 /workspace` shows ~31.2 GB (≈29.1 GiB) available,
  below the guard floor ≈35.43 GB (33 GiB) reported by the PX owner on
  `V9roZ0y80gjXs7WrOCgNbH-moral`. The PX owner is blocked on the same floor.
- Therefore no full `idba_ud`/autotools rebuild, no end-to-end fixture run, no
  image rebuild, no rebenchmark, no new identity binding, and no live
  registry/guard/STOP/lease/receipt mutation was attempted. Old receipts are
  preserved. No exit error was swallowed and no output was fabricated.

## 6. Next (requires a named coordinator grant, not a self-grant)

1. Coordinator clears the disk floor without weakening gates or touching frozen
   originals/receipts/PX tmp.
2. Coordinator posts ONE named grant (exact owner, slot, STOP, rollback,
   unexpired epoch) on this issue and on the PX owner issue; avoid conflicting
   heavy builds.
3. Under that grant, apply `5e5155c0…` to a fresh `a1bafe6b` tree, run the
   bounded rebuild + generated-fixture end-to-end regression, confirm native
   contigs byte-identical on the valid-library path and exit 0 on the invalid
   insert-distance path (no `edgs`, no SIGSEGV), then propose image rebuild /
   rebenchmark under a new identity with exact hashes.
