"""Source-only Unicycler packaging repair and immutable smoke checks.

The frozen PX Unicycler donor image staged ``unicycler_pkg/`` without
``gene_data/``. Upstream ``setup.py`` only copied two FASTA files in a custom
``install`` command, while ``MANIFEST.in`` included only ``LICENSE``; an sdist
or wheel therefore lacks ``start_genes.fasta`` and a completed circular
replicon fails during rotation. This module applies the narrow packaging patch
to an exact source copy and verifies that every pinned gene-data FASTA is in
the produced sdist. Nothing here builds or mutates an OCI image, runs a
benchmark, or writes outside the caller's temporary directory.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

SCHEMA = "ivanka.px.unicycler-packaging-smoke.v1"
SOURCE_COMMIT = "1429301eb24df9162f3c9386e8522f942594ae42"
ADAPTER_COMMIT = "5ad7874fe193043fa378063efc123018bff546da"
DONOR_IMAGE = ("abb7e0ba0c590b2fc1bd7aabb255ee21cbb335a3db06325fb4969c6a6267bf6d")
DONOR_MANIFEST = (
    "sha256:f039e684db6268f92660aaf12fd0926d775178e513982ae528e4138d91eab9fb")
FINAL_IMAGE = (
    "bec004a8d0e134a06c39d45ee17d38dd53d1e536783ae61e80242143501c2a9a")
FINAL_MANIFEST = (
    "sha256:7eded2788631859bb0fbe6b6f84f3d28e12d0546e0b11dd5a019b72e1ec4c411")
BASE_SETUP = "c14bb311bc7c85a560feec4acf33f7e0bdea28b3a2165a98420e6f8bdadb51c0"
BASE_MANIFEST = "ff7157a19d43c458aae5102117bdab1eb614ea7fde5fbeaa75d71988150c82c3"
PATCHED_SETUP = "8f63898d9cda439c76dff498dfc63dee7f668c726a1c3ed47409334e8494d01b"
PATCHED_MANIFEST = "8adf5798a7442aed6b314c6035a2ce43d1b081ed9f4353a57b1c66efecc1c928"
PATCH_SHA256 = (
    "834c8e928b0a3890d1d8d16bd3cd1a4a1af5c9b86b338a532c11ed2615d441db")
GENE_DATA = {
    "dnaA.fasta": "af346f97ae74da8d390a5338efb90908fb84360a8d64a222235c6c5c73a7ee24",
    "lambda_phage.fasta":
        "e09be10c6977e5738b574fe1c029b2fb0cbfc4432491baed82cfd70a9124c31b",
    "repA.fasta": "b4892f818770b0e77918475be678fceb6c3f7ae250985afb92941002560b3f80",
    "start_genes.fasta":
        "b71cbfc29c4a0212bfa02b2e091b2f40a7ec2d855e4a301d17ed9d13ecce323d",
    "terL.fasta": "f6db835eacf77055922bf9481ebec7bdead89bdff37d69b8ffae103a1f913735",
    "terS.fasta": "a5df14aa7bf07c3c96589494543bc54471c7ef025e52f249d6b29f3667a36d8a",
}
RECEIPT_R029 = "605e4757e1a93db59cda8999c8a809f7e99aafaa5fb781a6796d994ef727a4d0"
ASSEMBLER_LOG_R029 = (
    "4e0e9b5055b467133edaa0c5333a9f8c39b7e0c9ccab925e9670b23adbeff500")


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_source(source, patch):
    """Verify exact pinned source files and the checked-in packaging patch."""
    source, patch = Path(source), Path(patch)
    setup = source / "setup.py"
    manifest = source / "MANIFEST.in"
    if digest(setup) != BASE_SETUP or digest(manifest) != BASE_MANIFEST:
        raise ValueError("source packaging files are not the exact pinned base")
    patch_sha = digest(patch)
    if PATCH_SHA256 is not None and patch_sha != PATCH_SHA256:
        raise ValueError("packaging patch drift")
    for name, expected in GENE_DATA.items():
        if digest(source / "unicycler" / "gene_data" / name) != expected:
            raise ValueError("gene data drift: " + name)
    return {"source_commit": SOURCE_COMMIT, "setup_sha256": BASE_SETUP,
            "manifest_sha256": BASE_MANIFEST, "patch_sha256": patch_sha,
            "gene_data_sha256": dict(GENE_DATA)}


def smoke(source, patch, workdir=None):
    """Apply the patch in a temp copy and assert the sdist carries gene data."""
    result = verify_source(source, patch)
    parent = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="px-unicycler-packaging-"))
    root = parent / "source"
    if root.exists():
        raise ValueError("temporary source directory already exists")
    shutil.copytree(source, root, symlinks=True)
    subprocess.run(["patch", "-p1", "--silent", "-i", str(Path(patch).resolve())],
                   cwd=root, check=True)
    if digest(root / "setup.py") != PATCHED_SETUP:
        raise ValueError("patched setup.py hash mismatch")
    if digest(root / "MANIFEST.in") != PATCHED_MANIFEST:
        raise ValueError("patched MANIFEST.in hash mismatch")
    dist = parent / "dist"
    dist.mkdir()
    subprocess.run(["python3", "setup.py", "sdist", "--dist-dir", str(dist)],
                   cwd=root, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    archives = list(dist.glob("unicycler-*.tar.gz"))
    if len(archives) != 1:
        raise ValueError("expected exactly one sdist")
    names = set()
    with tarfile.open(archives[0], "r:gz") as tar:
        for member in tar.getmembers():
            if "/gene_data/" in member.name and member.name.endswith(".fasta"):
                names.add(Path(member.name).name)
    missing = sorted(set(GENE_DATA) - names)
    if missing:
        raise ValueError("sdist lacks gene data: " + ",".join(missing))
    result.update({"schema": SCHEMA, "sdist_sha256": digest(archives[0]),
                   "sdist_gene_data": sorted(names),
                   "workdir": str(parent), "ok": True})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--patch", required=True)
    parser.add_argument("--workdir")
    args = parser.parse_args(argv)
    print(json.dumps(smoke(args.source, args.patch, args.workdir),
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
