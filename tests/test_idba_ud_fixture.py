"""The committed IDBA-UD invalid-insert fixture must really be invalid.

The source-invariant tests prove the guard exists; this test proves the
nonclinical fixture reaches the guarded path. It reconstructs each pair's
insert size from the synthetic contigs and applies the same 1% histogram trim
that IDBA's ``EstimateDistance`` uses, then asserts the exact rejection
condition from ``AddPairs``: ``sd > 2 * median`` (or a NaN estimate).

A fixture that merely looks "inconsistent" is not enough: the original
uniform 40..2000 fixture produced a *valid* estimate on a real idba_ud run
(mean 463.7, sd 265.7) and never exercised the crash path. The bimodal fixture
is verified here without building the native tool.
"""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "idba_ud_invalid_insert"
TRIM_FRACTION = 0.01


def read_fasta(path):
    records = {}
    name = None
    for line in path.read_text(encoding="ascii").splitlines():
        if line.startswith(">"):
            name = line[1:]
            records[name] = []
        else:
            records[name].append(line)
    return {name: "".join(parts) for name, parts in records.items()}


def read_fastq(path):
    lines = path.read_text(encoding="ascii").splitlines()
    assert len(lines) % 4 == 0
    return [(lines[i], lines[i + 1]) for i in range(0, len(lines), 4)]


def revcomp(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def locate(contigs, read):
    hits = [(name, contig.find(read))
            for name, contig in contigs.items() if contig.find(read) >= 0]
    assert len(hits) == 1, f"read is not unique in the synthetic contigs: {hits}"
    return hits[0]


def insert_sizes(contigs, first, second):
    assert len(first) == len(second)
    sizes = []
    for (_, left), (_, right) in zip(first, second):
        left_name, left_start = locate(contigs, left)
        right_name, right_start = locate(contigs, revcomp(right))
        assert left_name == right_name
        sizes.append(right_start + len(right) - left_start)
    return sizes


def trimmed_stats(values, fraction=TRIM_FRACTION):
    """Independent mirror of IDBA Histgram::Trim / mean / sd / median."""
    counts = Counter(values)
    size = len(values)
    trim_size = int(size * fraction / 2 + 0.5)

    for ordered in (sorted(counts), sorted(counts, reverse=True)):
        removed = 0
        for value in ordered:
            if removed + counts[value] <= trim_size:
                removed += counts[value]
                size -= counts[value]
                del counts[value]
            else:
                break

    total = sum(value * count for value, count in counts.items())
    square_total = sum(value * value * count for value, count in counts.items())
    mean = total / size
    sd = math.sqrt(max(square_total / size - mean * mean, 0.0))
    cumulative = 0
    median = None
    for value in sorted(counts):
        cumulative += counts[value]
        if cumulative > size // 2:
            median = value
            break
    return median, mean, sd


def test_manifest_hashes_and_nonclinical_metadata():
    manifest = json.loads((FIXTURE / "fixture_manifest.json").read_text())
    assert manifest["clinical_data"] is False
    assert manifest["live_registry_mutation"] is False
    assert manifest["invalid_insert_distance"] is True
    for name, expected in manifest["files"].items():
        digest = hashlib.sha256((FIXTURE / name).read_bytes()).hexdigest()
        assert digest == expected, name


def test_fixture_reaches_the_invalid_insert_path():
    contigs = read_fasta(FIXTURE / "contig.fa")
    first = read_fastq(FIXTURE / "R1.fastq")
    second = read_fastq(FIXTURE / "R2.fastq")
    median, mean, sd = trimmed_stats(insert_sizes(contigs, first, second))
    assert median == 100
    assert sd > 2 * median, (median, mean, sd)
