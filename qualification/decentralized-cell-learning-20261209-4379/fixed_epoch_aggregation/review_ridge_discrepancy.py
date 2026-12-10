"""Bound exact affine differences between frozen binary64 ridge candidates."""

import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import struct


def parse_bits(text):
    if (not isinstance(text, str) or len(text) != 16
            or any(char not in "0123456789abcdef" for char in text)):
        raise ValueError("canonical big-endian binary64 hex required")
    number = struct.unpack(">d", bytes.fromhex(text))[0]
    if not math.isfinite(number):
        raise ValueError("finite binary64 required")
    return Fraction(number)


def ratio(number):
    return {"numerator_hex": ("-" if number < 0 else "") + format(abs(number.numerator), "x"),
            "denominator_hex": format(number.denominator, "x")}


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def review(document):
    if document["schema"] != "hepta-streaming-ridge-fp64-cases-v1":
        raise ValueError("unexpected case schema")
    feature_names = document["feature_names"]
    rows = document["rows"]
    proposals = document["proposals"]
    if (not isinstance(feature_names, list) or not 1 <= len(feature_names) <= 8
            or any(not isinstance(name, str) or not name for name in feature_names)
            or len(set(feature_names)) != len(feature_names)
            or not isinstance(rows, list) or not 1 <= len(rows) <= 128
            or not isinstance(proposals, dict) or not 2 <= len(proposals) <= 8):
        raise ValueError("bounded row, feature and candidate geometry required")
    ids = [row["row_id"] for row in rows]
    if any(not isinstance(item, str) or not item for item in ids) or len(set(ids)) != len(ids):
        raise ValueError("unique declared row strings required")
    width = len(feature_names)
    outputs = len(rows[0]["targets_bits_hex"])
    if not 1 <= outputs <= 8:
        raise ValueError("bounded output dimension required")
    ridge = parse_bits(document["ridge_bits_hex"])
    if ridge <= 0:
        raise ValueError("positive ridge required")
    features = []
    for row in rows:
        if (len(row["features_bits_hex"]) != width
                or len(row["targets_bits_hex"]) != outputs):
            raise ValueError("row shape differs")
        features.append([parse_bits(value) for value in row["features_bits_hex"]])
        # Targets cancel from the pairwise quadratic quantity, but the full
        # recorded case must still have finite targets and consistent geometry.
        for value in row["targets_bits_hex"]:
            parse_bits(value)
    n = len(features)
    mean = [sum(row[j] for row in features) / n for j in range(width)]
    lower = [min(row[j] for row in features) for j in range(width)]
    upper = [max(row[j] for row in features) for j in range(width)]
    inverse_n = Fraction(1, n)
    point_factors = [inverse_n + sum((x - center) ** 2 for x, center in zip(row, mean)) / ridge
                     for row in features]
    box_factor = inverse_n + sum(max((a - center) ** 2, (b - center) ** 2)
                                for a, b, center in zip(lower, upper, mean)) / ridge
    parameters = {}
    for name, proposal in proposals.items():
        if not isinstance(name, str) or not name:
            raise ValueError("candidate names must be nonempty strings")
        weights, bias = proposal["weights_bits_hex"], proposal["bias_bits_hex"]
        if (len(weights) != outputs or len(bias) != outputs
                or any(len(row) != width for row in weights)):
            raise ValueError("candidate shape differs")
        parameters[name] = ([list(map(parse_bits, row)) for row in weights],
                            list(map(parse_bits, bias)))
    comparisons = []
    for first, second in itertools.combinations(sorted(parameters), 2):
        w1, b1 = parameters[first]
        w2, b2 = parameters[second]
        dw = [[a - b for a, b in zip(x, y)] for x, y in zip(w1, w2)]
        db = [a - b for a, b in zip(b1, b2)]
        row_errors = [sum((sum(a * x for a, x in zip(weight, row)) + bias) ** 2
                          for weight, bias in zip(dw, db)) for row in features]
        q = sum(row_errors) + ridge * sum(value * value for row in dw for value in row)
        if q < 0 or (q == 0 and any(value for row in dw for value in row)) or (q == 0 and any(db)):
            raise ArithmeticError("positive-definite discrepancy identity failed")
        point_bounds = [q * factor for factor in point_factors]
        if any(error > bound for error, bound in zip(row_errors, point_bounds)):
            raise ArithmeticError("exact point discrepancy bound failed")
        box_bound = q * box_factor
        if any(bound > box_bound for bound in point_bounds):
            raise ArithmeticError("declared feature box does not contain a saved row")
        maximum = max(row_errors)
        comparisons.append({"first": first, "second": second, "quadratic_parameter_distance": ratio(q),
                            "maximum_saved_row_squared_output_difference": ratio(maximum),
                            "maximum_saved_row_ids": [name for name, error in zip(ids, row_errors)
                                                      if error == maximum],
                            "uniform_box_squared_output_difference_bound": ratio(box_bound),
                            "rows": [{"row_id": name, "squared_output_difference": ratio(error),
                                      "squared_output_difference_bound": ratio(bound)}
                                     for name, error, bound in zip(ids, row_errors, point_bounds)]})
    return {"schema": "hepta-exact-ridge-candidate-discrepancy-review-v1", "passed": True,
            "rows": n, "features": width, "outputs": outputs, "candidate_count": len(parameters),
            "all_unordered_candidate_pairs": comparisons,
            "observed_coordinate_box": {"lower": list(map(ratio, lower)), "upper": list(map(ratio, upper)),
                                        "mean": list(map(ratio, mean)), "uniform_factor": ratio(box_factor)},
            "arithmetic": "Exact rational evaluation of saved finite binary64 values",
            "floating_runtime_output_equivalence_claimed": False,
            "source_authorization_or_task_generalization_claimed": False,
            "new_model_calls": 0, "new_native_calls": 0, "new_solver_calls": 0}


