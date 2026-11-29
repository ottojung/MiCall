# Unicycler PX-R029 packaging failure — source-only repair (NOT executed / NOT built)

Status: **source-only repair and smoke evidence**. No OCI image was built or
mutated, no benchmark arm was rerun, no slot/STOP/lock was claimed, and no
receipt, registry, checkpoint, frozen data or live control was changed.

## Confirmed failure and scope

PX-R029 attempt 1 produced a terminal failure receipt
`unicycler-physical-PX-R029.json` sha256
`605e4757e1a93db59cda8999c8a809f7e99aafaa5fb781a6796d994ef727a4d0` with
`failure_reason=error`, peak RSS 706,187,264 B, image `7eded278…`. Its retained
`assembly_9wsvghli/assembler.log` sha256
`4e0e9b5055b467133edaa0c5333a9f8c39b7e0c9ccab925e9670b23adbeff500` ends in
`FileNotFoundError: [Errno 2] No such file or directory:
'/opt/Unicycler/unicycler/gene_data/start_genes.fasta'` during
`rotate_completed_replicons()`. The assembly itself reached bridged, final-clean
graphs and a complete circular replicon; this is a **packaging defect**, not a
scientific/nonqualifying assembly result.

Retained failure scan: R029 is the **only** preserved Unicycler case with this
packaging traceback. R011 and R012 end in `Error: none of the SPAdes graphs were
suitable for scaffolding in Unicycler`; R024/R027 logs are truncated inside
SPAdes restarts with no gene-data traceback. Do not merge these failure classes.

## Immutable image provenance (unchanged)

| artifact | exact value |
|---|---|
| Unicycler tool source | `1429301eb24df9162f3c9386e8522f942594ae42` |
| MiCall adapter commit | `5ad7874fe193043fa378063efc123018bff546da` |
| adapter `benchmark_assembler.py` | `3848b4442b5015057fce79c5cfc8ecc761d1713fb7c59834929e6a147883bdc0` |
| adapter `denovo.py` | `7294ebb59cd0504d47e179afdf04e4c8bb7c272dbbbdcabdd8ac8b07191b7c39` |
| native `cpp_functions.so` | `293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668` |
| SPAdes core (Debian 3.15.5+dfsg-2 variant) | `26e25faf6be54637d7029052f12d66019935872163cc291f3ed2ab76c1b6a13f` |
| donor image / manifest | `abb7e0ba0c590b2fc1bd7aabb255ee21cbb335a3db06325fb4969c6a6267bf6d` / `sha256:f039e684db6268f92660aaf12fd0926d775178e513982ae528e4138d91eab9fb` |
| final image / manifest | `bec004a8d0e134a06c39d45ee17d38dd53d1e536783ae61e80242143501c2a9a` / `sha256:7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411` |
| image receipt | `03a9167c162b3ba2ea6db819c44af9d450514105497bab08e679a57d2401546f` |
| donor build log / final build log | `ed72f50730e92e56d29b1554896fdd3d7b05bca66acb873e9e4b100ec565523d` / `c163178acf464481a1b5ea132ce0ac06206fb5f70a0c700acc6d36acbdd493f1` |

## Root cause

The donor build staged `unicycler_pkg/` into `/opt/Unicycler/unicycler/`, but
the pinned source's `setup.py` declares no `package_data` and `MANIFEST.in`
contains only `include LICENSE`. The custom `UnicyclerInstall.run` copies only
`start_genes.fasta` and `lambda_phage.fasta` in a direct `setup.py install`, so
a staged sdist/wheel omits the entire `unicycler/gene_data/` directory. R029
reached a complete circular replicon and only then failed when the rotation
path tried to read the missing default FASTA.

## Narrow repair

Patch `docs/bench/px-unicycler-gene-data-packaging-20261129.patch` (sha256
`834c8e928b0a3890d1d8d16bd3cd1a4a1af5c9b86b338a532c11ed2615d441db`) applies
to exact source `1429301e`:

- `setup.py`: add `package_data={'unicycler': ['gene_data/*.fasta']}` and
  `include_package_data=True`;
- `MANIFEST.in`: add `recursive-include unicycler/gene_data *.fasta`.

Base/patched file hashes: `setup.py c14bb311…` → `8f63898d…`;
`MANIFEST.in ff7157a1…` → `8adf5798…`. Exact gene-data FASTA hashes are pinned
in `benchmarks/assembler_bench/px_unicycler_packaging_smoke.py`.

## Verification performed (source-only)

- Hermetic tests: `python3 -m pytest -q benchmarks/test_px_unicycler_packaging_smoke.py` — **3/3 PASS**.
- Negative control: an unpatched sdist of source `1429301e` has **0** gene-data
  entries (sdist `248edfeb3932d2a8b33ee4c456adad6a15890012a92498fae406a102933d4012`).
- Positive control: patched sdist has all six exact gene-data FASTA (sdist
  `8bd4fe17653ea68acecbad3da6e73e75c1c507ec408c25fde4cf38062241dee3`).
- Exact pinned-source smoke: `/tmp/opencode/unicycler-packaging-real-smoke.json`,
  `ok=true`, all six FASTA present and hash-checked.

## Prospective next version only

This patch is **not** applied to the frozen lineage. Any corrected image must be
a new nonqualifying version, built and attested by the owner with a fresh exact
manifest, never by relabeling `bec004a8…`/`7eded278…` or rewriting R029.
Coordinate review, provenance and any future version with UNZbw. No
available-space query or gate is used anywhere in this repair.
