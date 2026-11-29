"""Hermetic tests for gene-data packaging, overlay and rotation smoke."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from assembler_bench import px_unicycler_packaging_smoke as smoke

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "docs/bench/px-unicycler-gene-data-packaging-20261129.patch"


class PackagingSmokeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.base_setup = (
            b"from setuptools import setup\n"
            b"setup(name='unicycler', packages=['unicycler'])\n")
        (self.source / "setup.py").write_bytes(self.base_setup)
        (self.source / "MANIFEST.in").write_text("include LICENSE\n")
        (self.source / "LICENSE").write_text("GPL-3.0-or-later\n")
        package = self.source / "unicycler"
        package.mkdir()
        (package / "__init__.py").write_bytes(b"")
        (package / "misc.py").write_text(
            "MAP = {'A': 'T', 'T': 'A', 'C': 'G', 'G': 'C'}\n"
            "def reverse_complement(seq):\n"
            "    return ''.join(MAP[x] for x in reversed(seq))\n")
        (package / "blast_func.py").write_text(
            "class BlastHit:\n"
            "    def __init__(self, line, seq_len):\n"
            "        p = line.split('\\t')\n"
            "        self.qseqid = p[0]\n"
            "        self.pident = float(p[3])\n"
            "        self.start_pos = int(p[1]) - 1\n"
            "        self.flip = False\n"
            "def find_start_gene(seq, fasta, ident, cov, blast_dir, makeblastdb, tblastn):\n"
            "    import subprocess\n"
            "    subprocess.run([makeblastdb], cwd=blast_dir, check=True)\n"
            "    out = subprocess.check_output([tblastn, '-query', fasta],\n"
            "                                  cwd=blast_dir, text=True)\n"
            "    return BlastHit(out.strip(), len(seq))\n")
        genes = package / "gene_data"
        genes.mkdir()
        self.gene_bytes = {name: (">test_" + name.replace('.', '_') + "\nM\n").encode()
                           for name in smoke.GENE_DATA}
        for name, blob in self.gene_bytes.items():
            (genes / name).write_bytes(blob)
        self.hashes = {name: hashlib.sha256(blob).hexdigest()
                       for name, blob in self.gene_bytes.items()}
        self.patch = self.root / "test.patch"
        self.patch.write_text("""--- a/setup.py
+++ b/setup.py
@@ -1,2 +1,4 @@
 from setuptools import setup
-setup(name='unicycler', packages=['unicycler'])
+setup(name='unicycler', packages=['unicycler'],
+      package_data={'unicycler': ['gene_data/*.fasta']},
+      include_package_data=True)
--- a/MANIFEST.in
+++ b/MANIFEST.in
@@ -1 +1,2 @@
 include LICENSE
+recursive-include unicycler/gene_data *.fasta
""")
        self.patched_setup = hashlib.sha256(
            b"from setuptools import setup\n"
            b"setup(name='unicycler', packages=['unicycler'],\n"
            b"      package_data={'unicycler': ['gene_data/*.fasta']},\n"
            b"      include_package_data=True)\n").hexdigest()
        self.patched_manifest = hashlib.sha256(
            b"include LICENSE\nrecursive-include unicycler/gene_data *.fasta\n"
        ).hexdigest()
        self.overlay = self.root / "overlay"
        self.overlay.mkdir()
        (self.overlay / "gene_data").mkdir()
        for name, blob in self.gene_bytes.items():
            (self.overlay / "gene_data" / name).write_bytes(blob)
        self.constants = {
            "BASE_SETUP": hashlib.sha256(self.base_setup).hexdigest(),
            "BASE_MANIFEST": hashlib.sha256(b"include LICENSE\n").hexdigest(),
            "PATCHED_SETUP": self.patched_setup,
            "PATCHED_MANIFEST": self.patched_manifest,
            "PATCH_SHA256": hashlib.sha256(self.patch.read_bytes()).hexdigest(),
            "GENE_DATA": self.hashes,
            "FINAL_IMAGE": "fake-image",
            "FINAL_MANIFEST": "sha256:fake-manifest",
            "NATIVE_MODULE_SHA256": "f" * 64,
            "CLINICAL_CODE": {"/opt/micall/a.py": "a" * 64},
        }
        identity = {
            "schema": smoke.REPAIR_IDENTITY_SCHEMA,
            "base_final_image": "fake-image",
            "base_final_manifest": "sha256:fake-manifest",
            "overlay_files": self.hashes,
            "native_module": {"sha256": "f" * 64},
            "clinical_code": {"/opt/micall/a.py": "a" * 64},
            "post_build_image_id": None,
            "post_build_manifest": None,
            "qualifying": False,
        }
        (self.overlay / "repair-identity.json").write_text(json.dumps(identity))
        container = (
            "FROM fake-image\n"
            "COPY gene_data/ /opt/Unicycler/unicycler/gene_data/\n" +
            "RUN " + "f" * 64 + "\n" +
            "\n".join("RUN " + value for value in self.hashes.values()) + "\n" +
            "RUN " + "a" * 64 + "\n" +
            "LABEL org.ottojung.micall.qualifying=false\n")
        (self.overlay / "Containerfile").write_text(container)
        (self.overlay / "build.sh").write_text(
            'UNICYCLER_REPAIR_TOKEN\nUNICYCLER_REPAIR_STOP\n'
            'fail_closed_guard\nactive PX leases\n'
            '--storage-driver overlay\n--root "$STORE"\n'
            '--runroot "$RUNROOT"\n--pull=never\n')
        (self.overlay / "SHA256SUMS").write_text(
            "".join("%s  gene_data/%s\n" % (value, name)
                    for name, value in self.hashes.items()))

    def test_patch_constants_match_real_files(self):
        self.assertEqual(hashlib.sha256(PATCH.read_bytes()).hexdigest(),
                         smoke.PATCH_SHA256)

    def test_smoke_with_fake_source(self):
        with mock.patch.multiple(smoke, **self.constants):
            result = smoke.smoke(self.source, self.patch, self.root / "work",
                                 self.overlay)
        self.assertTrue(result["ok"])
        self.assertEqual(result["sdist_member_bytes_sha256"], self.hashes)
        self.assertEqual(result["installed"]["sha256"], self.hashes)
        self.assertEqual(result["rotation"]["start_pos"], 100)
        self.assertEqual(result["rotation"]["rotated_prefix"], "C" * 40)

    def test_source_drift_fails_closed(self):
        with mock.patch.multiple(smoke, **self.constants):
            (self.source / "setup.py").write_text("drift\n")
            with self.assertRaisesRegex(ValueError, "exact pinned base"):
                smoke.verify_source(self.source, self.patch)

    def test_recipe_drift_fails_closed(self):
        with mock.patch.multiple(smoke, **self.constants):
            build = (self.overlay / "build.sh").read_text()
            (self.overlay / "build.sh").write_text(build + "df -B1 /workspace\n")
            with self.assertRaisesRegex(ValueError, "available-space gate"):
                smoke.verify_recipe(self.overlay)


if __name__ == "__main__":
    unittest.main()
