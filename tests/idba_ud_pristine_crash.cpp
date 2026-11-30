// Bounded reproduction of the pinned a1bafe6b SIGSEGV, issue
// Ko9Dluh1TsVNXWSNw5VuZp-ostermann.
//
// Scaffold() in src/release/idba_ud.cpp evaluates, for every read level:
//     scaffold_graph.FilterEdges(option.min_pairs, scaffold_graph.sd(level) * 4);
// AddPairs() returns early on an invalid median/sd without ever calling
// set_library_info(), so sd_ is an empty vector at that level.  Reading
// sd_[level] then indexes past the end of the vector: undefined behaviour and,
// on an -O2 non-asserting build, a SIGSEGV (signal 11) -- exactly the terminal
// status recorded in the R004 receipt runner log.
//
// This driver uses the REAL pinned ScaffoldGraph class and reproduces that one
// expression on a graph with no registered library information.  It is only
// expected to compile/run against the pristine (unpatched) header.  No clinical
// data, no fabricated output.

#include <iostream>

#include "graph/scaffold_graph.h"

int main()
{
    ScaffoldGraph graph;  // level 0 was never registered (AddPairs early return)
    if (graph.num_level() != 0)
    {
        std::cerr << "setup error: expected an unregistered graph\n";
        return 2;
    }

    // Exact equivalent of idba_ud.cpp:526 after an invalid insert distance.
    volatile double filter_min_length = graph.sd(0) * 4;
    std::cout << "filter_min_length " << filter_min_length << std::endl;
    return 0;
}
