#!/usr/bin/env python3
"""Exact finite checks of a conditional gain derivation; not model execution."""
import argparse
import gzip
import hashlib
import itertools
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path


def product(left, right):
    return tuple(tuple(sum(left[i][k] * right[k][j] for k in range(2))
                       for j in range(2)) for i in range(2))


def power(matrix, exponent):
    result = ((F(1), F(0)), (F(0), F(1)))
    for _ in range(exponent):
        result = product(matrix, result)
    return result


def apply(matrix, vector):
    return tuple(sum(matrix[i][j] * vector[j] for j in range(2)) for i in range(2))


def determinant(matrix):
    return matrix[0][0] * matrix[1][1] - matrix[0][1] * matrix[1][0]


def schur_stable(matrix):
    trace, det = matrix[0][0] + matrix[1][1], determinant(matrix)
    return all(v > 0 for v in (1 - trace + det, 1 + trace + det, 1 - det))


def serial(matrix):
    return [[str(value) for value in row] for row in matrix]


def cycle(q, p, a, b, k):
    hold, commit = ((q, a), (F(0), F(1))), ((q, a), (b, p))
    return product(commit, power(hold, k - 1))


def check_case(q, p, a, b, k):
    matrix = cycle(q, p, a, b, k)
    geometric, previous = sum(q**j for j in range(k)), sum(q**j for j in range(k - 1))
    explicit = ((q**k, a * geometric), (b * q**(k - 1), p + a * b * previous))
    margin = (1 - q) * (1 - p) - a * b
    eye_minus = ((1 - matrix[0][0], -matrix[0][1]),
                 (-matrix[1][0], 1 - matrix[1][1]))
    if matrix != explicit or determinant(eye_minus) != geometric * margin:
        raise RuntimeError("cycle identity failed")
    if schur_stable(matrix) != (margin > 0):
        raise RuntimeError("independent exact Schur conditions disagree")
    label = "stable" if margin > 0 else "critical" if margin == 0 else "unstable"
    return {"q": str(q), "p": str(p), "a": str(a), "b": str(b), "k": k,
            "cycle": serial(matrix), "margin": str(margin), "classification": label}


def examples():
    result = []
    for coupling, k in itertools.product((F(1, 4), F(3, 4)), (1, 2, 4, 8, 16)):
        matrix = cycle(F(1, 2), F(1, 2), coupling, coupling, k)
        state = (F(1), F(1))
        for _ in range(32):
            state = apply(matrix, state)
        result.append({"q": "1/2", "p": "1/2", "a": str(coupling),
                       "b": str(coupling), "steps_per_commit": k, "commit_cycles": 32,
                       "cycle": serial(matrix), "final_exact": [str(x) for x in state],
                       "final_decimal_for_display_only": [float(x) for x in state],
                       "schur_stable": schur_stable(matrix)})
    return result


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    rows, counts = [], Counter()
    for q, p, a, b, k in itertools.product(
        (F(0), F(1, 4), F(1, 2), F(3, 4)), (F(0), F(1, 4), F(1, 2), F(3, 4)),
        (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)),
        (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)), (1, 2, 4, 8, 16),
    ):
        row = check_case(q, p, a, b, k)
        rows.append(row)
        counts[row["classification"]] += 1
    raw = b"".join((json.dumps(row, sort_keys=True) + "\n").encode() for row in rows)
    compressed = gzip.compress(raw, mtime=0)
    (output / "EXACT_CASES.jsonl.gz").write_bytes(compressed)
    summary = {
        "schema": "hepta.cell-rsi.coupled-gain-check.v1",
        "kind": "exact finite analytic comparison checks; not model execution",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": len(rows), "classifications": dict(sorted(counts.items())),
        "matrix_product_matches_closed_form": True, "cycle_determinant_identity": True,
        "schur_conditions_match_small_gain_margin": True, "all_checks_use_exact_rationals": True,
        "actual_hepta_gain_envelopes_measured": False,
        "raw_cases_sha256": hashlib.sha256(raw).hexdigest(),
        "compressed_cases_sha256": hashlib.sha256(compressed).hexdigest(), "examples": examples(),
    }
    (output / "RESULT.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"cases": len(rows), "classifications": dict(counts)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args().output)
