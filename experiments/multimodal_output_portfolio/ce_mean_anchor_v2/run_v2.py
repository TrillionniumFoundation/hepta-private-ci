#!/usr/bin/env python3
"""One fixed CE boundary-anchor comparison; exact quadrature, no sampling."""
from __future__ import annotations

import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import platform

import mpmath as mp
import numpy as np

from curve_bounds import encode_bound, envelopes
from fit_model import evaluate, solve
from problem import dataset, decide, prediction

FREE = (1, 2, 3, 5, 6, 7)
PROFILES = (
    ("baseline_r64", "baseline", 1 / 64),
    ("anchored_r64", "anchored", 1 / 64),
    ("baseline_r256", "baseline", 1 / 256),
    ("anchored_r256", "anchored", 1 / 256),
)


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def number(value):
    return mp.mpf(value.numerator) / value.denominator if isinstance(value, F) else mp.mpf(value)


def full_coefficients(free_coefficients, arm, anchors):
    if arm == "baseline":
        return [float(x) for x in free_coefficients]
    result = [float(anchors[0]), 0.0, 0.0, 0.0, float(anchors[1]), 0.0, 0.0, 0.0]
    for index, value in zip(FREE, free_coefficients):
        result[index] = float(value)
    return result


def original_domain(coefficients, rows):
    for row in rows:
        value = prediction(coefficients, row.eta, row.action, 3)
        if not math.isfinite(value) or not -32 <= value <= 32:
            return False
        if not -64 <= row.eta * (value - row.outcome) <= 64:
            return False
    return True


def fit_one(key, arm, ridge, rows, anchors, output):
    working = rows if arm == "baseline" else tuple(
        replace(row, phi=tuple(row.phi[j] for j in FREE),
                outcome=float(F.from_float(row.outcome) - anchors[row.action]))
        for row in rows
    )
    state = {}
    with (output / (key + "_TRACE.jsonl")).open("x", encoding="utf-8") as trace:
        def record(event):
            event = dict(event)
            candidate = None
            if event["type"] == "iterate":
                state["coefficients"] = np.array(event["coefficients"])
                candidate = state["coefficients"]
            elif event["type"] == "direction":
                state["direction"] = np.array(event["direction"])
            elif event["type"] == "trial" and "objective" in event:
                candidate = state["coefficients"] + event["step"] * state["direction"]
            if candidate is not None:
                full = full_coefficients(candidate, arm, anchors)
                event["original_prediction_domain_ok"] = bool(original_domain(full, rows))
            trace.write(json.dumps(event, allow_nan=False) + "\n")
            trace.flush()
            os.fsync(trace.fileno())
            retained = event["type"] == "iterate" or event.get("accepted", False)
            if retained and event.get("original_prediction_domain_ok") is False:
                raise ValueError("Accepted point leaves the original uncentered prediction domain")

        coefficients, solver = solve(working, ridge, record)
    full = full_coefficients(coefficients, arm, anchors)
    value, gradient, _ = evaluate(working, coefficients, ridge)
    constant = 0.0 if arm == "baseline" else ridge * sum(float(x) ** 2 for x in anchors) / 2
    return {
        "key": key, "arm": arm, "ridge": ridge, "status": "fit_completed",
        "free_coefficients": coefficients.tolist(), "full_coefficients": full,
        "free_dimension": len(coefficients), "solver": solver,
        "centered_objective": float(value), "fixed_anchor_ridge_constant": float(constant),
        "original_full_ridge_objective": float(value + constant),
        "production_gradient_norm": float(np.linalg.norm(gradient)),
        "original_prediction_domain_ok": bool(original_domain(full, rows)),
    }


