#!/usr/bin/env python3
"""Source-level regression invariants for the conservative IDBA-UD fix.

Checks that an invalid library estimate can never reach library-stat accessors
or edge construction, across every AddPairs caller, and that the valid path is
unchanged. Bounded/offline: reads source only, no build and no live mutation.

Stacked-form note (failclosed layer on top of the conservative base): the
fail-closed diagnostic patch keeps every conservative invariant (bool AddPairs,
valid_library tracking, skip-before-stats) and adds a genuine stderr diagnostic
plus a defense-in-depth accessor guard in scaffold_graph.h. The graph-accessor
check below therefore accepts EITHER the pure-conservative raw accessor OR the
stacked guarded form (require_library with diagnostic + explicit registration).
The idba_hybrid check accepts EITHER the single-line guard OR the stacked
library_ok form, since both check the AddPairs result before any sd(level) read
and both leave last_contig_file unchanged on the invalid path.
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
    # Accessors: pure-conservative raw form OR stacked guarded form.
    graph = (ROOT / "src/graph/scaffold_graph.h").read_text()
    raw_sd = "double sd(int level) const { return sd_[level]; }" in graph
    guarded = ("has_library_info" in graph
               and "require_library" in graph
               and "refusing to fabricate scaffolding" in graph
               and "library_registered_[level] = true;" in graph)
    require(raw_sd or guarded,
            "scaffold_graph.h: sd() must be raw (conservative) or guarded "
            "(failclosed stacked form with diagnostic + registration)")
    if guarded:
        # Guarded zeros are never silent: every neutral return is dominated by
        # require_library, which emits a genuine diagnostic on the error path.
        require('require_library(level, "sd")' in graph,
                "scaffold_graph.h: sd() neutral return must go through require_library")
        require("std::cerr" in graph,
                "scaffold_graph.h: unregistered-level read must emit a diagnostic")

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
    # Pure-conservative single-line guard OR stacked library_ok form.
    direct_guard = "if (!AddPairs(level, scaffold_graph, last_contig_file, read_files[level]"
    stacked_guard = "bool library_ok = AddPairs(level, scaffold_graph, last_contig_file, read_files[level]"
    stacked_check = "if (!library_ok)" in text
    gpos = text.find(direct_guard)
    if gpos < 0 and stacked_guard in text and stacked_check:
        gpos = text.find(stacked_guard)
    spos = text.find("scaffold_graph.sd(level) * 4")
    require(0 <= gpos < spos, f"{rel}: AddPairs bool guard must precede sd(level)")
    # The invalid path must continue before any scaffolding: a continue must
    # appear between the guard and the sd(level) read.
    segment = text[gpos:spos] if 0 <= gpos < spos else ""
    require("continue;" in segment,
            f"{rel}: invalid level must continue before any scaffolding")
    # The invalid path must not overwrite last_contig_file: no assignment to it
    # may appear between the guard and the sd(level) read.
    guard_end = text.find("AddPairs(level, scaffold_graph, last_contig_file")
    gseg = text[guard_end:spos] if 0 <= guard_end < spos else ""
    require("last_contig_file =" not in gseg and "last_contig_file=" not in gseg,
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
