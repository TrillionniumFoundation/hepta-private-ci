#!/usr/bin/env python3
"""Analyze known paired-state editability; never open a final task manifest."""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import scipy

from editability_math import Q, minimum_infinity_interpolant, projected_ridge, rank_certificate
from export_router_data import ENCODER, SELECTED_SHA256, digest
from native_inference_port import strict_action, write_new
from router_math import native_outputs, numerical_head

PROTOCOL_SHA = "c8e04b1ee68a29643eaa0502d25c477e4ddc9a32b8ac5ec0ff86ba6977b76e06"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def quantize_exact(values):
    result = []
    for value in values:
        value = float(value)
        numerator, denominator = abs(value).as_integer_ratio()
        magnitude = (2 * numerator * Q + denominator) // (2 * denominator)
        result.append(magnitude if value >= 0 else -magnitude)
    return result


def retention_bound(q, coefficients, parent_q):
    # Interpret every stored binary64 value as its exact rational number.
    terms = [Fraction(*float(value).as_integer_ratio()) for value in coefficients]
    new = sum((int(x) * w / Q for x, w in zip(q, terms)), Fraction(0))
    old = Fraction(sum(int(x) * int(w) for x, w in zip(q, parent_q)), Q**2)
    residual = abs(new - old)
    bound = math.ceil(Q * residual + Fraction(sum(abs(int(x)) for x in q), 2 * Q)) + 1
    return bound, residual


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selected", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter_ns()
    source = Path(__file__).parent
    if sha(source / "EDITABILITY_PROTOCOL_v1.md") != PROTOCOL_SHA:
        raise ValueError("predeclared geometry protocol changed")
    selected_path = args.selected / "SELECTED_HEADS.json"
    if sha(selected_path) != SELECTED_SHA256:
        raise ValueError("original selected heads changed")
    selected = json.loads(selected_path.read_text())
    data_paths = [args.selected / n for n in ("NATIVE_COMMON_VALID_ROWS.json", "NATIVE_RETENTION_ROWS.json")]
    training, retained = [json.loads(p.read_text()) for p in data_paths]
    if (training["encoder_digest"] != ENCODER or retained["encoder_digest"] != ENCODER
            or training["final_data"] or retained["final_data"]
            or len(training["rows"]) != 111 or len(retained["rows"]) != 8):
        raise ValueError("only frozen 111/8 exposed data are permitted")
    rows = training["rows"] + retained["rows"]
    if len({r["observation_digest"] for r in rows}) != len(rows):
        raise ValueError("overlapping training/protection observations")
    inputs = np.asarray([r["features_q24"] for r in rows], dtype=np.int64)
    if inputs.shape != (119, 3072) or np.any((inputs < -Q) | (inputs > Q)):
        raise ValueError("source feature shape/range")
    parents, parent_rows, source_hashes = {}, {}, {str(p): sha(p) for p in data_paths + [selected_path]}
    for label in ("A", "B"):
        path = args.selected / selected["heads"][label]["file"]
        source_hashes[str(path)] = sha(path)
        original = json.loads(path.read_text())
        if (original["content_digest"] != selected["heads"][label]["content_digest"]
                or digest({k: v for k, v in original.items() if k != "content_digest"}) != original["content_digest"]):
            raise ValueError("parent content changed")
        parents[label] = numerical_head("cell:editability-parent-" + label, ENCODER, 4,
                                       original["weights_q24"], original["bias_q24"])
        weights = np.asarray(original["weights_q24"], dtype=np.int64).reshape(6, 3072)
        parent_rows[label] = []
        for action in range(4):
            permitted = weights[action, 512 * action:512 * (action + 1)]
            if np.count_nonzero(weights[action]) != np.count_nonzero(permitted):
                raise ValueError("original block mask differs")
            parent_rows[label].append(np.r_[original["bias_q24"][action], permitted])
    write_new(root / "INTENT.json", {"source_sha256": source_hashes, "protocol_sha256": PROTOCOL_SHA,
               "code_sha256": {name: sha(source / name) for name in ("run_editability.py", "editability_math.py")},
               "numpy": np.__version__, "scipy": scipy.__version__, "python": platform.python_version(),
               "directions": ["A-to-B", "B-to-A"], "final_data": False, "backward_calls": 0,
               "hypothesis_class_changes_from_shared_to_independent_rows": True})
    designs, certificates = [], []
    for action in range(4):
        q = np.c_[np.full(len(rows), Q, dtype=np.int64), inputs[:, 512 * action:512 * (action + 1)]]
        designs.append(q)
        certificates.append({"action": "ABCD"[action], "retention": rank_certificate(q[111:]),
                             "combined": rank_certificate(q)})
    write_new(root / "RANK_CERTIFICATES.json", certificates)
    outcomes = []
    for parent_label, target_label in (("A", "B"), ("B", "A")):
        name = parent_label + "-to-" + target_label
        target_index = ("A", "B").index(target_label)
        coefficients = {"projected_ridge": [], "min_infinity": []}
        fits = {"projected_ridge": [], "min_infinity": []}
        for action, q in enumerate(designs):
            parent_q = parent_rows[parent_label][action]
            x = q.astype(np.float64) / Q
            target = np.asarray([r["teacher_actions"][target_index] == "ABCD"[action] for r in rows[:111]], dtype=np.float64)
            ridge, receipt = projected_ridge(x[:111], x[111:], parent_q.astype(np.float64) / Q, target)
            coefficients["projected_ridge"].append(ridge)
            fits["projected_ridge"].append(receipt)
            b_scaled = [int(v) * Q**2 for v in target]
            b_scaled += [sum(int(v) * int(w) for v, w in zip(row, parent_q)) for row in q[111:]]
            lp, receipt = minimum_infinity_interpolant(q, b_scaled)
            coefficients["min_infinity"].append(lp)
            fits["min_infinity"].append(receipt)
        for method in coefficients:
            label = name + "-" + method
            value = {"name": label, "parent": parent_label, "target": target_label, "method": method,
                     "fits": fits[method], "actual_native_execution": False, "final_data": False}
            parameters = coefficients[method]
            eligible = all(p is not None and np.isfinite(p).all() and np.max(np.abs(p)) <= 8 for p in parameters)
            value["continuous_parameters_in_native_box"] = eligible
            if not eligible:
                value["refusal"] = "no complete finite within-box head; no clipping or substitute head"
                write_new(root / (label + ".json"), value)
                outcomes.append(value)
                continue
            weights = [0] * (6 * 3072)
            bias = [0, 0, 0, 0, 0, Q // 2]
            for action, row in enumerate(parameters):
                frozen = quantize_exact(row)
                bias[action] = frozen[0]
                start = action * 3072 + action * 512
                weights[start:start + 512] = frozen[1:]
            head = numerical_head("cell:exposed-editability-" + label, ENCODER, 4, weights, bias)
            value["head"] = head
            value["continuous_parameters"] = [p.tolist() for p in parameters]
            evaluations = []
            for index, row in enumerate(rows):
                item = {"observation_digest": row["observation_digest"], "split": "train" if index < 111 else "retention"}
                try:
                    parent_logits, parent_u = native_outputs(parents[parent_label], row["features_q24"])
                    logits, u = native_outputs(head, row["features_q24"])
                    before = strict_action(parent_logits, parent_u, tuple("ABCD"))
                    after = strict_action(logits, u, tuple("ABCD"))
                    item.update(parent_logits_q24=parent_logits, logits_q24=logits, parent_action=before,
                                action=after, target_teacher_action=row["teacher_actions"][target_index])
                    if index >= 111:
                        bounds = [retention_bound(designs[a][index], parameters[a], parent_rows[parent_label][a]) for a in range(4)]
                        actual = [abs(x - y) for x, y in zip(parent_logits, logits)]
                        if any(error > bound[0] for error, bound in zip(actual, bounds)):
                            raise ArithmeticError("exact rational quantization bound violated")
                        item.update(exact_rational_continuous_retention_residual_max=float(max(b[1] for b in bounds)),
                                    native_logit_differences=actual, proved_per_logit_integer_bounds=[b[0] for b in bounds],
                                    selected_action_preserved=before == after)
                except ValueError as error:
                    item["numerical_refusal"] = str(error)
                evaluations.append(item)
            value["evaluations"] = evaluations
            value["training_teacher_agreement"] = sum(r.get("action") == r.get("target_teacher_action") for r in evaluations[:111] if "action" in r)
            value["protected_actions_preserved"] = sum(r.get("selected_action_preserved", False) for r in evaluations[111:])
            value["numerical_output_refusals"] = sum("numerical_refusal" in r for r in evaluations)
            write_new(root / (label + ".json"), value)
            outcomes.append(value)
    summary = {"status": "completed", "known_training_states": 111, "known_retention_states": 8,
               "no_fresh_semantic_samples": True, "actual_native_execution": False,
               "whole_script_body_wall_ns": time.perf_counter_ns() - started,
               "certified_combined_ranks": [c["combined"]["rational_rank_lower_bound"] for c in certificates],
               "outcomes": [{k: v for k, v in item.items() if k not in ("head", "continuous_parameters", "evaluations", "fits")} for item in outcomes]}
    write_new(root / "RESULT.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
