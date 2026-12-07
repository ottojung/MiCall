#!/usr/bin/env python3
"""Generate a deterministic, purely synthetic (nonclinical) read/contig fixture
for the Ko9Dluh1TsVNXWSNw5VuZp-ostermann IDBA-UD scaffolding regression.

Nothing here is derived from patient, clinical or live-registry data. The
sequences are drawn from a fixed-seed PRNG. Most pairs have a short insert and
a minority have a much longer insert, so the trimmed insert-size histogram has
``sd > 2 * median``. That is exactly the condition under which
``EstimateDistance()`` is rejected by ``AddPairs()`` and the old scaffolding
code read an unregistered library level out of bounds. The generator refuses
to write a fixture that does not satisfy the condition, so regeneration cannot
silently produce reads that miss the crash path.

Usage: python3 generate_fixture.py OUTDIR
"""
import hashlib
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

SEED = 20261129
CONTIG_LENGTHS = (5000, 3000)
NUM_PAIRS = 500
READ_LENGTH = 100
INSERT_NEAR = 100
INSERT_FAR = 2000
FAR_PAIRS = 50  # 10% far inserts -> heavy tail -> sd > 2 * median
TRIM_FRACTION = 0.01  # same fraction as EstimateDistance -> Histgram::Trim

BASES = "ACGT"


def seq(rng, n):
    return "".join(rng.choice(BASES) for _ in range(n))


def revcomp(s):
    return s.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def write_fasta(path, records):
    with open(path, "w", encoding="ascii") as fh:
        fh.writelines(">%s\n%s\n" % (name, sequence) for name, sequence in records)


def write_fastq(path, records):
    with open(path, "w", encoding="ascii") as fh:
        fh.writelines(
            "@%s\n%s\n+\n%s\n" % (name, sequence, "I" * len(sequence))
            for name, sequence in records
        )


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def histogram_stats(values, trim_fraction=TRIM_FRACTION):
    """Mirror IDBA's Histgram::Trim / mean / sd / median semantics."""
    counts = Counter(values)
    size = len(values)
    trim_size = int(size * trim_fraction / 2 + 0.5)

    for ordered in (sorted(counts), sorted(counts, reverse=True)):
        removed = 0
        for value in ordered:
            if removed + counts[value] <= trim_size:
                removed += counts[value]
                size -= counts[value]
                del counts[value]
            else:
                break

    if size == 0:
        return float("nan"), float("nan"), float("nan")
    total = sum(value * count for value, count in counts.items())
    square_total = sum(value * value * count for value, count in counts.items())
    mean = total / size
    variance = square_total / size - mean * mean
    median = None
    cumulative = 0
    for value in sorted(counts):
        cumulative += counts[value]
        if cumulative > size // 2:
            median = value
            break
    return median, mean, math.sqrt(max(variance, 0.0))


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: generate_fixture.py OUTDIR")
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)
    contigs = [("synthetic_contig_%d" % (i + 1), seq(rng, n))
               for i, n in enumerate(CONTIG_LENGTHS)]
    write_fasta(out / "contig.fa", contigs)

    r1, r2, inserts = [], [], []
    for i in range(NUM_PAIRS):
        insert = INSERT_FAR if i < FAR_PAIRS else INSERT_NEAR
        _, contig = contigs[rng.randrange(len(contigs))]
        start = rng.randrange(0, len(contig) - insert)
        r1.append(("pair_%04d/1" % i, contig[start:start + READ_LENGTH]))
        right_start = start + insert - READ_LENGTH
        r2.append(("pair_%04d/2" % i,
                   revcomp(contig[right_start:right_start + READ_LENGTH])))
        inserts.append(insert)

    median, mean, sd = histogram_stats(inserts)
    if not (math.isnan(median) or math.isnan(sd) or sd > 2 * median):
        sys.exit("fixture would not reach the invalid-insert path: "
                 "median=%r mean=%r sd=%r" % (median, mean, sd))

    write_fastq(out / "R1.fastq", r1)
    write_fastq(out / "R2.fastq", r2)

    manifest = {
        "fixture": "idba-ud-invalid-insert-distance-synthetic",
        "seed": SEED,
        "clinical_data": False,
        "live_registry_mutation": False,
        "num_pairs": NUM_PAIRS,
        "read_length": READ_LENGTH,
        "insert_near": INSERT_NEAR,
        "insert_far": INSERT_FAR,
        "far_pairs": FAR_PAIRS,
        "trim_fraction": TRIM_FRACTION,
        "trimmed_median": median,
        "trimmed_mean": round(mean, 6),
        "trimmed_sd": round(sd, 6),
        "invalid_insert_distance": True,
        "files": {p.name: sha256(p) for p in sorted(out.iterdir())
                  if p.is_file() and p.name != "fixture_manifest.json"},
    }
    (out / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="ascii")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
