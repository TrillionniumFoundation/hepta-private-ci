"""Freeze deterministic ABI boundaries against a Fraction-based oracle."""

import argparse
import hashlib
import json
from pathlib import Path

from reference import INVALID, MAX_A, MAX_D, MAX_K, U64_MAX, inverse_alpha


def arguments():
    rows = []
    counts = (1, 2, 3, 4, 7, 8, 15, 16, 31, 32, 63, 64, 127, 128,
              255, 256, 511, 512, 767, 768, 1000, 1023, 1024)
    for count in counts:
        for alpha in (1, 2, 3, 10, 31, 100, 976, 977, 1000, 99999, 100000):
            rows.append((alpha, count))
        first_allowed = (1000000 * count + MAX_D - 1) // MAX_D
        for alpha in (first_allowed - 1, first_allowed, first_allowed + 1):
            rows.append((alpha, count))
    # Exact divisors of one million, plus neighbors, exercise both ceil branches.
    for alpha in (4, 5, 8, 16, 20, 25, 32, 40, 50, 64, 125, 625, 3125, 15625):
        for neighbor in (alpha - 1, alpha, alpha + 1):
            rows.append((neighbor, 1))
    for bad in (0, MAX_A + 1, 1 << 30, 1 << 32, 1 << 63, U64_MAX):
        rows.append((bad, 1))
    for bad in (0, MAX_K + 1, 1 << 30, 1 << 32, 1 << 63, U64_MAX):
        rows.append((50000, bad))
    rows.extend(((0, 0), (U64_MAX, U64_MAX), (0, U64_MAX), (U64_MAX, 0)))
    return list(dict.fromkeys(rows))


def workload():
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1, "cases": [
                {"function": "rsi_budget_inverse_alpha", "arguments": [alpha, count],
                 "expected": {"status": "returned", "values": [inverse_alpha(alpha, count)]}}
                for alpha, count in arguments()]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = workload()
    raw = (json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n").encode()
    assert len(raw) <= 65536
    args.output.write_bytes(raw)
    print(json.dumps({"cases": len(data["cases"]), "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "rejected": sum(c["expected"]["values"] == [INVALID] for c in data["cases"])}))


if __name__ == "__main__":
    main()
