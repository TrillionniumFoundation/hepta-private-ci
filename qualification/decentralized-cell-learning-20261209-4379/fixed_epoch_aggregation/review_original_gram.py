"""Diagnose a saved FP64 Gram against its actual rows without model execution."""

import argparse
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct

from exact_ridge_review import fraction_text, no_duplicate_keys, value


def number(bits):
    if type(bits) is not int or not 0 <= bits < 2 ** 64:
        raise ValueError("unsigned IEEE64 word")
    result = struct.unpack(">d", bits.to_bytes(8, "big"))[0]
    if not math.isfinite(result):
        raise ValueError("finite IEEE64 required")
    return F(result)


def ordered_word(bits):
    return (2 ** 64 - 1) ^ bits if bits >> 63 else bits | (1 << 63)


def review(document):
    rows = document["rows"]
    shape = document["features"]["shape"]
    if len(shape) != 2 or not 1 <= shape[0] <= 128 or not 1 <= shape[1] <= 8:
        raise ValueError("bounded feature geometry")
    count, width = shape
    if len(rows) != count or len({row["row_id"] for row in rows}) != count:
        raise ValueError("unique retained rows")
    if len(document["features"]["bits"]) != count * width:
        raise ValueError("feature words shape")
    features = []
    for i, row in enumerate(rows):
        current = [value(text) for text in row["features_bits_hex"]]
        flat = [number(word) for word in document["features"]["bits"][i * width:(i + 1) * width]]
        if len(current) != width or current != flat:
            raise ValueError("row features disagree with original tensor")
        features.append(current + [F(1)])
    dimension = width + 1
    raw = document["gram"]
    if raw["shape"] != [dimension, dimension] or len(raw["bits"]) != dimension * dimension:
        raise ValueError("Gram shape")
    stored = [[number(raw["bits"][i * dimension + j]) for j in range(dimension)]
              for i in range(dimension)]
    exact = [[sum(row[i] * row[j] for row in features) for j in range(dimension)]
             for i in range(dimension)]
    entries, asymmetries = [], []
    for i in range(dimension):
        for j in range(dimension):
            entries.append({"row": i, "column": j,
                            "stored_bits_hex": format(raw["bits"][i * dimension + j], "016x"),
                            "exact_moment": fraction_text(exact[i][j]),
                            "signed_error": fraction_text(stored[i][j] - exact[i][j])})
            if i < j and stored[i][j] != stored[j][i]:
                upper, lower = raw["bits"][i * dimension + j], raw["bits"][j * dimension + i]
                asymmetries.append({"upper_coordinate": [i, j], "lower_coordinate": [j, i],
                                    "upper_bits_hex": format(upper, "016x"),
                                    "lower_bits_hex": format(lower, "016x"),
                                    "ulp_word_distance": abs(ordered_word(upper) - ordered_word(lower)),
                                    "absolute_difference": fraction_text(abs(stored[i][j] - stored[j][i]))})
    return {"schema": "hepta-original-gram-exact-dyadic-diagnosis-v1",
            "diagnostic_completed": True, "rows": count, "features": width,
            "gram_dimension": dimension, "row_ids": [row["row_id"] for row in rows],
            "original_gram_numerically_symmetric": not asymmetries,
            "original_gram_bias_count_correct": stored[-1][-1] == count,
            "original_gram_diagonal_nonnegative": all(stored[i][i] >= 0 for i in range(dimension)),
            "original_gram_finite": True, "asymmetric_pairs": asymmetries,
            "maximum_absolute_moment_error": fraction_text(max(
                abs(stored[i][j] - exact[i][j]) for i in range(dimension) for j in range(dimension))),
            "squared_frobenius_moment_error": fraction_text(sum(
                (stored[i][j] - exact[i][j]) ** 2 for i in range(dimension) for j in range(dimension))),
            "entries": entries, "new_model_calls": 0, "new_task_episodes": 0,
            "floating_solver_calls": 0, "exact_linear_system_solves": 0,
            "claims_original_experiment_succeeded": False,
            "claims_candidate_or_repaired_producer_validated": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    raw = Path(args.input).read_bytes()
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("input size bound")
    result = review(json.loads(raw, object_pairs_hook=no_duplicate_keys))
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["exact_value_source_sha256"] = hashlib.sha256(
        Path(__file__).with_name("exact_ridge_review.py").read_bytes()).hexdigest()
    with Path(args.out).open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({"diagnostic_completed": result["diagnostic_completed"],
                      "original_gram_numerically_symmetric": result["original_gram_numerically_symmetric"],
                      "asymmetric_pairs": result["asymmetric_pairs"],
                      "maximum_absolute_moment_error": result["maximum_absolute_moment_error"]["approximation"]}))


if __name__ == "__main__":
    main()
