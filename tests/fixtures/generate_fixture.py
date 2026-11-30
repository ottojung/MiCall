#!/usr/bin/env python3
"""Generate a deterministic, purely synthetic (nonclinical) read/contig fixture
for the Ko9Dluh1TsVNXWSNw5VuZp-ostermann IDBA-UD scaffolding regression.

Nothing here is derived from patient, clinical or live-registry data. The
sequences are drawn from a fixed-seed PRNG. The insert sizes are deliberately
inconsistent (uniform over a wide range) so that EstimateDistance() rejects
the library and AddPairs() takes the early-return path that used to leave
ScaffoldGraph's library vectors empty.

Usage: python3 generate_fixture.py OUTDIR
"""
import hashlib
import json
import random
import sys
from pathlib import Path

SEED = 20261129
CONTIG_LENGTHS = (420, 360, 300)
NUM_PAIRS = 240
READ_LENGTH = 60
INSERT_MIN = 40
INSERT_MAX = 2000  # wildly inconsistent -> invalid insert distance

BASES = "ACGT"


def seq(rng, n):
    return "".join(rng.choice(BASES) for _ in range(n))


def revcomp(s):
    return s.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def write_fasta(path, records):
    with open(path, "w", encoding="ascii") as fh:
        for name, sequence in records:
            fh.write(">%s\n%s\n" % (name, sequence))


def write_fastq(path, records):
    with open(path, "w", encoding="ascii") as fh:
        for name, sequence in records:
            fh.write("@%s\n%s\n+\n%s\n" % (name, sequence, "I" * len(sequence)))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: generate_fixture.py OUTDIR")
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)

    rng = random.Random(SEED)
    contigs = [("synthetic_contig_%d" % (i + 1), seq(rng, n))
               for i, n in enumerate(CONTIG_LENGTHS)]
    write_fasta(out / "contig.fa", contigs)

    # Reads are sampled from the synthetic contigs but paired with a
    # deliberately inconsistent insert size, exercising the invalid-library
    # branch rather than producing a clean scaffolding.
    r1, r2 = [], []
    flat = "".join(s for _, s in contigs)
    for i in range(NUM_PAIRS):
        start = rng.randrange(0, len(flat) - READ_LENGTH - 1)
        insert = rng.randrange(INSERT_MIN, INSERT_MAX)
        left = flat[start:start + READ_LENGTH]
        right_start = min(start + insert - READ_LENGTH, len(flat) - READ_LENGTH)
        right = revcomp(flat[right_start:right_start + READ_LENGTH])
        r1.append(("pair_%04d/1" % i, left))
        r2.append(("pair_%04d/2" % i, right))

    write_fastq(out / "R1.fastq", r1)
    write_fastq(out / "R2.fastq", r2)

    manifest = {
        "fixture": "idba-ud-invalid-insert-distance-synthetic",
        "seed": SEED,
        "clinical_data": False,
        "live_registry_mutation": False,
        "num_pairs": NUM_PAIRS,
        "read_length": READ_LENGTH,
        "insert_range": [INSERT_MIN, INSERT_MAX],
        "files": {p.name: sha256(p) for p in sorted(out.iterdir()) if p.is_file()},
    }
    (out / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="ascii")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
