# Prospective minimal gene-data overlay (NOT built)

This directory contains an exact, reproducible, **source-only** plan to repair
PX-R029's packaging failure without rebuilding or mutating the frozen donor,
final image, clinical code, native module or receipts. No slot/STOP is claimed.

## Exact inputs

- Base final image: `bec004a8d0e134a06c39d45ee17d38dd53d1e536783ae61e80242143501c2a9a`
- Base manifest: `sha256:7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411`
- Six gene-data FASTA from Unicycler source `1429301eb24df9162f3c9386e8522f942594ae42`,
  exact hashes in `repair-identity.json`.
- Native `cpp_functions.so` and two clinical adapter files are verified inside
  the overlay build and are never copied over.
- Identity schema: `ivanka.px.unicycler.gene-data-repair-identity.v1`, version
  `gene-data-repair-20261129-r1`, `qualifying=false`.

## Stage build context (source-only, allowed now)

1. Verify the pinned source checkout is at `1429301e…` and its six FASTA match
   `repair-identity.json`.
2. Create a clean context directory with this `Containerfile` and a `gene_data/`
   subdirectory containing exactly the six FASTA copied from that source.
3. Run `python3 -m assembler_bench.px_unicycler_packaging_smoke --source <src> --patch
   docs/bench/px-unicycler-gene-data-packaging-20261129.patch --workdir <tmp>`:
   it must return `ok=true`, all six archive **member bytes** hash-verified,
   all six installed-path bytes hash-verified, and rotation smoke pass.

## Guard-authorized build (NOT performed here, future boundary only)

- Wait for UNZbw named boundary: ZERO active leases, supervisor down, exact STOP
  owner, watchdog ready, no P1 slot conflict, and explicit repair authorization.
- Use the pinned Podman store
  (`graphroot=/workspace/ivanka-exploratory-podman-20261121/store`,
  `runroot=/workspace/ivanka-exploratory-podman-20261121/run`,
  `driver=overlay`) and build ONLY the `Containerfile` in this directory.
- Record the new image ID and manifest digest in the build receipt and backfill
  `post_build_image_id` / `post_build_manifest` in a signed identity update.
- Smoke the new image with the same installed-path byte check and circular
  replicon rotation check before any PX registry change.
- No available-space query or gate is used at any step (Intent018).
- Recipe exact hashes: `Containerfile cb271685…`, `build.sh 0ed81976…`,
  `repair-identity.json 7eb09145…`, `SHA256SUMS 52510d6a…`.
- Source-only verification result: smoke schema
  `ivanka.px.unicycler-packaging-smoke.v2`, `ok=true`, six sdist member bytes,
  six installed-path bytes and circular rotation all verified; 4/4 hermetic tests.
- Do not relabel `bec004a8…`/`7eded278…`; do not overwrite any receipt;
  do not promote the repaired image without separate owner review.
