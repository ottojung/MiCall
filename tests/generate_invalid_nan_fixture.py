#!/usr/bin/env python3
"""Deterministic, purely synthetic NONCLINICAL IDBA-UD end-to-end fixture that
genuinely reaches the invalid insert-distance branch of a1bafe6b.

Issue Ko9Dluh1TsVNXWSNw5VuZp-ostermann. Nothing here derives from patient,
clinical or live-registry data; every base is drawn from a fixed-seed PRNG.

R1 reads are sampled from contig A and R2 reads from a *different* contig B.
EstimateDistance() only records a pair when both mates align uniquely to the
SAME reference with the SAME orientation, so this fixture yields an empty
distance histogram, mean/sd = -nan, and AddPairs() takes its early-return path
before set_library_info(). This is the exact state that makes Scaffold() read
sd(level) out of bounds on the pristine source.

Usage: python3 generate_invalid_nan_fixture.py <output_dir>
"""
import hashlib
import json
import random
import sys
from pathlib import Path

BASES = "ACGT"
SEED = 20261130
N_PAIRS = 200
READ_LEN = 60
CONTIG_LEN = 800


def seq(rng, n):
    return "".join(rng.choice(BASES) for _ in range(n))


def revcomp(s):
    return s.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def generate(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    a = seq(rng, CONTIG_LEN)
    b = seq(rng, CONTIG_LEN)
    (out / "contig.fa").write_text(">contigA\n%s\n>contigB\n%s\n" % (a, b))
    r1, r2 = [], []
    for i in range(N_PAIRS):
        s1 = rng.randrange(0, CONTIG_LEN - READ_LEN)
        s2 = rng.randrange(0, CONTIG_LEN - READ_LEN)
        r1.append(("pair_%04d/1" % i, a[s1:s1 + READ_LEN]))
        r2.append(("pair_%04d/2" % i, revcomp(b[s2:s2 + READ_LEN])))
    for name, recs in (("R1.fastq", r1), ("R2.fastq", r2)):
        (out / name).write_text(
            "".join("@%s\n%s\n+\n%s\n" % (n, s, "I" * len(s)) for n, s in recs))
    manifest = {
        "fixture": "idba-ud-e2e-invalid-nan-synthetic",
        "profile": "invalid_nan",
        "seed": SEED,
        "clinical_data": False,
        "live_registry_mutation": False,
        "mechanism": "mates map to different contigs -> empty distance histogram -> NaN",
        "num_pairs": N_PAIRS,
        "read_length": READ_LEN,
        "files": {p.name: sha256(p) for p in sorted(out.iterdir()) if p.is_file()},
    }
    (out / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps(manifest["files"], sort_keys=True))
    return manifest


if __name__ == "__main__":
    generate(sys.argv[1])
