"""Hermetic tests for the Unicycler gene-data packaging smoke check."""
import hashlib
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
        package = self.source / "unicycler"
        package.mkdir()
        (package / "__init__.py").write_bytes(b"")
        genes = package / "gene_data"
        genes.mkdir()
        (self.source / "LICENSE").write_text("GPL-3.0-or-later\n")
        for name in smoke.GENE_DATA:
            (genes / name).write_bytes(name.encode())
        self.hashes = {name: hashlib.sha256(name.encode()).hexdigest()
                       for name in smoke.GENE_DATA}
        patch_text = """--- a/setup.py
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
"""
        self.patch = self.root / "test.patch"
        self.patch.write_text(patch_text)
        self.patched_setup = hashlib.sha256(
            b"from setuptools import setup\n"
            b"setup(name='unicycler', packages=['unicycler'],\n"
            b"      package_data={'unicycler': ['gene_data/*.fasta']},\n"
            b"      include_package_data=True)\n").hexdigest()
        self.patched_manifest = hashlib.sha256(
            b"include LICENSE\nrecursive-include unicycler/gene_data *.fasta\n"
        ).hexdigest()

    def fake_constants(self):
        return {
            "BASE_SETUP": hashlib.sha256(self.base_setup).hexdigest(),
            "BASE_MANIFEST": hashlib.sha256(
                (self.source / "MANIFEST.in").read_bytes()).hexdigest(),
            "PATCHED_SETUP": self.patched_setup,
            "PATCHED_MANIFEST": self.patched_manifest,
            "PATCH_SHA256": hashlib.sha256(
                self.patch.read_bytes()).hexdigest(),
            "GENE_DATA": self.hashes,
        }

    def test_patch_constants_match_real_files(self):
        self.assertEqual(hashlib.sha256(PATCH.read_bytes()).hexdigest(),
                         smoke.PATCH_SHA256)

    def test_smoke_with_fake_source(self):
        with mock.patch.multiple(smoke, **self.fake_constants()):
            result = smoke.smoke(self.source, self.patch, self.root / "work")
        self.assertTrue(result["ok"])
        self.assertEqual(len(result["sdist_gene_data"]), len(smoke.GENE_DATA))

    def test_source_drift_fails_closed(self):
        with mock.patch.multiple(smoke, **self.fake_constants()):
            (self.source / "setup.py").write_text("drift\n")
            with self.assertRaisesRegex(ValueError, "exact pinned base"):
                smoke.verify_source(self.source, self.patch)


if __name__ == "__main__":
    unittest.main()
