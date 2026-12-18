"""Independent old-data labels, full-path training targets and ridge stationarity."""
from decimal import Decimal
import json
import math

import direct_oracle as oracle


def read(path):
    return json.loads(path.read_text())


def inspect(output, observations, qualities, check, tolerance):
    context, policy = read(output / "FIT_CONTEXT.json"), read(output / "POLICY.json")
    first, second = read(output / "RIDGE_STAGE_1.json"), read(output / "RIDGE_STAGE_2.json")
    head1, head0 = first["coefficients"], second["coefficients"]
    training = read(output / "TRAINING_RESULT.json")
    consistent = (training["fit_solves_entered"] == training["fit_solves_completed"] == 2
                  and context["least_squares_calls"] == 2 and first["complete"] and second["complete"]
                  and first["node"] == 1 and second["node"] == 0
                  and policy["head0"] == head0 and policy["head1"] == head1
                  and not (output / "RIDGE_STAGE_3_START.json").exists())
    check("solve_count", consistent, {"entered": training["fit_solves_entered"],
                                    "completed": training["fit_solves_completed"]})
    labels = read(output / "DEVELOPMENT_LABELS.json")
    for row in labels["cohorts"]:
        for step in (0, 1, 7):
            actual = row["labels"][str(step)]["batch_quality"]
            error = abs(oracle.dec(actual) - qualities[row["key"]][step])
            check("quality", error <= tolerance, {"cohort": row["key"], "node": step,
                                                 "absolute_error": float(error)})
    risks = context["risk_grid"]
    expected_risks = [1 + math.cos(math.pi * (2*j+1)/128) for j in range(64)]
    if risks != expected_risks or len(context["row_index"]) != 768:
        raise ValueError("The frozen risk grid or complete row count differs")
    order = list(observations)
    design0, design1 = [], []
    expected_rows = [(key, eta) for key in order for eta in risks]
    normal = {}
    near_ties = 0
    for i, (key, eta) in enumerate(expected_rows):
        if context["row_index"][i] != {"cohort": key, "eta": eta}:
            raise ValueError("The complete paired cohort/risk order differs")
        obs, q = observations[key], qualities[key]
        design0.append(oracle.feature_row(obs["statistics"][0], eta))
        design1.append(oracle.feature_row(obs["statistics"][1], eta))
        child = context["old_child_decisions_for_root_targets"][i]
        child_eta = eta * math.exp(-math.log(2) / 16)
        raw, clipped = oracle.value_scores(obs["statistics"][1], child_eta, head1)
        errors = [abs(oracle.dec(v) - expected) for v, expected in
                  zip(child["raw_scores"] + child["projected_scores"], raw + clipped, strict=True)]
        predicted = "finish" if clipped[0] >= clipped[1] else "continue"
        actual_from_scores = ("finish" if child["projected_scores"][0] >= child["projected_scores"][1]
                              else "continue")
        near = predicted != child["action"] and abs(clipped[0] - clipped[1]) <= 2*tolerance
        near_ties += int(near)
        good = (child["cohort"] == key and child["root_eta"] == eta
                and abs(oracle.dec(child["child_eta"]) - oracle.dec(child_eta)) <= tolerance
                and max(errors) <= tolerance and actual_from_scores == child["action"]
                and (predicted == child["action"] or near))
        check("child_policy", good, {"cohort": key, "eta": eta,
                                    "score_max_error": float(max(errors)), "near_tie": near})
        child_calls = 4 if child["action"] == "finish" else 16
        expectations = [
            ("head1", 0, oracle.whole_return(2, q[1])),
            ("head1", 1, oracle.whole_return(14, q[7])),
            ("head0", 0, oracle.whole_return(2, q[0])),
            ("head0", 1, oracle.whole_return(4, q[1])),
            ("head0", 2, oracle.whole_return(child_calls, q[1 if child_calls == 4 else 7])),
        ]
        for stage, column, reward in expectations:
            source = first if stage == "head1" else second
            actual = source["record"]["targets"][i][column]
            expected = oracle.transformed(eta, reward)
            error = abs(oracle.dec(actual) - expected)
            check("training_target", error <= tolerance,
                  {"row": i, "stage": stage, "column": column,
                   "absolute_error": float(error), "expected": str(expected)})
    for name, design, stage in (("head1", design1, first), ("head0", design0, second)):
        gradient = oracle.ridge_gradient(design, stage["record"]["targets"], stage["coefficients"])
        largest = max(abs(v) for row in gradient for v in row)
        frobenius = sum((v*v for row in gradient for v in row), Decimal(0)).sqrt()
        normal[name] = {"max_abs": str(largest), "frobenius": str(frobenius),
                        "parameter_error_relation_value": str(23000 * frobenius),
                        "scope": "Residual relation for the fixed ideal-feature/stored-target ridge objective; no statistical error bound."}
        check("ridge_stationarity", largest <= Decimal("1e-10"), {"stage": name, **normal[name]})
    return {"near_ties": near_ties, "normal_equations": normal, "policy": policy}
