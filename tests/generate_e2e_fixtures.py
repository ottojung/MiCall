#!/usr/bin/env python3
"""Deterministic, purely synthetic (NONCLINICAL) IDBA-UD end-to-end fixtures.

Issue Ko9Dluh1TsVNXWSNw5VuZp-ostermann. Nothing here derives from patient,
clinical or live-registry data; every base is drawn from a fixed-seed PRNG.

Profiles:
  invalid_insert  exact reproduction of the published regression fixture
                  (seed 20261129, insert 40..2000). EstimateDistance rejects
                  the library; AddPairs takes the early-return path. Used to
                  prove the crash is gone (exit 0, no SIGSEGV, no 'edgs').
  valid_insert    independent control with a narrow, consistent insert range
                  (seed 20261130, insert 180..220). Used to prove the valid
                  library path still produces native contig/scaffold output.

Usage: python3 generate_e2e_fixtures.py <invalid_dir> <valid_dir>
"""
import hashlib
import json
import random
import sys
from pathlib import Path

BASES = "ACGT"
CONTIG_LENGTHS = (420, 360, 300)
NUM_PAIRS = 240
READ_LENGTH = 60

PROFILES = {
    "invalid_insert": {"seed": 20261129, "insert_min": 40, "insert_max": 2000},
    "valid_insert": {"seed": 20261130, "insert_min": 180, "insert_max": 220},
}


def seq(rng, n):
    return "".join(rng.choice(BASES) for _ in range(n))


def revcomp(s):
    return s.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate(profile, out):
    cfg = PROFILES[profile]
    rng = random.Random(cfg["seed"])
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    contigs = [("synthetic_contig_%d" % (i + 1), seq(rng, n))
               for i, n in enumerate(CONTIG_LENGTHS)]
    (out / "contig.fa").write_text(
        "".join(">%s\n%s\n" % (n, s) for n, s in contigs), encoding="ascii")
    flat = "".join(s for _, s in contigs)
    r1, r2 = [], []
    for i in range(NUM_PAIRS):
        start = rng.randrange(0, len(flat) - READ_LENGTH - 1)
        insert = rng.randrange(cfg["insert_min"], cfg["insert_max"])
        left = flat[start:start + READ_LENGTH]
        right_start = min(start + insert - READ_LENGTH, len(flat) - READ_LENGTH)
        right = revcomp(flat[right_start:right_start + READ_LENGTH])
        r1.append(("pair_%04d/1" % i, left))
        r2.append(("pair_%04d/2" % i, right))
    for name, recs in (("R1.fastq", r1), ("R2.fastq", r2)):
        (out / name).write_text(
            "".join("@%s\n%s\n+\n%s\n" % (n, s, "I" * len(s)) for n, s in recs),
            encoding="ascii")
    manifest = {
        "fixture": "idba-ud-e2e-%s-synthetic" % profile,
        "profile": profile,
        "seed": cfg["seed"],
        "clinical_data": False,
        "live_registry_mutation": False,
        "num_pairs": NUM_PAIRS,
        "read_length": READ_LENGTH,
        "insert_range": [cfg["insert_min"], cfg["insert_max"]],
        "files": {p.name: sha256(p) for p in sorted(out.iterdir()) if p.is_file()},
    }
    (out / "fixture_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="ascii")
    print("%s %s" % (profile, manifest["files"]))
    return manifest


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: generate_e2e_fixtures.py <invalid_dir> <valid_dir>")
    generate("invalid_insert", sys.argv[1])
    generate("valid_insert", sys.argv[2])


if __name__ == "__main__":
    main()
