#!/usr/bin/env python3
"""Bounded split/prune learning over synthetic observable numeric traces.

NumPy research graph; no native service, agent, WAN, reward or retention gate.
"""
import argparse
import copy
import csv
import gzip
import hashlib
import json
import platform
import resource
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import scipy
from scipy.stats import t as student_t
from threadpoolctl import threadpool_info, threadpool_limits

SEEDS = [2003, 2011, 2017, 2027, 2029, 2039, 2053, 2063, 2069, 2081,
         2083, 2087, 2089, 2099, 2111, 2113, 2129, 2131, 2137, 2141]
SCENARIOS = ["piecewise_stationary", "piecewise_to_linear", "linear_noise_control"]
LEARNERS = ["adaptive_split_prune", "random_split", "residual_split_no_prune"]
BASELINES = ["pooled_affine", "static_quadrants", "oracle_phase_schedule"]
PROTOCOL = {
    "schema": "hepta.controlled-circuit-growth.v1", "seeds": SEEDS,
    "development_seeds": [7011, 7013], "scenarios": SCENARIOS,
    "rounds": 8, "change_after_round": 4, "max_leaves": 4, "features": 6, "outputs": 2,
    "train_users_per_round": 24, "rolling_train_rounds": 2, "rows_per_user": 8,
    "validation_users_per_window": 2048, "final_users_per_panel": 256,
    "split_axes": [0, 1, 2, 3, 4, 5], "split_training_quantiles": [0.25, 0.5, 0.75],
    "minimum_child_training_rows": 24, "ridge_lambda_each_leaf": 1.0,
    "maximum_training_candidates_per_policy_round": 64,
    "complexity_penalty_per_extra_leaf": 0.025,
    "penalty_units": "dimensionless design proxy, not seconds, energy or currency",
    "loss": "mean coordinatewise squared error clipped to [0,1], then mean within user",
    "study_delta": 0.05, "maximum_gated_proposals_per_study": 24,
    "gate_alpha": 0.05 / 24, "gate_acceptance_margin": 1e-10,
    "gate": "paired empirical-Bernstein LCB; unbiased user variance; width 2; fresh windows",
    "gate_scope": "candidate vs current-round refitted baseline; one seed/scenario only",
    "retention_gate": False, "refit_is_gated": False,
    "final_panels": ["current_task", "old_piecewise_task", "new_axis_task"],
    "comparison_budget": "same rolling training rows and at most four leaves; actual costs retained",
    "test_selection": "no test observations used until all eight rounds finish",
    "authority": "offline_synthetic_research_no_chain_gate_no_publication_permission",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def measure(function, *args):
    wall, cpu = time.perf_counter(), time.process_time()
    result = function(*args)
    return result, time.perf_counter() - wall, time.process_time() - cpu


def rng_for(seed, scenario_index, role, round_index):
    return np.random.default_rng(np.random.SeedSequence([seed, scenario_index, role, round_index]))


def phase(scenario, round_index):
    if scenario == "linear_noise_control":
        return "linear"
    if scenario == "piecewise_to_linear" and round_index > PROTOCOL["change_after_round"]:
        return "linear"
    return "piecewise"


def observations(seed, scenario, role, round_index, users, target_kind):
    s = SCENARIOS.index(scenario)
    rng = rng_for(seed, s, role, round_index)
    truth_rng = rng_for(seed, s, 1, 0)
    coefficients = truth_rng.normal(0.0, 0.12, (PROTOCOL["features"] + 1, PROTOCOL["outputs"]))
    count = PROTOCOL["rows_per_user"]
    centers = rng.uniform(-0.35, 0.35, (users, 1, PROTOCOL["features"]))
    x = np.clip(rng.uniform(-1.0, 1.0, (users, count, PROTOCOL["features"])) + centers, -1, 1)
    x = x.reshape(users * count, PROTOCOL["features"])
    y = np.column_stack((x, np.ones(len(x)))) @ coefficients
    if target_kind in ("piecewise", "new_axis"):
        axes = (0, 1) if target_kind == "piecewise" else (2, 3)
        y += 1.5 * np.where(x[:, axes] >= 0, 1.0, -1.0)
    noise = 0.35 if scenario == "linear_noise_control" else 0.08
    y += rng.normal(0, noise, y.shape)
    identity = {"seed": seed, "scenario": scenario, "role": role, "round": round_index,
                "users": users, "rows_per_user": count, "target": target_kind}
    identity["numeric_sha256"] = hashlib.sha256(x.tobytes() + y.tobytes()).hexdigest()
    return x, y, identity


@dataclass
class Node:
    weights: object = None
    axis: object = None
    threshold: object = None
    left: object = None
    right: object = None
    fit_rows: int = 0

    @property
    def leaf(self):
        return self.axis is None


def encode_model(node):
    if node.leaf:
        return {"kind": "leaf", "weights": np.asarray(node.weights).tolist(), "fit_rows": node.fit_rows}
    return {"kind": "route", "axis": node.axis, "threshold": node.threshold,
            "left": encode_model(node.left), "right": encode_model(node.right)}


def structure(node):
    if node.leaf:
        return {"leaves": 1, "nodes": 1, "edges": 0, "depth": 0}
    left, right = structure(node.left), structure(node.right)
    return {"leaves": left["leaves"] + right["leaves"], "nodes": 1 + left["nodes"] + right["nodes"],
            "edges": 2 + left["edges"] + right["edges"], "depth": 1 + max(left["depth"], right["depth"])}


def complexity(node):
    return PROTOCOL["complexity_penalty_per_extra_leaf"] * (structure(node)["leaves"] - 1)


def zero_leaf():
    return Node(weights=np.zeros((PROTOCOL["features"] + 1, PROTOCOL["outputs"])))


def quadrant_tree():
    return Node(axis=0, threshold=0.0,
                left=Node(axis=1, threshold=0.0, left=zero_leaf(), right=zero_leaf()),
                right=Node(axis=1, threshold=0.0, left=zero_leaf(), right=zero_leaf()))


@dataclass
class Cost:
    fit_calls: int = 0
    fit_rows: int = 0
    moment_scalar_products_estimate: int = 0
    fit_wall_seconds: float = 0.0
    fit_cpu_seconds: float = 0.0
    training_wall_seconds: float = 0.0
    training_cpu_seconds: float = 0.0
    validation_wall_seconds: float = 0.0
    validation_cpu_seconds: float = 0.0
    test_wall_seconds: float = 0.0
    test_cpu_seconds: float = 0.0
    prediction_rows: dict = field(default_factory=lambda: {p: 0 for p in ("training", "validation", "test")})
    routing_comparisons: dict = field(default_factory=lambda: {p: 0 for p in ("training", "validation", "test")})

    def fit(self, x, y):
        wall, cpu = time.perf_counter(), time.process_time()
        design = np.column_stack((x, np.ones(len(x))))
        width = design.shape[1]
        result = np.linalg.solve(design.T @ design + np.eye(width), design.T @ y)
        self.fit_calls += 1; self.fit_rows += len(x)
        self.moment_scalar_products_estimate += len(x) * width * (width + y.shape[1])
        self.fit_wall_seconds += time.perf_counter() - wall
        self.fit_cpu_seconds += time.process_time() - cpu
        return result

    def as_dict(self):
        result = {k: v for k, v in self.__dict__.items() if not isinstance(v, dict)}
        for key in ("prediction_rows", "routing_comparisons"):
            for stage, value in getattr(self, key).items():
                result[f"{stage}_{key}"] = value
        result["actual_network_bytes"] = 0
        return result


def regions(node, x, path="", indices=None):
    indices = np.arange(len(x)) if indices is None else indices
    yield path, node, indices
    if not node.leaf:
        mask = x[indices, node.axis] <= node.threshold
        yield from regions(node.left, x, path + "L", indices[mask])
        yield from regions(node.right, x, path + "R", indices[~mask])


def at_path(root, path):
    node = root
    for direction in path:
        node = node.left if direction == "L" else node.right
    return node


def refit(root, x, y, cost):
    updated = copy.deepcopy(root)
    for _, node, indices in regions(updated, x):
        if node.leaf:
            node.weights = cost.fit(x[indices], y[indices]); node.fit_rows = len(indices)
    return updated


def predict(root, x, cost, stage):
    output = np.empty((len(x), PROTOCOL["outputs"]))
    seen = comparisons = 0
    for _, node, indices in regions(root, x):
        if node.leaf:
            output[indices] = x[indices] @ node.weights[:-1] + node.weights[-1]
            seen += len(indices)
        else:
            comparisons += len(indices)
    assert seen == len(x)
    cost.prediction_rows[stage] += seen
    cost.routing_comparisons[stage] += comparisons
    return output


def row_loss(prediction, target):
    return np.mean(np.minimum((prediction - target)**2, 1.0), axis=1)


def training_risk(root, x, y, cost):
    return float(np.mean(row_loss(predict(root, x, cost, "training"), y)))


def descriptions(root, x, allow_prune):
    leaves = structure(root)["leaves"]
    candidates = []
    for path, node, indices in regions(root, x):
        if not node.leaf:
            if allow_prune:
                candidates.append({"kind": "prune", "path": path})
            continue
        if leaves >= PROTOCOL["max_leaves"] or len(indices) < 2 * PROTOCOL["minimum_child_training_rows"]:
            continue
        for axis in PROTOCOL["split_axes"]:
            quantiles = np.quantile(x[indices, axis], PROTOCOL["split_training_quantiles"])
            for threshold in sorted(set(float(v) for v in quantiles)):
                left = int(np.sum(x[indices, axis] <= threshold)); right = len(indices) - left
                if min(left, right) >= PROTOCOL["minimum_child_training_rows"]:
                    candidates.append({"kind": "split", "path": path, "axis": axis, "threshold": threshold})
    assert len(candidates) <= PROTOCOL["maximum_training_candidates_per_policy_round"]
    return candidates


def construct_candidate(base, description, x, y, cost):
    root = copy.deepcopy(base)
    node, indices = [(n, i) for path, n, i in regions(root, x) if path == description["path"]][0]
    if description["kind"] == "prune":
        node.axis = node.threshold = node.left = node.right = None
        node.weights = cost.fit(x[indices], y[indices]); node.fit_rows = len(indices)
    else:
        node.axis, node.threshold = description["axis"], description["threshold"]
        mask = x[indices, node.axis] <= node.threshold
        left, right = indices[mask], indices[~mask]
        node.weights = None
        node.left = Node(weights=cost.fit(x[left], y[left]), fit_rows=len(left))
        node.right = Node(weights=cost.fit(x[right], y[right]), fit_rows=len(right))
    assert structure(root)["leaves"] <= PROTOCOL["max_leaves"]
    return root


def propose(base, x, y, policy, cost, rng):
    candidates = descriptions(base, x, allow_prune=policy == "adaptive_split_prune")
    base_risk = training_risk(base, x, y, cost)
    if not candidates:
        return None, None, [], "no_eligible_structure", base_risk
    if policy == "random_split":
        candidates = [candidates[int(rng.integers(len(candidates)))]]
    records, best_model, best_description, best_score = [], None, None, float("inf")
    for description in candidates:
        model = construct_candidate(base, description, x, y, cost)
        risk = training_risk(model, x, y, cost)
        score = risk + complexity(model)
        records.append({"description": description, "training_clipped_risk": risk,
                        "complexity_proxy": complexity(model), "training_selection_score": score,
                        "model_digest": digest(encode_model(model)), "chosen_by_training": False})
        if score < best_score:
            best_score, best_model, best_description = score, model, description
    chosen_digest = digest(encode_model(best_model))
    for record in records:
        record["chosen_by_training"] = record["model_digest"] == chosen_digest
    if policy != "random_split" and best_score >= base_risk + complexity(base) - 1e-12:
        return None, best_description, records, "training_screen_NoUpdate", base_risk
    return best_model, best_description, records, "candidate_frozen_before_validation", base_risk


def gate(base, candidate, x, y, cost):
    baseline_loss = row_loss(predict(base, x, cost, "validation"), y)
    candidate_loss = row_loss(predict(candidate, x, cost, "validation"), y)
    differences = (baseline_loss - candidate_loss).reshape(-1, PROTOCOL["rows_per_user"]).mean(axis=1)
    n = len(differences); alpha = PROTOCOL["gate_alpha"]
    assert n == PROTOCOL["validation_users_per_window"]
    assert np.min(differences) >= -1 and np.max(differences) <= 1
    variance = float(np.var(differences, ddof=1)); mean = float(np.mean(differences))
    log_term = np.log(2.0 / alpha)
    radius = float(np.sqrt(2.0 * variance * log_term / n) + 14.0 * log_term / (3.0 * (n - 1)))
    penalty_delta = complexity(candidate) - complexity(base)
    lcb = mean - radius - penalty_delta
    return {"users": n, "alpha": alpha, "mean_loss_improvement": mean, "sample_variance": variance,
            "empirical_bernstein_radius": radius, "complexity_proxy_delta": penalty_delta,
            "net_mean_improvement": mean - penalty_delta, "net_lcb": lcb,
            "accepted": bool(lcb > PROTOCOL["gate_acceptance_margin"])}


def prepare_round(model, policy, x, y, cost, rng, current_phase):
    if policy == "static_quadrants" or (policy == "oracle_phase_schedule" and current_phase == "piecewise"):
        model = quadrant_tree()
    elif policy in ("pooled_affine", "oracle_phase_schedule"):
        model = zero_leaf()
    base = refit(model, x, y, cost)
    if policy in LEARNERS:
        candidate, description, records, status, risk = propose(base, x, y, policy, cost, rng)
    else:
        candidate, description, records, status = None, None, [], "fixed_baseline_no_structure_search"
        risk = training_risk(base, x, y, cost)
    return base, candidate, description, records, status, risk


def evaluate_panel(model, x, y, cost):
    prediction = predict(model, x, cost, "test")
    losses = row_loss(prediction, y).reshape(-1, PROTOCOL["rows_per_user"]).mean(axis=1)
    squared = ((prediction - y)**2).mean(axis=1).reshape(-1, PROTOCOL["rows_per_user"]).mean(axis=1)
    return {"clipped_risk": float(np.mean(losses)), "raw_mse": float(np.mean(squared)),
            "risk_plus_complexity_proxy": float(np.mean(losses)) + complexity(model)}, losses, squared


def run_study(seed, scenario):
    policies = BASELINES + LEARNERS
    models = {p: zero_leaf() for p in policies}
    costs = {p: Cost() for p in policies}
    train_blocks, datasets, proposals, candidate_records, round_states = [], [], [], [], []
    common_generation_wall = common_generation_cpu = 0.0
    checkpoint = None
    start = time.perf_counter()
    for round_index in range(1, PROTOCOL["rounds"] + 1):
        current_phase = phase(scenario, round_index)
        block, wall, cpu = measure(observations, seed, scenario, 2, round_index,
                                   PROTOCOL["train_users_per_round"], current_phase)
        common_generation_wall += wall; common_generation_cpu += cpu
        train_blocks.append(block); train_blocks = train_blocks[-PROTOCOL["rolling_train_rounds"]:]
        datasets.append(block[2])
        x = np.vstack([b[0] for b in train_blocks]); y = np.vstack([b[1] for b in train_blocks])
        queued = {}
        for policy in policies:
            before = digest(encode_model(models[policy]))
            rng = rng_for(seed, SCENARIOS.index(scenario), 20 + policies.index(policy), round_index)
            prepared, wall, cpu = measure(prepare_round, models[policy], policy, x, y,
                                         costs[policy], rng, current_phase)
            costs[policy].training_wall_seconds += wall
            costs[policy].training_cpu_seconds += cpu
            base, candidate, description, records, status, risk = prepared
            models[policy] = base
            queued[policy] = {"base": base, "candidate": candidate, "description": description,
                              "status": status, "risk": risk, "before_refit_digest": before,
                              "base_digest": digest(encode_model(base)),
                              "candidate_digest": digest(encode_model(candidate)) if candidate else None,
                              "training_wall_seconds": wall, "training_cpu_seconds": cpu}
            for index, record in enumerate(records):
                candidate_records.append({"seed": seed, "scenario": scenario, "round": round_index,
                                          "policy": policy, "candidate_index": index, **record})
        # All policies' candidates are now frozen. No validation feature/label
        # from this window existed during candidate selection above.
        validation, wall, cpu = measure(observations, seed, scenario, 3, round_index,
                                        PROTOCOL["validation_users_per_window"], current_phase)
        common_generation_wall += wall; common_generation_cpu += cpu
        datasets.append(validation[2]); vx, vy = validation[:2]
        window_digest = digest(validation[2])
        for policy in policies:
            item = queued[policy]
            accepted = False
            gate_result = None
            wall = cpu = 0.0
            if policy in LEARNERS and item["candidate"] is not None:
                assert digest(encode_model(item["base"])) == item["base_digest"]
                assert digest(encode_model(item["candidate"])) == item["candidate_digest"]
                gate_result, wall, cpu = measure(gate, item["base"], item["candidate"], vx, vy, costs[policy])
                costs[policy].validation_wall_seconds += wall
                costs[policy].validation_cpu_seconds += cpu
                accepted = gate_result["accepted"]
                if accepted:
                    models[policy] = item["candidate"]
                item["status"] = "accepted" if accepted else "validation_NoUpdate"
            if policy in LEARNERS:
                proposals.append({"seed": seed, "scenario": scenario, "round": round_index, "policy": policy,
                                  "status": item["status"], "accepted": accepted,
                                  "description": item["description"], "before_refit_digest": item["before_refit_digest"],
                                  "refitted_baseline_digest": item["base_digest"], "candidate_digest": item["candidate_digest"],
                                  "installed_model_digest": digest(encode_model(models[policy])),
                                  "validation_window_digest": window_digest,
                                  "baseline_leaves": structure(item["base"])["leaves"],
                                  "candidate_leaves": structure(item["candidate"])["leaves"] if item["candidate"] else None,
                                  "final_leaves": structure(models[policy])["leaves"],
                                  "gate": gate_result, "validation_wall_seconds": wall, "validation_cpu_seconds": cpu})
            round_states.append({"seed": seed, "scenario": scenario, "round": round_index,
                                 "policy": policy, "target_phase": current_phase, "training_rows": len(x),
                                 "base_training_clipped_risk": item["risk"], "status": item["status"],
                                 "accepted": accepted, **structure(models[policy]),
                                 "training_wall_seconds": item["training_wall_seconds"],
                                 "training_cpu_seconds": item["training_cpu_seconds"],
                                 "validation_wall_seconds": wall, "validation_cpu_seconds": cpu})
        if round_index == PROTOCOL["change_after_round"]:
            checkpoint = copy.deepcopy(models)
    # Final and old-task labels are first generated after every decision above.
    # The saved round-4 and final models face the same independent old-task data.
    panels = [("current_task", phase(scenario, PROTOCOL["rounds"]), 10),
              ("old_piecewise_task", "piecewise", 11), ("new_axis_task", "new_axis", 12)]
    metrics, user_metrics = [], []
    for panel, target, role in panels:
        data, wall, cpu = measure(observations, seed, scenario, role, 0,
                                  PROTOCOL["final_users_per_panel"], target)
        common_generation_wall += wall; common_generation_cpu += cpu
        datasets.append(data[2]); tx, ty = data[:2]
        for policy in policies:
            versions = [("final", models[policy])]
            if panel == "old_piecewise_task":
                versions.append(("round4_checkpoint", checkpoint[policy]))
            for version, model in versions:
                (result, losses, squared), wall, cpu = measure(evaluate_panel, model, tx, ty, costs[policy])
                costs[policy].test_wall_seconds += wall; costs[policy].test_cpu_seconds += cpu
                metrics.append({"seed": seed, "scenario": scenario, "policy": policy, "panel": panel,
                                "version": version, **result, **structure(model)})
                for user, (loss, mse) in enumerate(zip(losses, squared)):
                    user_metrics.append({"seed": seed, "scenario": scenario, "policy": policy, "panel": panel,
                                         "version": version, "user": user, "clipped_risk": float(loss), "raw_mse": float(mse)})
    cost_rows = []
    for policy in policies:
        state = structure(models[policy])
        selected = [p for p in proposals if p["policy"] == policy]
        cost_rows.append({"seed": seed, "scenario": scenario, "policy": policy, **costs[policy].as_dict(), **state,
                          "head_float_parameters": state["leaves"] * (PROTOCOL["features"] + 1) * PROTOCOL["outputs"],
                          "head_array_bytes": state["leaves"] * (PROTOCOL["features"] + 1) * PROTOCOL["outputs"] * 8,
                          "serialized_model_bytes": len(json.dumps(encode_model(models[policy]), separators=(",", ":")).encode()),
                          "accepted_splits": sum(p["accepted"] and p["description"]["kind"] == "split" for p in selected),
                          "accepted_prunes": sum(p["accepted"] and p["description"]["kind"] == "prune" for p in selected),
                          "NoUpdate_rounds": sum(not p["accepted"] for p in selected),
                          "gated_proposals": sum(p["gate"] is not None for p in selected)})
    raw = {"seed": seed, "scenario": scenario, "datasets": datasets, "proposals": proposals,
           "training_candidates": candidate_records,
           "round4_models": {p: encode_model(m) for p, m in checkpoint.items()},
           "final_models": {p: encode_model(m) for p, m in models.items()},
           "common_data_generation_wall_seconds": common_generation_wall,
           "common_data_generation_cpu_seconds": common_generation_cpu,
           "study_wall_seconds": time.perf_counter() - start}
    return metrics, user_metrics, cost_rows, round_states, proposals, raw


def write_csv(path, rows):
    if not rows:
        return
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "wt", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def event_row(event):
    result = {k: v for k, v in event.items() if k not in ("gate", "description")}
    description = event["description"] or {}
    for key in ("kind", "path", "axis", "threshold"):
        result[f"proposed_{key}"] = description.get(key)
    for key in ("users", "alpha", "mean_loss_improvement", "sample_variance", "empirical_bernstein_radius",
                "complexity_proxy_delta", "net_mean_improvement", "net_lcb"):
        result[key] = event["gate"].get(key) if event["gate"] else None
    return result


def interval(values):
    values = np.asarray(values, dtype=float)
    average = float(np.mean(values))
    if len(values) == 1:
        return f"{average:.6g} (n=1)"
    radius = float(student_t.ppf(.975, len(values) - 1) * np.std(values, ddof=1) / np.sqrt(len(values)))
    return f"{average:.6g} [{average-radius:.6g}, {average+radius:.6g}]"


def report(output, seeds, metrics, costs, events, raw_summaries):
    lines = ["# Controlled cell growth: recorded synthetic results", "",
             f"{len(seeds)} independent seeds, three scenarios, eight rounds, at most four affine leaves. All results, rejected candidates and NoUpdate rounds are retained.", "",
             "This is a NumPy tree with an explicit axis/threshold/leaf-size prior. It is not an emergent neural organization, a native CellCircuit service, a distributed run, or a foundation model. Every response is an explicitly visible simulated numeric action. No commercial or user agent was called.", "",
             "## Frozen selection protocol", "",
             "All three adaptive policies freeze at most one candidate each before generating the current round's validation data. Each round has 2,048 new synthetic user groups of eight correlated rows; no validation window is reused. The paired statistic is computed after averaging rows within a user. The empirical-Bernstein bound uses the unbiased user variance, width two and alpha=0.05/(8*3). Its finite-horizon claim is per seed/scenario, conditional on the generator's independent groups and fixed proposals. There is no global guarantee across all 60 studies, Chain acceptance or directed-rounding certificate.", "",
             "Every round first refits the current leaves on the most recent two training blocks. That refit is **not gated**. A structural gate compares a candidate against this current-round refitted baseline, whose digest is recorded. It does not qualify improvement over the preceding deployed model, the initial model or the static baselines.", "",
             "The accepted quantity subtracts 0.025 for each added leaf. This is a dimensionless complexity proxy; measured wall/CPU times remain separate. Accepting better proxy utility can permit worse unpenalized prediction loss. Raw MSE is also retained because clipping changes the statistical target.", "",
             "The candidate class has six coordinate axes, three training quantiles and a minimum of 24 child training rows. Adaptive search and the no-prune variant select on training loss plus the complexity proxy; the random baseline samples a split before fitting it. Every model uses the same rolling training rows, lambda=1 per leaf and the same maximum of four leaves. Actual parameter counts and search work differ and are reported rather than called equal.", "",
             "The static four-quadrant tree knows the generating partition x0/x1 at zero. The oracle phase schedule additionally knows when the task becomes linear and switches to one leaf. This additional information is explicit; neither is a learned topology or a mathematical optimum over all models.", "",
             "Intervals below are descriptive mean and 95% Student-t intervals across independent seeds, not across repeated users, windows or candidates.", ""]
    for scenario in SCENARIOS:
        lines += [f"## {scenario}", "",
                  "| Policy | Final current-task clipped risk | Raw MSE | Risk + complexity proxy | Leaves | Accepted split / prune |",
                  "|---|---:|---:|---:|---:|---:|"]
        for policy in BASELINES + LEARNERS:
            current = [r for r in metrics if r["scenario"] == scenario and r["policy"] == policy
                       and r["panel"] == "current_task" and r["version"] == "final"]
            c = [r for r in costs if r["scenario"] == scenario and r["policy"] == policy]
            lines.append(f"| {policy} | {interval([r['clipped_risk'] for r in current])} | {interval([r['raw_mse'] for r in current])} | {interval([r['risk_plus_complexity_proxy'] for r in current])} | {interval([r['leaves'] for r in c])} | {sum(r['accepted_splits'] for r in c)} / {sum(r['accepted_prunes'] for r in c)} |")
        scoped = [e for e in events if e["scenario"] == scenario]
        lines += ["", f"Recorded learner rounds: {len(scoped)}. Accepted: {sum(e['accepted'] for e in scoped)}. NoUpdate: {sum(not e['accepted'] for e in scoped)}.", ""]
    lines += ["## Old-task retention and unseen-task stress", "",
              "The old-task panel is generated only after all eight rounds. It evaluates the saved round-4 and final models on exactly the same independent old-piecewise users. These observations never gate a split, prune or refit. The table measures total change, including rolling refit and topology changes; it does not isolate pruning as the sole cause. The linear/noise control never trained the piecewise task, so that panel there is another unseen-task stress test, not retention.", "",
              "| Policy, drift scenario | Round-4 old-task clipped risk | Final old-task clipped risk | Paired final-minus-round4 risk | Final new-axis-task risk |",
              "|---|---:|---:|---:|---:|"]
    for policy in BASELINES + LEARNERS:
        scoped = [r for r in metrics if r["scenario"] == "piecewise_to_linear" and r["policy"] == policy]
        before = {r["seed"]: r["clipped_risk"] for r in scoped if r["panel"] == "old_piecewise_task" and r["version"] == "round4_checkpoint"}
        after = {r["seed"]: r["clipped_risk"] for r in scoped if r["panel"] == "old_piecewise_task" and r["version"] == "final"}
        shifted = [r["clipped_risk"] for r in scoped if r["panel"] == "new_axis_task" and r["version"] == "final"]
        lines.append(f"| {policy} | {interval(list(before.values()))} | {interval(list(after.values()))} | {interval([after[s]-before[s] for s in seeds])} | {interval(shifted)} |")
    lines += ["", "A reduction in node count after drift is resource reclamation under a changed objective. It is not old-capability retention. The new-axis task changes the discontinuities to x2/x3 without further training and is deliberately outside the learned task family instance. All policies keep their final fitted model for this stress test.", "",
              "## Measured work and structural cost", "",
              "| Policy | Training wall seconds | Validation prediction wall seconds | Test wall seconds | Ridge fits | Fit rows including search repetitions | Final head-array bytes |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for policy in BASELINES + LEARNERS:
        c = [r for r in costs if r["policy"] == policy]
        values = [np.mean([r[k] for r in c]) for k in ("training_wall_seconds", "validation_wall_seconds", "test_wall_seconds", "fit_calls", "fit_rows", "head_array_bytes")]
        lines.append("| " + policy + " | " + " | ".join(f"{v:.6g}" for v in values) + " |")
    lines += ["", "This cost table reports simple means across the three scenario studies and all seeds, with no confidence claim for that pooled collection. Fits include all rejected search candidates. Training wall time includes fitting, search, scoring and model-digest work; fit-only time is a subset and must not be added again. Validation time includes prediction/scoring for actual gated proposals. Common generation of synthetic data and final report serialization is outside per-policy time.", "",
              f"Mean common synthetic-data generation wall time per study: {np.mean([r['common_data_generation_wall_seconds'] for r in raw_summaries]):.6g} seconds. Each study allocates 192 training user groups, 16,384 validation groups and 768 final test groups. These are generated groups, not physical users or authentic evaluation receipts.", "",
              "The actual tree evaluator routes rows and evaluates one reached leaf per row; it does not compute every expert first. Routing comparisons, prediction rows, nodes/edges/depth and serialized model sizes are recorded. Array bytes exclude Python-object overhead. Moment scalar-product counts are explicit algorithmic estimates, not measured hardware instructions. Actual network bytes are zero: no messages left this local process.", "",
              "## Artifacts and remaining scope", "",
              "`metrics_seed.csv`, `costs_seed.csv`, `round_states.csv.gz` and `proposal_events.csv.gz` retain all per-study observations. Each `study_*.json` includes every training candidate, every frozen proposal/gate result, dataset fingerprints and the actual round-4/final models. Per-user final metrics are retained as compressed CSV files. `protocol.json` and `environment.json` pin source, generator, hyperparameters and software versions.", "",
              "This experiment tests a bounded, engineered tree-growth mechanism. It leaves representation learning, heterogeneous teacher alignment, arbitrary graph/loop discovery, long-term retention, real source permission, independent physical users, native graph adoption and cross-host execution unqualified. The amount of new validation data and search computation is part of the cost, not evidence of free self-organization.", ""]
    (output / "RESULTS.md").write_text("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    args = parser.parse_args()
    seeds = [int(x) for x in args.seeds.split(",")]
    if not seeds or len(set(seeds)) != len(seeds):
        parser.error("distinct seeds are required")
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / "users").mkdir()
    protocol = {**PROTOCOL, "seeds": seeds}
    (args.output / "protocol.json").write_text(json.dumps(protocol, indent=2, allow_nan=False) + "\n")
    environment = {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
                   "platform": platform.platform(), "blas": threadpool_info(), "blas_thread_limit": 1,
                   "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   "utc_started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "complete": False}
    (args.output / "environment.json").write_text(json.dumps(environment, indent=2) + "\n")
    metrics, costs, states, events, summaries = [], [], [], [], []
    started = time.perf_counter()
    try:
        with threadpool_limits(limits=1):
            for seed in seeds:
                for scenario in SCENARIOS:
                    m, users, c, s, e, raw = run_study(seed, scenario)
                    metrics.extend(m); costs.extend(c); states.extend(s); events.extend(e)
                    summaries.append({k: raw[k] for k in ("seed", "scenario", "common_data_generation_wall_seconds", "study_wall_seconds")})
                    (args.output / f"study_{seed}_{scenario}.json").write_text(json.dumps(raw, indent=2, allow_nan=False) + "\n")
                    write_csv(args.output / "users" / f"{seed}_{scenario}.csv.gz", users)
                    for name, rows in (("metrics_seed", metrics), ("costs_seed", costs), ("round_states", states),
                                       ("proposal_events", [event_row(event) for event in events])):
                        suffix = ".csv.gz" if name in ("round_states", "proposal_events") else ".csv"
                        write_csv(args.output / f"{name}{suffix}", rows)
                    (args.output / "progress.json").write_text(json.dumps(summaries, indent=2, allow_nan=False) + "\n")
                    print(json.dumps({"seed": seed, "scenario": scenario, "elapsed_seconds": time.perf_counter()-started,
                                      "accepted": sum(v["accepted"] for v in e),
                                      "adaptive_final_leaves": next(r["leaves"] for r in c if r["policy"] == LEARNERS[0])}), flush=True)
    except Exception as error:
        import traceback
        (args.output / "failure.json").write_text(json.dumps({"error": repr(error), "traceback": traceback.format_exc()}, indent=2) + "\n")
        raise
    report(args.output, seeds, metrics, costs, events, summaries)
    environment.update({"complete": True, "wall_seconds": time.perf_counter()-started,
                        "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        "utc_finished": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    (args.output / "environment.json").write_text(json.dumps(environment, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
