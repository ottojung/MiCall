"""Source-only Unicycler packaging repair, overlay recipe and smoke checks.

The frozen PX Unicycler donor image staged ``unicycler_pkg/`` without
``gene_data/``. Upstream ``setup.py`` only copied two FASTA files in a custom
``install`` command, while ``MANIFEST.in`` included only ``LICENSE``; an sdist
or wheel therefore lacks ``start_genes.fasta`` and a completed circular
replicon fails during rotation. This module verifies the exact source patch,
sdist member bytes, an installed-path overlay, and circular-replicon rotation.
Nothing here builds or mutates an OCI image, runs a benchmark, or writes
outside the caller's temporary directory. No available-space query/gate.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

SCHEMA = "ivanka.px.unicycler-packaging-smoke.v2"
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
NATIVE_MODULE_SHA256 = (
    "293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668")
CLINICAL_CODE = {
    "/opt/micall/micall/core/benchmark_assembler.py":
        "3848b4442b5015057fce79c5cfc8ecc761d1713fb7c59834929e6a147883bdc0",
    "/opt/micall/micall/core/denovo.py":
        "7294ebb59cd0504d47e179afdf04e4c8bb7c272dbbbdcabdd8ac8b07191b7c39",
}
OVERLAY_TARGET = "opt/Unicycler/unicycler/gene_data"
REPAIR_IDENTITY_SCHEMA = "ivanka.px.unicycler.gene-data-repair-identity.v1"
RECEIPT_R029 = "605e4757e1a93db59cda8999c8a809f7e99aafaa5fb781a6796d994ef727a4d0"
ASSEMBLER_LOG_R029 = (
    "4e0e9b5055b467133edaa0c5333a9f8c39b7e0c9ccab925e9670b23adbeff500")
DEFAULT_OVERLAY = (Path(__file__).resolve().parents[1] / "docs/bench" /
                   "px-unicycler-gene-data-overlay")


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


def verify_recipe(overlay):
    """Verify the prospective overlay recipe and immutable identity manifest."""
    overlay = Path(overlay)
    identity = json.loads((overlay / "repair-identity.json").read_text())
    if identity.get("schema") != REPAIR_IDENTITY_SCHEMA:
        raise ValueError("unknown repair identity schema")
    if (identity.get("base_final_image") != FINAL_IMAGE
            or identity.get("base_final_manifest") != FINAL_MANIFEST):
        raise ValueError("repair identity base image drift")
    if identity.get("overlay_files") != GENE_DATA:
        raise ValueError("repair identity gene data drift")
    if (identity.get("native_module", {}).get("sha256") != NATIVE_MODULE_SHA256
            or identity.get("clinical_code") != CLINICAL_CODE):
        raise ValueError("repair identity native/clinical drift")
    if (identity.get("post_build_image_id") is not None
            or identity.get("post_build_manifest") is not None):
        raise ValueError("recipe must not fabricate a post-build image ID")
    if identity.get("qualifying") is not False:
        raise ValueError("repair must remain nonqualifying")
    containerfile = (overlay / "Containerfile").read_text()
    for needle in (["FROM " + FINAL_IMAGE, "COPY gene_data/ /" + OVERLAY_TARGET + "/",
                    NATIVE_MODULE_SHA256] + list(GENE_DATA.values()) +
                   list(CLINICAL_CODE.values())):
        if needle not in containerfile:
            raise ValueError("Containerfile lacks exact pin: " + needle[:16])
    if "rm -rf /opt/micall" in containerfile or "FROM scratch" in containerfile:
        raise ValueError("Containerfile would mutate clinical/base payload")
    build = (overlay / "build.sh").read_text()
    for needle in ("UNICYCLER_REPAIR_TOKEN", "UNICYCLER_REPAIR_STOP",
                   "fail_closed_guard", "active PX leases", "--storage-driver overlay",
                   "--root \"$STORE\"", "--runroot \"$RUNROOT\"", "--pull=never"):
        if needle not in build:
            raise ValueError("build recipe lacks guard/reproducibility pin")
    lowered = build.lower()
    for forbidden in ("df -", "min_workspace", "free_bytes", "reserve"):
        if forbidden in lowered:
            raise ValueError("available-space gate is forbidden (Intent018)")
    sums = (overlay / "SHA256SUMS").read_text()
    for name, expected in GENE_DATA.items():
        if expected + "  gene_data/" + name not in sums:
            raise ValueError("SHA256SUMS drift: " + name)
    return {"identity_schema": identity["schema"], "base_image": FINAL_IMAGE,
            "overlay_files": sorted(GENE_DATA), "ok": True}


def verify_archive_members(archive):
    """Hash exact uncompressed sdist member bytes, not just member names."""
    members = {}
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            if "/gene_data/" not in member.name or not member.name.endswith(".fasta"):
                continue
            name = Path(member.name).name
            if name in members or not member.isfile():
                raise ValueError("ambiguous or nonregular gene-data member: " + name)
            stream = tar.extractfile(member)
            if stream is None:
                raise ValueError("unreadable gene-data member: " + name)
            members[name] = hashlib.sha256(stream.read()).hexdigest()
    if set(members) != set(GENE_DATA) or members != GENE_DATA:
        raise ValueError("sdist gene-data member bytes drift")
    return members


def verify_installed(overlay, root):
    """Stage the overlay at its exact image path and verify installed bytes."""
    overlay, root = Path(overlay), Path(root)
    source = overlay / "gene_data"
    if set(p.name for p in source.iterdir()) != set(GENE_DATA):
        raise ValueError("overlay context lacks exact six FASTA")
    for name, expected in GENE_DATA.items():
        path = source / name
        if path.is_symlink() or not path.is_file() or digest(path) != expected:
            raise ValueError("overlay context drift: " + name)
    target = root / OVERLAY_TARGET
    target.mkdir(parents=True, exist_ok=True)
    installed = {}
    for name, expected in GENE_DATA.items():
        staged = target / name
        shutil.copyfile(source / name, staged)
        if staged.is_symlink() or digest(staged) != expected:
            raise ValueError("installed path drift: " + name)
        installed[name] = digest(staged)
    return {"installed_path": "/" + OVERLAY_TARGET, "sha256": installed}


def _fasta_first(path):
    name, sequence = '', ''
    with Path(path).open() as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith('>'):
                if name:
                    return name.split()[0], sequence
                name = line[1:]
            else:
                sequence += line
    if name:
        return name.split()[0], sequence
    raise ValueError("installed start_genes.fasta has no records")


def _write_stub_tools(directory, installed_fasta):
    directory.mkdir(parents=True, exist_ok=True)
    makeblastdb = directory / "makeblastdb"
    makeblastdb.write_text("#!/bin/sh\nexit 0\n")
    makeblastdb.chmod(0o700)
    tblastn = directory / "tblastn"
    tblastn.write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "args = sys.argv[1:]\n"
        "query = args[args.index('-query') + 1]\n"
        "name = ''\nseq = ''\n"
        "for line in open(query):\n"
        "    line = line.strip()\n"
        "    if line.startswith('>'):\n"
        "        if name:\n            break\n"
        "        name = line[1:].split()[0]\n"
        "    elif name:\n        seq += line\n"
        "if not name or not seq:\n    sys.exit(2)\n"
        "print('%s\\t101\\t%d\\t100.0\\t%d\\t%s\\t1\\t1000' %\n"
        "      (name, 100 + 3 * len(seq), len(seq), seq))\n")
    tblastn.chmod(0o700)
    return makeblastdb, tblastn


def rotation_smoke(source, installed_root, workdir):
    """Run the genuine rotation path against installed gene data with stub BLAST."""
    source, installed_root, workdir = Path(source), Path(installed_root), Path(workdir)
    fasta = installed_root / OVERLAY_TARGET / "start_genes.fasta"
    if fasta.is_symlink() or digest(fasta) != GENE_DATA["start_genes.fasta"]:
        raise ValueError("rotation input is not the installed pinned FASTA")
    query_name, protein = _fasta_first(fasta)
    tools = workdir / "blast-tools"
    blast_dir = workdir / "blast"
    blast_dir.mkdir(parents=True, exist_ok=True)
    makeblastdb, tblastn = _write_stub_tools(tools, fasta)
    script = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "from unicycler.blast_func import find_start_gene\n"
        "from unicycler.misc import reverse_complement\n"
        "seq = 'A' * 100 + 'C' * (3 * len(sys.argv[6]) + 500)\n"
        "hit = find_start_gene(seq, sys.argv[2], 90.0, 95.0, sys.argv[3],\n"
        "                      sys.argv[4], sys.argv[5])\n"
        "rotated = seq[hit.start_pos:] + seq[:hit.start_pos]\n"
        "if hit.flip:\n    rotated = reverse_complement(rotated)\n"
        "print(hit.qseqid + '\\t' + str(hit.start_pos) + '\\t' +\n"
        "      str(hit.flip) + '\\t' + str(len(rotated)) + '\\t' +\n"
        "      rotated[:40])\n")
    completed = subprocess.run(
        ["python3", "-c", script, str(source), str(fasta), str(blast_dir),
         str(makeblastdb), str(tblastn), protein],
        cwd=workdir, capture_output=True, text=True, check=True)
    fields = completed.stdout.strip().split("\t")
    if len(fields) != 5:
        raise ValueError("rotation smoke produced malformed output")
    if fields[0] != query_name or fields[1] != "100" or fields[2] != "False":
        raise ValueError("rotation smoke did not select/rotate the installed start gene")
    expected = ("C" * 40)
    if fields[3] != str(600 + 3 * len(protein)) or fields[4] != expected:
        raise ValueError("rotation smoke produced unexpected rotated sequence")
    return {"query": fields[0], "start_pos": int(fields[1]), "flip": False,
            "rotated_length": int(fields[3]), "rotated_prefix": fields[4]}


def smoke(source, patch, workdir=None, overlay=None):
    """Apply patch, verify sdist bytes, installed overlay and rotation."""
    result = verify_source(source, patch)
    recipe = verify_recipe(overlay or DEFAULT_OVERLAY)
    parent = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="px-unicycler-packaging-"))
    parent.mkdir(parents=True, exist_ok=True)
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
    archive_bytes = verify_archive_members(archives[0])
    installed = verify_installed(overlay or DEFAULT_OVERLAY, parent / "installed")
    rotation = rotation_smoke(source, parent / "installed", parent / "rotation")
    result.update({"schema": SCHEMA, "recipe": recipe,
                   "sdist_sha256": digest(archives[0]),
                   "sdist_member_bytes_sha256": archive_bytes,
                   "installed": installed, "rotation": rotation,
                   "workdir": str(parent), "ok": True})
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--patch", required=True)
    parser.add_argument("--workdir")
    parser.add_argument("--overlay", default=str(DEFAULT_OVERLAY))
    args = parser.parse_args(argv)
    print(json.dumps(smoke(args.source, args.patch, args.workdir, args.overlay),
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
