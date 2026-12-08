#!/usr/bin/env python3
"""Independent integer-only verifier for fixed known-state Q24 output constraints.

No optimizer, model fitting, final tasks, or producer artifact mutation is used.
The hypothesis class is four independent 512-coordinate blocks plus biases.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time

Q = 1 << 24


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def truncate(value, divisor):
    return value // divisor if value >= 0 else -((-value) // divisor)


def interval(output, divisor):
    if output > 0:
        return output * divisor, (output + 1) * divisor - 1
    if output < 0:
        return (output - 1) * divisor + 1, output * divisor
    return -divisor + 1, divisor - 1


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display": float(value), "strictly_greater_than_eight": value > 8}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    # Independent boundary check includes zero's wider interval and both signs.
    checked = 0
    for divisor in (2, 7, 31, Q):
        for output in range(-4, 5):
            low, high = interval(output, divisor)
            assert truncate(low, divisor) == output
            assert truncate(high, divisor) == output
            assert truncate(low - 1, divisor) != output
            assert truncate(high + 1, divisor) != output
            checked += 4
    intent_raw = (args.study / "INTENT.json").read_bytes()
    intent = json.loads(intent_raw)
    sources = {}
    source_hashes = {}
    for name, expected in intent["source_sha256"].items():
        path = Path(name)
        raw = path.read_bytes()
        assert sha(raw) == expected, (name, "source hash mismatch")
        sources[path.name] = json.loads(raw)
        source_hashes[name] = expected
    training = sources["NATIVE_COMMON_VALID_ROWS.json"]
    retained = sources["NATIVE_RETENTION_ROWS.json"]
    assert training["final_data"] is False and retained["final_data"] is False
    assert len(training["rows"]) == 111 and len(retained["rows"]) == 8
    rows = training["rows"] + retained["rows"]
    assert len({r["observation_digest"] for r in rows}) == 119
    for row in rows:
        assert len(row["features_q24"]) == 3072
        assert all(type(x) is int and -Q <= x <= Q for x in row["features_q24"])
        assert len(row["teacher_actions"]) == 2
        assert all(x in "ABCD" and len(x) == 1 for x in row["teacher_actions"])
    selected = sources["SELECTED_HEADS.json"]
    certificates = []
    study_hashes = {"INTENT.json": sha(intent_raw)}
    for parent_label, target_label in (("A", "B"), ("B", "A")):
        direction = parent_label + "-to-" + target_label
        original_name = direction + "-min_infinity.json"
        raw = (args.study / original_name).read_bytes()
        study_hashes[original_name] = sha(raw)
        existing = json.loads(raw)
        assert existing["parent"] == parent_label and existing["target"] == target_label
        assert len(existing["fits"]) == 4
        head = sources[Path(selected["heads"][parent_label]["file"]).name]
        assert len(head["weights_q24"]) == 6 * 3072 and len(head["bias_q24"]) == 6
        for action, fit in enumerate(existing["fits"]):
            q = [[Q] + row["features_q24"][512 * action:512 * (action + 1)] for row in rows]
            full_weights = head["weights_q24"][3072 * action:3072 * (action + 1)]
            assert all(x == 0 for x in full_weights[:512 * action] + full_weights[512 * (action + 1):])
            p = [head["bias_q24"][action]] + full_weights[512 * action:512 * (action + 1)]
            assert all(type(x) is int and -8 * Q <= x <= 8 * Q for x in p)
            target_index = ("A", "B").index(target_label)
            b = [int(row["teacher_actions"][target_index] == "ABCD"[action]) * Q * Q
                 for row in rows[:111]]
            b += [sum(x * w for x, w in zip(row, p, strict=True)) for row in q[111:]]
            desired_output = [truncate(value, Q) for value in b]
            endpoints = [interval(n, Q) for n in desired_output]
            assert all(low <= old <= high for old, (low, high) in zip(b, endpoints, strict=True))
            old = fit["exact_dual_bound"]
            z = old["dual_integer"]
            assert len(z) == 119 and all(type(x) is int for x in z)
            transformed = [sum(row[j] * weight for row, weight in zip(q, z, strict=True)) for j in range(513)]
            norm = sum(abs(x) for x in transformed)
            assert norm > 0
            denominator = Q * norm
            exact_numerator = sum(weight * value for weight, value in zip(z, b, strict=True))
            exact = Fraction(exact_numerator, denominator)
            assert exact == Fraction(int(old["numerator"]), int(old["denominator"]))
            # A conservative relaxation relative to the original pretruncation
            # parent accumulator handles protected native zero outputs correctly.
            conservative_numerator = exact_numerator - 2 * (Q - 1) * sum(abs(x) for x in z)
            # Stronger exact integer endpoint certificate for the native contract.
            endpoint_numerator = sum(weight * (low if weight >= 0 else high)
                                     for weight, (low, high) in zip(z, endpoints, strict=True))
            conservative = Fraction(conservative_numerator, denominator)
            endpoint = Fraction(endpoint_numerator, denominator)
            assert conservative <= endpoint <= exact
            certificates.append({
                "direction": direction, "action": "ABCD"[action],
                "rows": 119, "parameters": 513,
                "design_matrix_sha256": sha(canonical(q)),
                "original_equalities_b_sha256": sha(canonical(b)),
                "native_output_vector_sha256": sha(canonical(desired_output)),
                "native_output_vector": desired_output,
                "native_accumulator_intervals": endpoints,
                "dual_integer": z, "transformed_l1_norm": str(norm),
                "unreduced_denominator": str(denominator),
                "original_exact_real_equality_bound": rational(exact),
                "conservative_all_rows_2Q_minus_2_bound": rational(conservative),
                "exact_native_interval_bound": rational(endpoint),
                "protected_native_zero_outputs": sum(x == 0 for x in desired_output[111:]),
                "native_integer_parameters_in_box_impossible": endpoint > 8,
                "feasibility_claim_when_bound_at_most_eight": False,
            })
    output = {
        "schema": "independent-native-q24-output-interval-editability-certificate-v1",
        "Q": Q, "parameter_box_real": [-8, 8],
        "hypothesis_class": "each of four action rows has only its original independent 512-coordinate block and bias",
        "constraint": "exactly match 111 other-teacher onehot native logits and preserve 8 parent native logits per action",
        "source_sha256": source_hashes, "original_study_sha256": study_hashes,
        "verifier_sha256": sha(Path(__file__).read_bytes()),
        "native_interval_boundary_assertions": checked,
        "all_eight_original_rational_certificates_recomputed": True,
        "certificates": certificates,
        "proved_impossible_action_rows": sum(c["native_integer_parameters_in_box_impossible"] for c in certificates),
        "directions_with_at_least_one_impossible_action_row": sorted({c["direction"] for c in certificates if c["native_integer_parameters_in_box_impossible"]}),
        "solver_used": False, "backward_calls": 0, "new_training": False,
        "native_execution": False, "new_final_tasks": False,
        "argmax_infeasibility_proved": False,
        "arbitrary_3072_coordinate_row_infeasibility_proved": False,
        "future_generalization_proved": False,
        "wall_ns": time.perf_counter_ns() - started,
    }
    with args.output.open("x") as handle:
        json.dump(output, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"path": str(args.output), "sha256": sha(args.output.read_bytes()),
                      "rows": [{"direction": c["direction"], "action": c["action"],
                                "old": c["original_exact_real_equality_bound"]["display"],
                                "native": c["exact_native_interval_bound"]["display"],
                                "native_infeasible": c["native_integer_parameters_in_box_impossible"]} for c in certificates]}, indent=2))


if __name__ == "__main__":
    main()
