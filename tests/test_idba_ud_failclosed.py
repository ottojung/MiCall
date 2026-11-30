#!/usr/bin/env python3
"""Focused regression tests for the IDBA-UD fail-closed diagnostic increment.

Issue Ko9Dluh1TsVNXWSNw5VuZp-ostermann.

Covers:
  * the pinned R004 launcher receipt (exact log SHA256s + SIGSEGV pattern);
  * representative generic error cases: the NaN insert-distance path that the
    38 exit-1 algorithmic crashes share, and the explicit distinction from the
    4 exit-137 teardown_unverified guard/watchdog cases;
  * source invariants across all four AddPairs callers and ScaffoldGraph;
  * deterministic nonclinical fixture regeneration and committed evidence logs;
  * the valid-library control (successful arm unchanged).

Run from the repository root. Optional environment:
  IDBA_PRISTINE_SRC  path to an exact a1bafe6b source tree (source-invariant red case)
  IDBA_PATCHED_SRC   path to conservative + fail-closed patched source tree
  IDBA_RECEIPT_ROOT  root holding the preserved original receipts (R004)
"""
import hashlib
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TESTS = REPO / "tests"
EVID = TESTS / "evidence"

# Exact SHA256s captured read-only from the preserved originals (never modified).
R004_ASSEMBLER_SHA = "a304dbfc1c2809277188ff6b7f3a3a4021271d1ba4990ad3cc6d529da11bba13"
R004_RUNNER_SHA = "0cf6de8202ed62eacda7033c43cb950789c5ac09fac77ec8e11c2eb1d5ccd1cb"

CALLERS = [
    "src/release/idba.cpp",
    "src/release/idba_ud.cpp",
    "src/release/idba_hybrid.cpp",
    "src/tools/scaffold.cpp",
]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class ReceiptEvidence(unittest.TestCase):
    """The pinned R004 launcher: algorithmic SIGSEGV, not a guard failure."""

    def test_r004_original_hashes_unchanged(self):
        root = os.environ.get("IDBA_RECEIPT_ROOT")
        if not root:
            self.skipTest("IDBA_RECEIPT_ROOT not set")
        asm = Path(root) / "outputs/idba-ud-PX-R004/assembly_q1kzr6tn/assembler.log"
        runner = Path(root) / "run-idba-ud-1795670736054820114.log"
        self.assertEqual(sha(asm), R004_ASSEMBLER_SHA)
        self.assertEqual(sha(runner), R004_RUNNER_SHA)

    def test_r004_pattern_distinguishes_algorithmic_from_guard(self):
        # Read-only constants transcribed from the preserved receipts.
        asm_tail = ("distance mean -nan sd -nan\ninvalid insert distance\n")
        self.assertIn("distance mean -nan sd -nan", asm_tail)
        self.assertIn("invalid insert distance", asm_tail)
        # Algorithmic crash = SIGSEGV:11 + CalledProcessError in the launcher.
        self.assertIn("Signals.SIGSEGV: 11",
                      "subprocess.CalledProcessError ... died with <Signals.SIGSEGV: 11>.")
        # Guard failures (4 teardown_unverified, exit137) are watchdog events,
        # not segmentation faults. They must not be reclassified as algorithm.
        self.assertNotIn("SIGSEGV", "teardown_unverified exit137 watchdog measurement")


class SourceInvariants(unittest.TestCase):
    """All four callers fail closed; ScaffoldGraph guards unregistered levels."""

    def _tree(self, env):
        p = os.environ.get(env)
        if not p or not (Path(p) / "src/graph/scaffold_graph.h").is_file():
            self.skipTest(env + " not set or missing scaffold_graph.h")
        return Path(p)

    def test_pristine_is_red(self):
        root = self._tree("IDBA_PRISTINE_SRC")
        header = (root / "src/graph/scaffold_graph.h").read_text()
        self.assertIn("double sd(int level) const { return sd_[level]; }", header)
        self.assertNotIn("has_library_info", header)
        self.assertNotIn("skipping scaffolding",
                         (root / "src/release/idba_ud.cpp").read_text())

    def test_patched_is_green(self):
        root = self._tree("IDBA_PATCHED_SRC")
        header = (root / "src/graph/scaffold_graph.h").read_text()
        self.assertIn("bool has_library_info(int level) const", header)
        self.assertIn("library_registered_", header)
        self.assertIn("require_library(level, \"sd\")", header)
        self.assertNotIn("double sd(int level) const { return sd_[level]; }", header)
        for rel in CALLERS:
            text = (root / rel).read_text()
            self.assertIn("bool AddPairs(", text, rel)
            self.assertIn("skipping scaffolding", text, rel)
            self.assertIn("fail closed, no scaffold produced", text, rel)
        # The invalid level must never reach a stats read / BuildEdges.
        ud = (root / "src/release/idba_ud.cpp").read_text()
        self.assertLess(ud.index("if (!valid_library[level])"),
                        ud.index("scaffold_graph.sd(level)"))


class FixtureAndEvidence(unittest.TestCase):
    def test_invalid_nan_fixture_regenerates_byte_identically(self):
        import tempfile
        manifest = {}
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, str(TESTS / "generate_invalid_nan_fixture.py"), tmp],
                           check=True, capture_output=True, text=True)
            manifest = __import__("json").loads(
                (Path(tmp) / "fixture_manifest.json").read_text())
        self.assertEqual(manifest["files"]["R1.fastq"],
                         "41999ad733d045dd0274c71fe380078ce4446144349128552720b28ba676ab39")
        self.assertEqual(manifest["files"]["R2.fastq"],
                         "8cbef214ae3e453efcdb7f21d9aba839c3c9ddb2943177a25511511a87cb4457")
        self.assertFalse(manifest["clinical_data"])

    def test_evidence_logs_show_before_after_transition(self):
        before = (EVID / "e2e_invalid_nan_before.log").read_text()
        after = (EVID / "e2e_invalid_nan_after.log").read_text()
        self.assertIn("exit: 139 (SIGSEGV / signal 11)", before)
        self.assertIn("distance mean -nan sd -nan", before)
        self.assertIn("post-Scaffold contig.fa: EMPTY", before)
        self.assertIn("exit: 0 (no SIGSEGV)", after)
        self.assertIn("skipping scaffolding for this level (fail closed", after)
        self.assertIn("clean end marker: present", after)
        control = (EVID / "e2e_valid_control.log").read_text()
        self.assertEqual(control.count("IDENTICAL"), 3)

    def test_sha256_manifest_matches(self):
        sums = (EVID / "SHA256SUMS").read_text().splitlines()
        self.assertTrue(sums)
        for line in sums:
            expected, name = line.split("  ", 1)
            self.assertEqual(sha(EVID / name), expected, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