def controls():
    def bits(value):
        return struct.pack(">d", value).hex()

    def case(xs, ys, candidates):
        return {"schema": "hepta-streaming-ridge-fp64-cases-v1", "feature_names": ["x"],
                "ridge_bits_hex": bits(2.0),
                "rows": [{"row_id": str(i), "features_bits_hex": [bits(x)], "targets_bits_hex": [bits(y)]}
                         for i, (x, y) in enumerate(zip(xs, ys))],
                "proposals": {name: {"weights_bits_hex": [[bits(w)]], "bias_bits_hex": [bits(b)]}
                              for name, (w, b) in candidates.items()}}

    intercept = review(case([1.0, 1.0], [2.0, 2.0], {"a": (0.0, 2.0), "b": (0.0, 2.25)}))
    first = intercept["all_unordered_candidate_pairs"][0]
    assert first["quadratic_parameter_distance"] == ratio(Fraction(1, 8))
    assert first["uniform_box_squared_output_difference_bound"] == ratio(Fraction(1, 16))
    assert all(row["squared_output_difference"] == row["squared_output_difference_bound"]
               for row in first["rows"])
    sloped = review(case([-1.0, 1.0], [-1.0, 1.0], {"a": (0.75, 0.25), "b": (0.5, 0.0)}))
    second = sloped["all_unordered_candidate_pairs"][0]
    assert second["quadratic_parameter_distance"] == ratio(Fraction(3, 8))
    assert second["maximum_saved_row_squared_output_difference"] == ratio(Fraction(1, 4))
    assert second["uniform_box_squared_output_difference_bound"] == ratio(Fraction(3, 8))
    return {"passed": True, "analytically_known_controls": 2, "intercept_control": intercept,
            "nonzero_slope_control": sloped, "new_model_calls": 0, "new_native_calls": 0,
            "new_solver_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path)
    parser.add_argument("--controls", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if bool(args.input) == args.controls:
        raise ValueError("choose exactly one of input or controls")
    if args.controls:
        result = controls()
    else:
        if args.input.stat().st_size > 4 * 1024 * 1024:
            raise ValueError("input byte bound")
        raw = args.input.read_bytes()
        result = review(json.loads(raw, object_pairs_hook=no_duplicates))
        result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    result["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with args.out.open("x") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result.get(key) for key in ("passed", "rows", "candidate_count",
                                                     "analytically_known_controls", "input_sha256")}))


if __name__ == "__main__":
    main()
