# IDBA-UD conservative scaffolding fix — source/build provenance

Issue: `Ko9Dluh1TsVNXWSNw5VuZp-ostermann` (owner agent `agent-6QWKCJOoEyOqs7XfUNRVxy-tolly`).
Branch base: published fork adapter commit `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9`
(`bench/assembler-idba-ud-frozen-8458f9e5`, the `adapter_commit` on the R004 receipt).
No upstream push; origin is the Otto Jung MiCall fork only.

## Native source provenance

- Pinned tree: `/workspace/ivanka-exploratory-ten-20261121/idba-src-audit`, detached
  HEAD `a1bafe6b012912cd9a76926ec75a98aee6213af6`, left clean/read-only.
- Isolated conservative clone:
  `/workspace/ivanka-idba-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129`.
- Exact patch: `patches/idba-a1bafe6b-conservative-scaffold-fix.patch`,
  sha256 `5e5155c056284699a927a3b41b05654f7f2db9dd64b4e8d8c4778858613f0bdc`.
  4 files changed, 37 insertions, 15 deletions (final exact diff that was published;
  an earlier intermediate tally of 35/13 is superseded).

## Crash mechanism (verified)

`AddPairs()` in `src/release/idba_ud.cpp:555` returns early on an invalid insert
distance before `set_library_info()` at `:637`. `set_library_info()` is the only
writer that sizes `read_length_`, `expected_coverage_`, `mean_`, `sd_`.
`Scaffold()` at `:526` still evaluates `scaffold_graph.sd(level) * 4`; unchecked
`sd_[level]` on an empty/short vector is UB → SIGSEGV. R004 evidence:
`assembler.log` ends with `distance mean -nan sd -nan` / `invalid insert distance`
and no `edgs` line; `run-idba-ud-1795670736054820114.log:27` records
`SIGSEGV: 11`; receipt `source_commit a1bafe6b…`, `terminal true`.

## Conservative repair

1. `AddPairs()` now returns `bool`: `false` on invalid estimate (before any
   `AddPair()` or `set_library_info()`), `true` only after `set_library_info()`.
2. Every caller tracks/uses that result and **skips the entire level** when
   false — no `BuildEdges()`, `FilterEdges()`, `ParseEdges()`, `Assemble()` or
   stats read for that level. In `idba_hybrid.cpp` the single combined loop
   `continue`s before writing a scaffold or overwriting `last_contig_file`.
3. Library accessors in `src/graph/scaffold_graph.h` are **left unchanged** —
   no fabricated zero statistics are introduced anywhere.

### Callers reviewed

| File | Structure | Guard |
|---|---|---|
| `src/release/idba.cpp` | two loops | `vector<bool> valid_library` from `AddPairs` return |
| `src/release/idba_ud.cpp` | two loops | same |
| `src/release/idba_hybrid.cpp` | single combined loop | `if (!AddPairs(...)) continue;` |
| `src/tools/scaffold.cpp` | two loops, previously had **no** invalid-estimate guard at all | added the same guard plus `valid_library` |

### Invariants

- **No invalid level creates edges:** `AddPairs()` returns false before any
  `scaffold_graph.AddPair()`, so `pairs_` has no entry for that level;
  `BuildEdges()` iterates `pairs_` only, so no edge is built for it.
- **No division by zero:** `ExpectedEdges()` divides by `sd` (`right/sd`,
  `left/sd`) and by `(to - from)`. It is reached only from `ParseEdges()` for
  existing edges. With no edges at an unregistered level it is never called
  for that level. Fabricating `sd = 0` there would have made those divisions
  undefined — which is why the conservative form is preferred.
- **Valid-library behavior unchanged:** on the all-valid path every
  `valid_library[level]` is `true` and `AddPairs()` returns `true`, so the loop
  bodies execute the same operations in the same order with the same
  `set_library_info()` arguments. No assembly, contig-writing or output code is
  touched; `contig.fa` is written before `Scaffold()` and is unchanged by this
  patch. Byte-identical output for valid libraries is therefore a property of
  the unchanged code path (to be confirmed by the granted rebuild).

### Why the earlier bounds patch was provably safe, and why it is not preferred

The bounds-check patch (4 accessors in `scaffold_graph.h`, kept as evidence in
the earlier isolated clone) returned `0/0.0` for unregistered levels and exact
stored values for registered ones. It is **provably safe for the observed
crash**: with no pairs at the invalid level there are no edges, so `sd(level)`
is consumed only by `FilterEdges(min_pairs, 0)`, a no-op length filter; no
division by zero occurs. But it silently masks any future caller that reads
stats for an unregistered level, and it does not protect `ExpectedEdges()`,
which indexes the vectors raw. The conservative form makes the invalid state
explicit at the call site and enforces the no-edges/no-stats invariant instead
of inventing statistics.

## Bounded verification actually executed

Compiler `cc` → GCC 15.2.0, C++11, `-fopenmp`, `-w`, with linux-libre headers
`-idirafter`; `-fsyntax-only` for all four modified translation units: all
exit 0 (logs in `tests/evidence/`).

- `tests/check_idba_ud_conservative_fix.py`: source invariants across all four
  callers. Pristine pin → exit 1 (`tests/evidence/source_invariants_pristine.log`);
  patched clone → exit 0 (`source_invariants_patched.log`).
- `tests/regression_valid_library_stats.cpp`: real `ScaffoldGraph` header +
  `scaffold_graph.cpp`, `basic/math.cpp`, `sequence/sequence.cpp`. Asserts no
  edges without pairs and exact stats on the valid/multi-level path. Exit 0
  (`tests/evidence/runtime_stats_patched.log`).
- Generated fixture: deterministic, purely synthetic **nonclinical** FASTQ
  pair + contig FASTA, seed `20261129`, sha256s in
  `tests/fixtures/idba_ud_invalid_insert/fixture_manifest.json`.

## Not done — no false success

No full `idba_ud`/autotools build, no image rebuild, no end-to-end fixture run,
no rebenchmark, no new identity binding, no canary, no live registry/guard/
STOP/lease mutation and no old receipt change. A **named guarded rebuild** is
requested from coordinator UNZbw and is explicitly sequenced **after P1 and
the missing-methods work**; no self-grant is asserted. Byte-identical valid
output and end-to-end crash elimination remain to be demonstrated under that
grant.
