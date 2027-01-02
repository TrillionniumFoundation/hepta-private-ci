"""Construct fixed numeric cases without importing the candidate implementation."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ONE = 0x3FF0000000000000
HALF = 0x3FE0000000000000
MAX32 = (1 << 32) - 1
POLICIES = ((1, 1), (1000, 1001), (999, 1000), (1, 2),
            (1, MAX32), (MAX32 - 1, MAX32))

def write_new(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (ROOT / name).open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def main():
    exponents = sorted(set(range(1, 1023, 64)) |
        {1, 2, 3, 511, 512, 1003, 1004, 1005, 1015, 1016, 1021, 1022})
    baselines = {1, 2, (1 << 52) - 1, 1 << 52, (1 << 52) + 1,
                 HALF - 1, HALF, HALF + 1, ONE - 1, ONE - 2,
                 0x3FEFAE147AE147AE}
    for exponent in exponents:
        for mantissa in (0, 1, 1 << 51, (1 << 52) - 1):
            baselines.add((exponent << 52) | mantissa)
    cases = []
    for old in sorted(baselines):
        candidates = sorted({0, 1, old - 1, old, old + 1,
                             HALF, ONE - 1, ONE, 0x3F94467381D7DBF5})
        for raw in candidates:
            for n, d in POLICIES:
                cases.append(dict(id=len(cases), baseline_bits=f"{old:016x}",
                                  candidate_bits=f"{raw:016x}", beta=[n, d]))
    boundary_count = len(cases)
    seed = 0x4845505441525331
    state = seed
    for i in range(1024):
        state = (6364136223846793005 * state + 1442695040888963407) & ((1 << 64) - 1)
        old = 1 + state % (ONE - 1)
        state = (6364136223846793005 * state + 1442695040888963407) & ((1 << 64) - 1)
        raw = state % (ONE + 1)
        n, d = POLICIES[i % len(POLICIES)]
        cases.append(dict(id=len(cases), baseline_bits=f"{old:016x}",
                          candidate_bits=f"{raw:016x}", beta=[n, d]))
    assert len(cases) <= 10000
    saved = write_new("INPUT_CASES_R0.json", dict(
        schema="hepta.bernoulli-retention.fixed-inputs.r0", cases=cases))
    summary = dict(schema="hepta.bernoulli-retention.input-construction.r0",
        case_count=len(cases), boundary_cases=boundary_count,
        baseline_words=len(baselines), exponent_classes=exponents,
        fixed_word_stress_cases=1024, seed_hex=f"{seed:016x}",
        policies=POLICIES, input_file=saved,
        generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        candidate_imports=0, model_calls=0, native_calls=0,
        scope="deterministic numeric boundary cases, not task samples")
    write_new("INPUT_CONSTRUCTION_R0.json", summary)
    print(json.dumps(summary, sort_keys=True))

if __name__ == "__main__":
    main()

