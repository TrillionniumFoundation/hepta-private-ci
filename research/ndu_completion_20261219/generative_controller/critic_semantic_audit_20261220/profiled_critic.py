"""Analytically profiled intercept; retrospective fixed-lambda diagnostic runner."""
import argparse
import csv
from fractions import Fraction as F
import json
import math
from pathlib import Path
import time

import numpy as np

from audit import (BASE, HERE, METRICS, SPLITS, admit, decide, digest, features,
                   independent_ce, load, mean, need, originals, write, csv_write)


def profile_stats(x, y, theta, ridge):
    """Drop theta-independent constants; penalize slopes, not the intercept."""
    scores = x @ theta
    anchor = float(np.max(scores))
    weights = np.exp(scores - anchor)
    total = float(weights.sum())
    weights /= total
    log_mean = anchor + math.log(total / len(y))
    y_mean = float(np.mean(y))
    center, yx = weights @ x, (y[:, None] * x).mean(axis=0)
    shifted = x - center
    value = y_mean * log_mean - float(yx @ theta) + ridge * float(theta @ theta) / 2
    gradient = y_mean * center - yx + ridge * theta
    hessian = y_mean * (shifted.T * weights) @ shifted + ridge * np.eye(x.shape[1])
    return value, gradient, hessian, math.log(y_mean) - log_mean


def fit_profiled_moment(features_with_intercept, targets, ridge=1.0):
    x, y = np.asarray(features_with_intercept, dtype=float), np.asarray(targets, dtype=float)
    need(x.ndim == 2 and len(x) > 0 and x.shape[1] >= 1 and y.shape == (len(x),), "profile fit shape")
    need(np.isfinite(x).all() and np.isfinite(y).all() and (y > 0).all() and (x[:, 0] == 1).all(), "finite positive data and intercept")
    need(math.isfinite(ridge) and ridge > 0, "positive slope ridge")
    slopes, theta = x[:, 1:], np.zeros(x.shape[1] - 1)
    for iteration in range(101):
        value, gradient, hessian, intercept = profile_stats(slopes, y, theta, ridge)
        residual = float(np.linalg.norm(gradient))
        need(math.isfinite(value) and math.isfinite(residual), "finite profiled objective")
        if residual <= 1e-11:
            weights = np.r_[intercept, theta]
            error = float(np.mean(np.exp(x @ weights)) - np.mean(y))
            need(abs(error) <= 2e-13 * max(1.0, float(np.mean(y))), "profile moment matching")
            return {"weights": weights.tolist(), "ridge_slopes": ridge, "intercept_penalized": False,
                    "iterations": iteration, "gradient_norm": residual, "training_mean_moment_error": error}
        need(iteration < 100, "profiled Newton iteration limit")
        direction = np.linalg.solve(hessian, gradient)
        decrease, step = float(gradient @ direction), 1.0
        need(decrease > 0, "profiled Newton descent")
        for _ in range(60):
            trial = theta - step * direction
            v, g, _, _ = profile_stats(slopes, y, trial, ridge)
            rounding = 8 * np.finfo(float).eps * max(1.0, abs(value))
            if v <= value - 1e-4 * step * decrease or (decrease <= rounding and v <= value + rounding and np.linalg.norm(g) < residual * (1 - 1e-4 * step)):
                theta = trial
                break
            step /= 2
        else:
            raise ValueError("profiled Newton line search")


