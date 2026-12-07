#!/usr/bin/env python3
"""Stacked fail-closed invariants for the IDBA-UD scaffolding crash fix.

Applies on top of the conservative base (bool AddPairs + valid_library skip):
every unregistered library level must emit a genuine stderr diagnostic and
produce no scaffold, and the defense-in-depth accessor guard must never
silently fabricate statistics. Bounded/offline: reads source only, no build
and no live mutation.

Stacked tree verified byte-identical (5/5 files) to the A/B-tested src-patched
tree; invalid-insert behavior is exit 0 with the fail-closed diagnostic and
contig.fa == contig-100.fa pass-through (no SIGSEGV, nothing fabricated), and
valid 1-thread inputs are byte-identical pristine==patched.
"""
from pathlib import Path
import sys

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]

CALLERS = [
    "src/release/idba.cpp",
    "src/release/idba_ud.cpp",
    "src/release/idba_hybrid.cpp",
    "src/tools/scaffold.cpp",
]

DIAG = "fail closed, no scaffold produced"

failures = []


def require(cond, label):
    if not cond:
        failures.append(label)


for rel in CALLERS:
    text = (ROOT / rel).read_text()
    require(DIAG in text, f"{rel}: missing fail-closed diagnostic")
    require("has an invalid insert distance; skipping scaffolding" in text,
            f"{rel}: missing invalid-insert diagnostic")
    require("std::cerr" in text, f"{rel}: diagnostic must go to stderr")
    # The diagnostic must sit on the invalid path: between the validity check
    # and the sd(level) read, with a continue before any scaffolding.
    spos = text.find("scaffold_graph.sd(level) * 4")
    dpos = text.find(DIAG)
    require(0 <= dpos < spos, f"{rel}: diagnostic must precede sd(level)")
    require("continue;" in text[max(0, dpos - 2000):spos],
            f"{rel}: invalid level must continue before scaffolding")

graph = (ROOT / "src/graph/scaffold_graph.h").read_text()
require("has_library_info" in graph, "graph: missing has_library_info")
require("library_registered_" in graph, "graph: missing registration tracking")
require("library_registered_[level] = true;" in graph,
        "graph: set_library_info must register the level")
require("require_library" in graph, "graph: missing require_library guard")
require("refusing to fabricate scaffolding" in graph,
        "graph: accessor guard must state it refuses to fabricate")
require("std::cerr" in graph, "graph: accessor guard must emit a diagnostic")
# Registered levels return exactly the stored values (valid path unchanged):
# each accessor returns the stored vector entry when require_library passes.
for expr in ("? read_length_[level] : 0", "? expected_coverage_[level] : 0.0",
             "? mean_[level] : 0.0", "? sd_[level] : 0.0"):
    require(expr in graph, f"graph: valid path must still {expr}")
# Resizing for a higher level must not validate an unregistered lower level.
require("library_registered_.resize(level+1, false)" in graph,
        "graph: registration vector must resize with false defaults")

# The conservative base invariants still hold everywhere on the stacked tree.
for rel in CALLERS:
    text = (ROOT / rel).read_text()
    require("bool AddPairs(" in text, f"{rel}: AddPairs must still return bool")
    require("return false;" in text, f"{rel}: invalid estimate must still return false")
    require("return true;" in text, f"{rel}: valid estimate must still return true")

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print("PASS: stacked fail-closed invariants across all four callers + header guard")