def independent_stationarity(fit, rows):
    coefficients = [number(x) for x in fit["full_coefficients"]]
    ridge = number(fit["ridge"])

    def objective(values):
        total = mp.mpf(0)
        for row in rows:
            value = mp.fsum(c * number(p) for c, p in zip(values, row.phi))
            eta, difference = number(row.eta), value - number(row.outcome)
            loss = (mp.exp(eta * difference) - 1 - eta * difference) / eta**2
            total += number(row.weight) * loss
        return total + ridge * mp.fsum(c * c for c in values) / 2

    gradients = []
    for index in range(8):
        def coordinate(value, index=index):
            changed = coefficients.copy()
            changed[index] = value
            return objective(changed)
        gradients.append(mp.diff(coordinate, coefficients[index]))
    indices = tuple(range(8)) if fit["arm"] == "baseline" else FREE
    residual = mp.sqrt(mp.fsum(gradients[j] ** 2 for j in indices))
    exact_value = objective(coefficients)
    return {
        "method": "mpmath_70_digit_diff_of_original_outcome_objective",
        "original_objective": mp.nstr(exact_value, 75),
        "all_eight_gradient_coordinates": [mp.nstr(x, 75) for x in gradients],
        "stationarity_indices": list(indices),
        "free_gradient_norm": mp.nstr(residual, 75),
        "reference_gradient_absolute_error_bound": None,
        "conditional_parameter_distance_diagnostic": mp.nstr(residual / ridge, 75),
        "conditional_objective_gap_diagnostic": mp.nstr(residual**2 / (2 * ridge), 75),
        "diagnostic_assumption": "A rigorous bound requires r+e_g in place of r; mp70 does not certify e_g.",
        "gradient_gate_passed": bool(residual <= mp.mpf("2.1e-12")),
        "objective_agreement_passed": bool(abs(exact_value - number(fit["original_full_ridge_objective"]))
        <= mp.mpf("2e-12") * (1 + abs(exact_value))),
        "is_formal_interval_reference": False,
    }


def policies(fit, risks, truths, arrays):
    coefficients, key = fit["full_coefficients"], fit["key"]
    scores, choices, regrets, errors = [], [], [], []
    domain_ok = True
    for eta, truth in zip(risks, truths):
        selected, actual_scores = decide(coefficients, eta, 3, 2)
        restricted, _ = decide(coefficients, eta, 3, 1)
        if restricted != 0:
            raise AssertionError("Original physical budget mask changed")
        values = [float(actual_scores[0]), float(actual_scores[1])]
        domain_ok = domain_ok and all(-32 <= x <= 32 for x in values)
        scores.append(values)
        choices.append(int(selected))
        regrets.append(float(max(truth) - truth[selected]))
        errors.append([float(abs(number(x) - y)) for x, y in zip(values, truth)])
    score_array = np.array(scores)
    choice_array = np.array(choices, dtype=np.int8)
    regret_array = np.array(regrets)
    error_array = np.array(errors)
    arrays[key + "_scores"] = score_array
    arrays[key + "_choices_budget2"] = choice_array
    arrays[key + "_regrets_budget2"] = regret_array
    arrays[key + "_absolute_errors"] = error_array
    bound = envelopes(coefficients, 3)

    def summarize(indices):
        subregret = regret_array[indices]
        return {
            "point_count": int(len(subregret)),
            "maximum_actual_regret_budget2": float(np.max(subregret)),
            "wrong_choice_count_budget2": int(np.count_nonzero(subregret > 0)),
            "maximum_prediction_error": np.max(error_array[indices], axis=0).tolist(),
            "actual_regret_budget1": 0.0,
        }

    return {
        "eta_zero": {"scores": scores[0], "chosen_action_budget2": choices[0], "regret_budget2": regrets[0]},
        "original_grid": summarize(np.arange(0, 4097, 128)),
        "fixed_dense_grid": summarize(np.arange(4097)),
        "whole_risk_bounds_from_unchanged_v1": encode_bound(bound),
        "represented_prediction_domain_ok": bool(domain_ok),
        "mean_anchor_exact_at_zero": bool(fit["arm"] != "anchored" or scores[0] == [0.5, 0.75]),
        "dense_grid_is_independent_content_generalization": False,
    }


