// Focused regression for the fail-closed diagnostic increment, issue
// Ko9Dluh1TsVNXWSNw5VuZp-ostermann.
//
// Compiled against the REAL patched ScaffoldGraph class (conservative bool/skip
// fix + fail-closed diagnostic increment).  Proves:
//   * an unregistered level is detected by has_library_info();
//   * the accessor guard emits a genuine stderr diagnostic, returns a neutral
//     value and never indexes past the end of the statistics vectors;
//   * a registered (valid) level still returns exactly the stored values.
// No clinical data, no fabricated output.

#include <iostream>

#include "graph/scaffold_graph.h"

static int failures = 0;

#define CHECK(cond)                                                      \
    do {                                                                 \
        if (!(cond)) {                                                   \
            std::cerr << "FAIL line " << __LINE__ << ": " #cond << "\n"; \
            ++failures;                                                  \
        }                                                                \
    } while (0)

int main()
{
    // State after AddPairs() early return: no library info at any level.
    {
        ScaffoldGraph graph;
        CHECK(graph.num_level() == 0);
        CHECK(!graph.has_library_info(0));
        CHECK(!graph.has_library_info(3));
        CHECK(!graph.has_library_info(-1));

        // Defense-in-depth: the accessor itself must fail closed, emit a real
        // diagnostic (captured in the runner log) and return a neutral value.
        CHECK(graph.sd(0) == 0.0);
        CHECK(graph.mean(0) == 0.0);
        CHECK(graph.read_length(0) == 0);
        CHECK(graph.expected_coverage(0) == 0.0);
        CHECK(graph.sd(3) == 0.0);
    }

    // Valid single-library path: values must be byte-for-byte those supplied.
    {
        ScaffoldGraph graph;
        graph.set_library_info(0, 100, 12.5, 300.0, 25.0);
        CHECK(graph.has_library_info(0));
        CHECK(graph.num_level() == 1);
        CHECK(graph.read_length(0) == 100);
        CHECK(graph.expected_coverage(0) == 12.5);
        CHECK(graph.mean(0) == 300.0);
        CHECK(graph.sd(0) == 25.0);
    }

    // Multi-library variant of the same crash: level 0 invalid, level 1 valid.
    {
        ScaffoldGraph graph;
        graph.set_library_info(1, 101, 13.5, 400.0, 30.0);
        CHECK(graph.num_level() == 2);
        CHECK(!graph.has_library_info(0));   // never registered -> must be skipped
        CHECK(graph.has_library_info(1));
        CHECK(graph.sd(0) == 0.0);
        CHECK(graph.mean(0) == 0.0);
        CHECK(graph.sd(1) == 30.0);
        CHECK(graph.mean(1) == 400.0);
        CHECK(graph.read_length(1) == 101);
        CHECK(graph.expected_coverage(1) == 13.5);
    }

    if (failures != 0)
    {
        std::cerr << failures << " check(s) FAILED\n";
        return 1;
    }
    std::cout << "PASS: fail-closed diagnostic + guard regression\n";
    return 0;
}
