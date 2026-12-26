"""Frozen supervised task, exact integer checks and separate float controls."""

from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import gzip
import itertools
import json
import math
from pathlib import Path
import random

import numpy as np

from native_update import BOUND, Q, RATE, WIDTH, require


def write_json(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def packed(path, rows):
    raw = ("\n".join(json.dumps(row, separators=(",", ":"), allow_nan=False) for row in rows) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0))


def sigmoid(value):
    term = math.exp(-abs(value))
    return 1 / (1 + term) if value >= 0 else term / (1 + term)


def dot(theta, features):
    return math.fsum(float(a) * float(b) for a, b in zip(theta, features))


def exact(theta, features, probability, label, rate):
    score = [round(F((label * Q - probability) * x, Q)) for x in features]
    delta = [round(F(rate * value, Q)) for value in score]
    require(max(map(abs, delta)) <= Q // 16 and sum(map(abs, delta)) <= WIDTH * Q // 16,
            "reference exceeds the non-clipping delta domain")
    return score, delta, [max(-BOUND, min(BOUND, old + change)) for old, change in zip(theta, delta)]


def numeric(kernel, output):
    rng, rows, projected = random.Random(2026121405), [], 0
    cases = itertools.product(
        ([0] * WIDTH, [BOUND, -BOUND, BOUND - 1, -BOUND + 1, 0], [1, -1, 3, -3, 0]),
        ([4 * Q, -4 * Q, Q, 0, Q], [1, -1, 3, -3, Q], [0, 0, 0, 0, Q]),
        (1, Q // 2 - 1, Q // 2, Q - 1), (0, 1), (0, 1, RATE))
    cases = list(cases) + [([rng.randint(-BOUND, BOUND) for _ in range(WIDTH)],
        [rng.randint(-4 * Q, 4 * Q) for _ in range(4)] + [Q],
        rng.randint(1, Q - 1), rng.randint(0, 1), rng.randint(0, RATE)) for _ in range(128)]
    for theta, features, probability, label, rate in cases:
        observed = kernel.step(theta, features, probability, label, rate)
        expected = exact(theta, features, probability, label, rate)
        require((observed["scores"], observed["deltas"], observed["parameters"]) == expected,
                "native composed arithmetic differs from Fraction reference")
        projected += any(old + change != new for old, change, new in zip(theta, expected[1], expected[2]))
        rows.append({"theta": theta, "features": features, "probability": probability,
                     "label": label, "rate": rate, "observed": observed})
    base = [[0] * WIDTH, [0, 0, 0, 0, Q], Q // 2, 1, RATE]
    refused = []
    for index, value in ((0, [0] * 4), (0, [0, 0, 0, 0, BOUND + 1]),
            (1, [0, 0, 0, 4 * Q + 1, Q]), (1, [0] * WIDTH), (2, 0), (2, Q),
            (3, 2), (4, -1), (4, RATE + 1)):
        args = base.copy(); args[index] = value
        before = kernel.counts()
        try:
            kernel.step(*args)
        except ValueError as error:
            require(kernel.counts() == before, "invalid wrapper request reached native execution")
            refused.append({"argument": index, "value": value, "error": str(error)})
        else:
            raise ValueError("invalid composed-domain request accepted")
    require(projected > 0, "parameter-box projection was not exercised")
    packed(output / "NUMERIC_CASES.jsonl.gz", rows)
    return {"valid": len(rows), "box_projected_cases": projected, "refused": refused,
            "maximum_integer_error": 0, "native_calls": kernel.counts()}


def metrics(theta, features, labels):
    logits = np.asarray([dot(theta, row) for row in features])
    probabilities = np.asarray([sigmoid(value) for value in logits])
    decisions = (logits > 0).astype(np.int64)
    return {"accuracy": float(np.mean(decisions == labels)),
            "logloss": float(np.mean(np.logaddexp(0, logits) - labels * logits))}, probabilities, decisions


def train(kernel, data, protocol, output):
    features = np.column_stack((data["cue"], np.ones(len(data["cue"]))))
    require(features.shape == (256, WIDTH) and np.isfinite(features).all() and
            np.max(np.abs(features[:, :4])) <= 4, "original feature data outside frozen domain")
    quantized = [[round(float(value) * Q) for value in row] for row in features]
    represented = np.asarray(quantized, dtype=np.float64) / Q
    labels = data["goal"]
    require(labels.shape == (256,) and np.isin(labels, [0, 1]).all(), "training labels differ")
    theta, float_raw, float_q = [0] * WIDTH, np.zeros(WIDTH), np.zeros(WIDTH)
    decimal_q = [D(0)] * WIDTH
    eta, sqrt_n, max_x = 1 / 64, math.sqrt(WIDTH), math.sqrt(65)
    host_tolerance = protocol["host_sigmoid_error_assumption"]
    one_step = eta * ((1 / Q + host_tolerance) * max_x + sqrt_n / (2 * Q)) + sqrt_n / (2 * Q)
    feature_step = eta / Q * (1 + (8 * sqrt_n) * max_x / 4)
    records, epoch_records = [], []
    before = kernel.counts()
    max_host, max_grid, max_reference = 0.0, 0.0, 0.0
    max_error_q, max_error_raw, box_hits = 0.0, 0.0, 0
    with localcontext() as context:
        context.prec = protocol["reference_precision_decimal_digits"]
        for epoch in range(protocol["epochs"]):
            for row, (x, x_q, x_rep, label) in enumerate(zip(features, quantized, represented, labels)):
                old = theta.copy()
                probability = sigmoid(dot(np.asarray(theta) / Q, x_rep))
                p_q = max(1, min(Q - 1, round(probability * Q)))
                ideal_z = sum(D(a) * D(b) / D(Q * Q) for a, b in zip(theta, x_q))
                ideal_p = D(1) / (D(1) + (-ideal_z).exp())
                host_error = float(abs(D.from_float(probability) - ideal_p))
                grid_error = float(abs(D(p_q) / D(Q) - ideal_p))
                require(host_error <= host_tolerance, "host sigmoid approximation exceeds declared assumption")
                observed = kernel.step(theta, x_q, p_q, int(label))
                expected = exact(theta, x_q, p_q, int(label), RATE)
                require((observed["scores"], observed["deltas"], observed["parameters"]) == expected,
                        "training transition differs from exact integer oracle")
                require(theta == old, "native composition mutated its parent input")
                theta = observed["parameters"]
                box_hits += sum(a + b != c for a, b, c in zip(old, observed["deltas"], theta))
                float_raw = np.clip(float_raw + eta * (label - sigmoid(dot(float_raw, x))) * x, -8, 8)
                float_q = np.clip(float_q + eta * (label - sigmoid(dot(float_q, x_rep))) * x_rep, -8, 8)
                dx = [D(value) / D(Q) for value in x_q]
                dp = D(1) / (D(1) + (-sum(a * b for a, b in zip(decimal_q, dx))).exp())
                decimal_q = [max(D(-8), min(D(8), a + (D(int(label)) - dp) * b / D(64)))
                             for a, b in zip(decimal_q, dx)]
                reference_error = float(np.linalg.norm(float_q - np.asarray(list(map(float, decimal_q)))))
                error_q = float(np.linalg.norm(np.asarray(theta) / Q - float_q))
                error_raw = float(np.linalg.norm(np.asarray(theta) / Q - float_raw))
                step = epoch * len(features) + row + 1
                require(reference_error <= 1e-10, "binary64 reference differs from 80-digit trajectory")
                require(error_q <= step * one_step + 1e-10 and
                        error_raw <= step * (one_step + feature_step) + 1e-10, "accumulated quantization bound exceeded")
                max_host, max_grid = max(max_host, host_error), max(max_grid, grid_error)
                max_reference = max(max_reference, reference_error)
                max_error_q, max_error_raw = max(max_error_q, error_q), max(max_error_raw, error_raw)
                records.append({"step": step, "row": row, "before": old, "features_q24": x_q,
                    "label": int(label), "host_probability": probability, "probability_q24": p_q,
                    "host_to_grid_error": abs(probability - p_q / Q), "high_precision_host_error": host_error,
                    "high_precision_to_grid_error": grid_error, "native": observed})
            epoch_records.append({"epoch": epoch + 1, "native_parameters_q24": theta.copy(),
                "native_training": metrics(np.asarray(theta) / Q, represented, labels)[0],
                "float_original_training": metrics(float_raw, features, labels)[0],
                "float_quantized_training": metrics(float_q, represented, labels)[0],
                "parameter_l2_difference_quantized": error_q, "parameter_l2_difference_original": error_raw})
    packed(output / "TRAINING_STEPS.jsonl.gz", records)
    candidates = {"parent": [0.0] * WIDTH, "native_parameters_q24": theta,
        "float_original": float_raw.tolist(), "float_quantized": float_q.tolist(),
        "decimal_quantized": list(map(str, decimal_q)), "feature_order": protocol["feature_coordinates"]}
    write_json(output / "CANDIDATES.json", candidates)
    # Symmetric two-logit export has precisely the trained logit difference.
    parameter = np.asarray(theta, dtype=np.float64) / Q
    with (output / "NATIVE_CANDIDATE.npz").open("xb") as stream:
        np.savez_compressed(stream, weights=np.column_stack((-parameter[:4] / 2, parameter[:4] / 2)),
                            bias=np.asarray([-parameter[4] / 2, parameter[4] / 2]), parameters_q24=np.asarray(theta, dtype=np.int64))
    return {"updates": len(records), "epochs": epoch_records, "native_calls":
        {key: value - before[key] for key, value in kernel.counts().items()}, "box_projected_coordinates": box_hits,
        "maximum_host_sigmoid_error_vs_80_digit": max_host, "maximum_probability_to_grid_error_vs_80_digit": max_grid,
        "maximum_binary64_reference_l2_error": max_reference, "maximum_native_float_quantized_l2_error": max_error_q,
        "maximum_native_float_original_l2_error": max_error_raw, "one_step_l2_perturbation_bound": one_step,
        "one_step_feature_perturbation_bound": feature_step,
        "final_l2_bound_quantized": len(records) * one_step,
        "final_l2_bound_original": len(records) * (one_step + feature_step), "maximum_integer_error": 0}


def confirm(candidates, data, protocol, output):
    original = np.column_stack((data["cue"], np.ones(len(data["cue"]))))
    require(np.isfinite(original).all() and np.max(np.abs(original[:, :4])) <= 4,
            "confirmation features outside predeclared quantized domain")
    represented = np.rint(original * Q) / Q
    labels = data["goal"]
    with np.load(output / "NATIVE_CANDIDATE.npz", allow_pickle=False) as exported:
        require(exported["weights"].shape == (4, 2) and exported["bias"].shape == (2,), "exported head shape differs")
        native = np.r_[exported["weights"][:, 1] - exported["weights"][:, 0], exported["bias"][1] - exported["bias"][0]]
        require(np.array_equal(exported["parameters_q24"], candidates["native_parameters_q24"]) and
                np.array_equal(native, np.asarray(candidates["native_parameters_q24"]) / Q), "exported native parameters differ")
        logits = represented[:, :4] @ exported["weights"] + exported["bias"]
        export_error = float(np.max(np.abs((logits[:, 1] - logits[:, 0]) - np.asarray([dot(native, x) for x in represented]))))
        require(export_error <= 1e-12, "restored two-logit head differs from native trained coordinates")
    parameters = {"parent": candidates["parent"], "native": native,
                  "float_original": candidates["float_original"], "float_quantized": candidates["float_quantized"]}
    arms, probabilities, decisions = {}, {}, {}
    for name, theta in parameters.items():
        x = represented if name in ("native", "float_quantized") else original
        arms[name], probabilities[name], decisions[name] = metrics(theta, x, labels)
    gap = float(np.mean((decisions["native"] == labels).astype(float) - (decisions["parent"] == labels)))
    tail = protocol["alpha"] / protocol["one_sided_inferential_claims"]
    radius = math.sqrt(2 * math.log(1 / tail) / len(labels))
    accuracy_radius = math.sqrt(math.log(1 / tail) / (2 * len(labels)))
    comparisons = {name: {"accuracy_difference": arms["native"]["accuracy"] - arms[name]["accuracy"],
        "logloss_difference": arms["native"]["logloss"] - arms[name]["logloss"],
        "maximum_probability_difference": float(np.max(np.abs(probabilities["native"] - probabilities[name]))),
        "decision_mismatches": int(np.sum(decisions["native"] != decisions[name]))} for name in ("float_original", "float_quantized")}
    checks = {"empirical_accuracy": arms["native"]["accuracy"] >= protocol["native_empirical_accuracy_minimum"],
        "accuracy_lower_bound": arms["native"]["accuracy"] - accuracy_radius > protocol["native_accuracy_lower_bound_minimum"],
        "paired_improvement": gap - radius > protocol["paired_improvement_lower_bound_minimum"]}
    for name, value in comparisons.items():
        checks[name] = (abs(value["accuracy_difference"]) <= protocol["maximum_float_accuracy_gap"] and
            value["maximum_probability_difference"] <= protocol["maximum_float_probability_gap"] and
            value["logloss_difference"] <= protocol["maximum_float_logloss_increase"])
    with (output / "CONFIRMATION_RAW.npz").open("xb") as stream:
        np.savez_compressed(stream, **data, **{"probability_" + k: v for k, v in probabilities.items()},
                            **{"decision_" + k: v for k, v in decisions.items()})
    return {"status": "PASS_NATIVE_HEAD_LEARNING" if all(checks.values()) else "FAIL_FROZEN_LEARNING_CRITERIA",
        "arms": arms, "float_comparisons": comparisons, "paired_gap": gap, "paired_radius": radius,
        "paired_lower_bound": gap - radius, "native_accuracy_lower_bound": arms["native"]["accuracy"] - accuracy_radius,
        "criteria": checks, "native_calls_in_confirmation": 0,
        "restored_native_candidate": True, "export_max_logit_difference": export_error,
        "scope": "independent synthetic goal panel; candidate parameters learned natively, inference remains hosted"}