def verify():
    x = np.array([[1, -1, .2], [1, .3, -.4], [1, .7, .8], [1, 1.2, -.5]])
    y, theta, h = np.array([.4, .7, .6, .9]), np.array([.2, -.1]), 1e-5
    _, gradient, hessian, _ = profile_stats(x[:, 1:], y, theta, 1.0)
    numerical_g, numerical_h = [], []
    for j in range(2):
        delta = np.eye(2)[j] * h
        plus, minus = profile_stats(x[:, 1:], y, theta + delta, 1.0), profile_stats(x[:, 1:], y, theta - delta, 1.0)
        numerical_g.append((plus[0] - minus[0]) / (2 * h))
        numerical_h.append((plus[1] - minus[1]) / (2 * h))
    ge, he = float(np.max(np.abs(gradient - numerical_g))), float(np.max(np.abs(hessian - np.asarray(numerical_h).T)))
    need(max(ge, he) < 1e-8, "independent finite differences")
    constant = fit_profiled_moment(x, np.full(4, .6))
    need(np.max(np.abs(np.asarray(constant["weights"])[1:])) < 1e-12, "constant target slopes")
    fitted, shifted = fit_profiled_moment(x, y), x.copy()
    shifted[:, 1:] += [2, -3]
    shifted_fit = fit_profiled_moment(shifted, y)
    error = float(np.max(np.abs(x @ fitted["weights"] - shifted @ shifted_fit["weights"])))
    need(error < 1e-10, "feature translation invariance")
    return {"gradient_difference_max": ge, "hessian_difference_max": he, "constant_target_zero_slopes": True,
            "translation_log_prediction_error": error, "mean_moment_error": fitted["training_mean_moment_error"], "passed": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit-results", type=Path, default=HERE / "results")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    started, identities = time.perf_counter(), {}
    checks = verify()
    suite, _ = originals(HERE / "original_critic_artifacts.tar.xz", identities)
    manifest = json.loads((args.audit_results / "OUTPUT_MANIFEST.json").read_text())
    raw = (args.audit_results / "CASE_QUALITY.csv").read_bytes()
    need(digest(raw) == manifest["CASE_QUALITY.csv"]["sha256"], "diagnostic quality identity")
    qrows = list(csv.DictReader(raw.decode().splitlines()))
    qualities = {(int(r["packet_index"]), r["action"]): r for r in qrows if r["variant"] == "known_projected"}
    runtime = BASE / "continuation_runtime/generative_text_cohort_v1"
    values = {k: load(runtime / n, identities) for k, n in (("inputs", "INPUTS.json"), ("outputs", "OUTPUTS.json"), ("runtime", "RUN_MANIFEST.json"), ("fixed", "PREDICTIONS_FIXED_BEFORE_SCORING.json"))}
    packets, indexed = admit(**values, output_sha=digest((runtime / "OUTPUTS.json").read_bytes()))
    x = {i: features(packets[i]["damaged_text"], indexed[i, "initial"]) for i in packets}
    eta = F(1, 256)
    observed = {(i, a): math.exp(float((eta * indexed[i, "refine"]["output_token_count"] if a == "refine" else 0) - F(qualities[i, a][METRICS[0]]))) for i in packets for a in ("initial", "refine")}
    train = sorted(SPLITS["train"])
    heads = {head: fit_profiled_moment([x[i] for i in train], [observed[i, action] for i in train], ridge=1.0) for head, action in (("stop", "initial"), ("refine", "refine"))}
    key = suite["selected"]["ndu/known_projected/eta_1_256"]["candidate"]
    groups = {"all": sorted(packets), **{k: sorted(v) for k, v in SPLITS.items()}, **{p: [i for i in packets if qualities[i, "initial"]["participant"] == p] for p in sorted({r["participant"] for r in qualities.values()})}}
    rows, decisions = [], {}
    for arm, arm_heads in (("original_ridge", suite["candidates"][key]["heads"]), ("profiled_intercept", heads)):
        decisions[arm] = {i: decide(x[i], indexed[i, "initial"]["output_token_count"], arm_heads, "ndu", float(eta)) for i in packets}
        for group, indices in groups.items():
            chosen = [decisions[arm][i]["action"] for i in indices]
            costs = [indexed[i, "initial"]["output_token_count"] + (indexed[i, "refine"]["output_token_count"] if a == "refine" else 0) for i, a in zip(indices, chosen)]
            for action, head in (("initial", "stop"), ("refine", "refine")):
                pred = [math.exp(decisions[arm][i]["stop_value" if head == "stop" else "refine_value"]) for i in indices]
                target = [observed[i, action] for i in indices]
                rows.append({"arm": arm, "group": group, "n": len(indices), "action_head": action,
                    "moment_rmse": math.sqrt(mean([(p - y) ** 2 for p, y in zip(pred, target)])),
                    "moment_prediction_bias": mean([p - y for p, y in zip(pred, target)]), "refinements": sum(a == "refine" for a in chosen),
                    "missing_quality_ce": independent_ce([F(qualities[i, a][METRICS[1]]) for i, a in zip(indices, chosen)], costs, eta),
                    "legacy_quality_ce": independent_ce([F(qualities[i, a][METRICS[0]]) for i, a in zip(indices, chosen)], costs, eta)})
    csv_write(args.out / "GROUPS.csv", rows)
    write(args.out / "PROFILED_HEADS.json", heads)
    write(args.out / "CHECKS.json", checks)
    write(args.out / "SUMMARY.json", {"new_decoder_calls": 0, "new_moment_heads_fitted": 2, "training_indices": train,
        "ridge_fixed_to_original_primary": 1.0, "outcome_based_hyperparameter_selection": False, "independent_test": False,
        "scope": "Retrospective mechanism diagnostic on already revealed outcomes; no new generalization or semantic gain claim.",
        "changed_actions_all_96": sum(decisions["original_ridge"][i]["action"] != decisions["profiled_intercept"][i]["action"] for i in packets),
        "decisions": decisions, "original_candidate": key, "quality_sha256": digest(raw), "input_identities": identities,
        "source_sha256": digest(Path(__file__).read_bytes()), "wall_seconds": time.perf_counter() - started})
    print("Profiled-intercept diagnostic completed; original artifacts unchanged.")


if __name__ == "__main__":
    main()
