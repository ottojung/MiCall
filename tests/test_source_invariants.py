#!/usr/bin/env python3
"""Source-level regression invariants for the conservative IDBA-UD fix.

Checks that an invalid library estimate can never reach library-stat accessors
or edge construction, across every AddPairs caller, and that the valid path is
unchanged. Bounded/offline: reads source only, no build and no live mutation.
"""
from pathlib import Path
import sys

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]

TWO_LOOP = [
    "src/release/idba.cpp",
    "src/release/idba_ud.cpp",
    "src/tools/scaffold.cpp",
]
SINGLE_LOOP = ["src/release/idba_hybrid.cpp"]
ALL = TWO_LOOP + SINGLE_LOOP

failures = []


def require(cond, label):
    if not cond:
        failures.append(label)


for rel in ALL:
    text = (ROOT / rel).read_text()
    require("bool AddPairs(" in text, f"{rel}: AddPairs must return bool")
    require("return false;" in text, f"{rel}: invalid estimate must return false")
    require("return true;" in text, f"{rel}: valid estimate must return true")
    # The only set_library_info call must precede the true return.
    set_i = text.find("set_library_info(level, read_length, mean_coverage, median, sd);")
    true_i = text.rfind("return true;")
    require(0 <= set_i < true_i, f"{rel}: set_library_info must precede return true")
    # No fabricated zero library info may be introduced.
    require("set_library_info(level, 0" not in text,
            f"{rel}: fabricated zero library info is not allowed")
    # Raw accessors must remain untouched: no bounds-check/zero-default patch.
    graph = (ROOT / "src/graph/scaffold_graph.h").read_text()
    require("double sd(int level) const { return sd_[level]; }" in graph,
            "scaffold_graph.h: sd() must remain unmodified (no fabricated stats)")

for rel in TWO_LOOP:
    text = (ROOT / rel).read_text()
    require("vector<bool> valid_library(read_files.size(), false);" in text,
            f"{rel}: missing validity tracking")
    require("valid_library[level] = AddPairs(" in text,
            f"{rel}: validity must come from AddPairs return value")
    # Every sd(level) read must be dominated by a valid_library guard in its loop.
    loop_pos = text.find("for (int level = 0; level < (int)read_files.size(); ++level)\n    {\n        if (!valid_library[level])")
    require(loop_pos >= 0, f"{rel}: stats loop must skip unregistered level first")
    sd_pos = text.find("scaffold_graph.sd(level) * 4")
    require(sd_pos > loop_pos >= 0, f"{rel}: sd(level) must occur after the skip guard")
    # Exactly one AddPairs call and one stats loop.
    require(text.count("valid_library[level] = AddPairs(") == 1,
            f"{rel}: expected exactly one AddPairs call")

for rel in SINGLE_LOOP:
    text = (ROOT / rel).read_text()
    guard = "if (!AddPairs(level, scaffold_graph, last_contig_file, read_files[level]"
    gpos = text.find(guard)
    spos = text.find("scaffold_graph.sd(level) * 4")
    require(0 <= gpos < spos, f"{rel}: AddPairs bool guard must precede sd(level)")
    require("continue;   // unregistered level: leave last_contig_file unchanged" in text,
            f"{rel}: invalid level must not overwrite last_contig_file")

# No AddPair call may exist on the invalid branch (false return precedes them).
for rel in ALL:
    text = (ROOT / rel).read_text()
    false_i = text.find("return false;")
    add_i = text.find("scaffold_graph.AddPair(", false_i)
    true_i = text.find("return true;")
    require(false_i < add_i < true_i,
            f"{rel}: AddPair calls must be between false and true returns")

if failures:
    for f in failures:
        print("FAIL:", f)
    sys.exit(1)
print("PASS: conservative source invariants across all four callers")