def main(output):
    output.mkdir(parents=False, exist_ok=False)
    root = Path(__file__).resolve().parent
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    source_check = {name: hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
                    for name, digest in protocol["source_sha256"].items()}
    save(output / "START.json", {
        "source_hash_matches": source_check,
        "python": platform.python_version(), "numpy": np.__version__, "mpmath": mp.__version__,
        "protocol_sha256": hashlib.sha256((root / "PROTOCOL.json").read_bytes()).hexdigest(),
        "sampling": False, "new_content": False, "model_calls": 0,
    })
    if not all(source_check.values()):
        raise ValueError("Frozen source identity mismatch")
    rows, _ = dataset("entropic")
    anchors = tuple(
        sum((row.weight * F.from_float(row.outcome) for row in rows if row.action == action), F(0))
        / sum((row.weight for row in rows if row.action == action), F(0))
        for action in (0, 1)
    )
    save(output / "ANCHORS.json", {
        "source": "same_complete_training_rows_conditional_weighted_means",
        "exact_means": [str(x) for x in anchors],
        "independent_sample_count": None, "validation_labels_used_for_fit": False,
    })
    fits = []
    for key, arm, ridge in PROFILES:
        try:
            fit = fit_one(key, arm, ridge, rows, anchors, output)
        except Exception as exc:
            fit = {"key": key, "arm": arm, "ridge": ridge, "status": "fit_failed", "error": repr(exc)}
        fits.append(fit)
        save(output / (key + "_FIT.json"), fit)
    save(output / "PRODUCTION_FITS.json", fits)
    mp.mp.dps = 70
    risks = [j / 2048 for j in range(4097)]
    truths = [(mp.mpf("0.5"), mp.mpf("0.75") if eta == 0 else
               mp.mpf("0.75") - mp.log(mp.cosh(mp.mpf("1.75") * number(eta))) / number(eta))
              for eta in risks]
    arrays = {"eta": np.array(risks), "true_ce": np.array([[float(x) for x in pair] for pair in truths])}
    previous = json.loads((root / "BASELINE_RESULT_V1.json").read_text())
    previous_fits = {row["fit"]: row for row in previous["completed_fits"]}
    results = []
    for fit in fits:
        item = {"key": fit["key"], "status": fit["status"], "numerical_validation_passed": False}
        if fit["status"] == "fit_completed":
            try:
                reference = independent_stationarity(fit, rows)
                item["reference"] = reference
                item["policy"] = policies(fit, risks, truths, arrays)
                if fit["arm"] == "baseline":
                    old = previous_fits[fit["key"].replace("baseline", "entropic")]
                    distance = mp.sqrt(mp.fsum((number(x) - number(y))**2
                                       for x, y in zip(fit["full_coefficients"], old["coefficients"])))
                    allowed = (mp.mpf(reference["free_gradient_norm"]) + mp.mpf(old["independent_gradient_norm"])) / number(fit["ridge"])
                    item["v1_same_objective_parameter_distance"] = mp.nstr(distance, 75)
                    item["v1_conditional_residual_distance_diagnostic"] = mp.nstr(allowed, 75)
                    item["v1_reproduction_is_numerical_consistency_check"] = True
                    item["v1_reproduction_passed"] = bool(distance <= allowed + mp.mpf("1e-35"))
                item["numerical_validation_passed"] = bool(all((
                    reference["gradient_gate_passed"], reference["objective_agreement_passed"],
                    fit["original_prediction_domain_ok"], item["policy"]["represented_prediction_domain_ok"],
                    item["policy"]["mean_anchor_exact_at_zero"], item.get("v1_reproduction_passed", True),
                )))
            except Exception as exc:
                item["status"] = "verification_failed"
                item["error"] = repr(exc)
        results.append(item)
        save(output / (fit["key"] + "_EVALUATION.json"), item)
    with (output / "GRID.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    comparisons = []
    by_key = {fit["key"]: fit for fit in fits}
    for suffix in ("r64", "r256"):
        baseline, anchored = by_key["baseline_" + suffix], by_key["anchored_" + suffix]
        if baseline["status"] == anchored["status"] == "fit_completed":
            comparisons.append({"ridge": baseline["ridge"],
                "anchored_minus_baseline_original_objective": float(anchored["original_full_ridge_objective"] - baseline["original_full_ridge_objective"])})
    save(output / "RESULT.json", {
        "schema": "hepta.ce_mean_anchor_v2.fixed_comparison",
        "profiles": results, "objective_comparisons": comparisons,
        "optimization_validation_is_separate_from_policy_improvement": True,
        "zero_regret_gate": False, "sample_training": False,
        "unknown_content_generalization_claim": False,
        "all_predeclared_profiles_attempted": bool(len(fits) == 4),
        "all_numerical_validation_passed": bool(all(item["numerical_validation_passed"] for item in results)),
        "all_failures_and_positive_regrets_retained": True,
        "grid_sha256": hashlib.sha256((output / "GRID.npz").read_bytes()).hexdigest(),
    })
    print(json.dumps({"result_path": str(output / "RESULT.json"), "profiles": [x["status"] for x in results]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)
