#!/usr/bin/env python3
"""Freeze a saved old branch and add an explicitly labelled new-task cell."""
import argparse
import csv
import hashlib
import importlib.util
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.stats import t
from threadpoolctl import threadpool_limits

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
GROWTH = ROOT / "circuit_growth"
SOURCE_SHA = "1a36b6b1c8cd4f42c87359587fe07ad52bac5f4390c579463a52a7985bda04d5"
source = GROWTH / "run_growth.py"
if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA:
    raise RuntimeError("frozen generator/evaluator source changed")
spec = importlib.util.spec_from_file_location("retention_frozen_growth", source)
g = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = g
spec.loader.exec_module(g)
SCENARIO = "piecewise_to_linear"
PROTOCOL = {
    "schema": "hepta.context-retention-probe.v1", "seeds": g.SEEDS,
    "saved_old_model": "circuit_growth/evidence/study_SEED_piecewise_to_linear.json:round4_models.adaptive_split_prune",
    "frozen_growth_source_sha256": SOURCE_SHA,
    "encoder": "unchanged six numeric coordinates, float64, clip[-1,1]; context is outside encoder",
    "context": "explicit observed 0=old,1=new; fixed router prior; unknown labels rejected",
    "old_training": "original role2 rounds3,4", "new_training": "original role2 rounds7,8",
    "test_roles": {"old": 101, "new": 102}, "test_round": 0, "test_users_each": 256,
    "rows_per_user": 8, "ridge_lambda": 1,
    "selection": "no hyperparameter selection; test is never used for fitting",
    "scope": "conditional noninterference under known context, unchanged encoder and frozen old route/head",
    "authority": "offline_synthetic_research_no_native_adoption_no_automatic_task_identification",
}


@dataclass(frozen=True)
class FrozenNode:
    weights: object = None
    axis: object = None
    threshold: object = None
    left: object = None
    right: object = None
    fit_rows: int = 0

    @property
    def leaf(self):
        return self.axis is None


def decode(raw, frozen):
    node_type = FrozenNode if frozen else g.Node
    if raw["kind"] == "leaf":
        weights = np.array(raw["weights"], dtype=np.float64, copy=True)
        if frozen:
            weights.setflags(write=False)
        return node_type(weights=weights, fit_rows=raw["fit_rows"])
    return node_type(axis=raw["axis"], threshold=raw["threshold"],
                     left=decode(raw["left"], frozen), right=decode(raw["right"], frozen))


def contextual_forward(old, new, features, context, cost):
    if context.shape != (len(features),) or np.any((context != 0) & (context != 1)):
        raise ValueError("explicit known task context is required")
    output = np.empty((len(features), 2))
    for label, model in ((0, old), (1, new)):
        mask = context == label
        output[mask] = g.predict(model, features[mask], cost, "test")
    return output


def metrics(prediction, target):
    return {"clipped_risk": float(np.mean(g.row_loss(prediction, target))),
            "raw_mse": float(np.mean((prediction-target)**2))}


def training(seed, rounds):
    blocks = [g.observations(seed, SCENARIO, 2, r, g.PROTOCOL["train_users_per_round"], g.phase(SCENARIO, r))
              for r in rounds]
    return np.vstack([b[0] for b in blocks]), np.vstack([b[1] for b in blocks]), [b[2] for b in blocks]


def run_seed(seed):
    original_path = GROWTH / "evidence" / f"study_{seed}_{SCENARIO}.json"
    study = json.loads(original_path.read_text())
    saved = study["round4_models"]["adaptive_split_prune"]
    old = decode(saved, True)
    original_digest = g.digest(saved)
    assert g.digest(g.encode_model(old)) == original_digest
    old_x, old_y, old_ids = training(seed, (3, 4))
    new_x, new_y, new_ids = training(seed, (7, 8))
    recorded = {d["round"]: d for d in study["datasets"] if d["role"] == 2}
    assert all(recorded[d["round"]] == d for d in old_ids + new_ids)
    mix_x, mix_y = np.vstack((old_x, new_x)), np.vstack((old_y, new_y))
    costs = {name: g.Cost() for name in ("new_cell", "blind_affine", "blind_old_topology")}
    fitted = {}
    for name, initial, x, y in (("new_cell", g.zero_leaf(), new_x, new_y),
                                ("blind_affine", g.zero_leaf(), mix_x, mix_y),
                                ("blind_old_topology", decode(saved, False), mix_x, mix_y)):
        fitted[name], wall, cpu = g.measure(g.refit, initial, x, y, costs[name])
        costs[name].training_wall_seconds = wall; costs[name].training_cpu_seconds = cpu
    assert g.digest(g.encode_model(old)) == original_digest
    # New test roles are first generated after all model fitting has ended.
    old_test = g.observations(seed, SCENARIO, 101, 0, 256, "piecewise")
    new_test = g.observations(seed, SCENARIO, 102, 0, 256, "linear")
    reference = g.predict(decode(saved, True), old_test[0], g.Cost(), "test")
    features = np.empty((2*len(reference), 6))
    features[::2], features[1::2] = old_test[0], new_test[0]
    context = np.tile([0, 1], len(reference))
    forward_cost = g.Cost()
    paired, wall, cpu = g.measure(contextual_forward, old, fitted["new_cell"], features, context, forward_cost)
    forward_cost.test_wall_seconds = wall; forward_cost.test_cpu_seconds = cpu
    assert np.array_equal(paired[::2], reference), "old branch changed its numerical outputs"
    assert paired[::2].tobytes() == reference.tobytes(), "old branch changed output bits"
    assert g.digest(g.encode_model(old)) == original_digest
    try:
        contextual_forward(old, fitted["new_cell"], features[:1], np.array([2]), g.Cost())
    except ValueError:
        rejected_unknown_context = True
    else:
        raise AssertionError("unknown context silently accepted")
    swapped = contextual_forward(old, fitted["new_cell"], features, 1-context, g.Cost())
    rows = []
    for panel, data, offset in (("old", old_test, 0), ("new", new_test, 1)):
        predictions = {"context_aware_frozen_old_plus_new": paired[offset::2],
                       "wrong_context_stress": swapped[offset::2],
                       "blind_mixed_affine": g.predict(fitted["blind_affine"], data[0], g.Cost(), "test"),
                       "blind_mixed_old_topology": g.predict(fitted["blind_old_topology"], data[0], g.Cost(), "test")}
        if panel == "old":
            predictions["saved_old_reference"] = reference
        for method, prediction in predictions.items():
            rows.append({"seed": seed, "panel": panel, "method": method, **metrics(prediction, data[1])})
    old_shape = g.structure(old)
    old_parameters = old_shape["leaves"] * 7 * 2
    summary = {"seed": seed, "old_branch_digest_before": original_digest,
               "old_branch_digest_after": g.digest(g.encode_model(old)),
               "old_outputs_bitwise_equal": True, "old_output_max_absolute_change": float(np.max(np.abs(paired[::2]-reference))),
               "unknown_context_rejected": rejected_unknown_context,
               "old_head_parameters": old_parameters, "new_head_parameters": 14,
               "context_aware_head_parameters": old_parameters+14,
               "old_nodes": old_shape["nodes"], "context_aware_nodes": old_shape["nodes"]+2,
               "old_edges": old_shape["edges"], "context_aware_edges": old_shape["edges"]+2,
               "new_training_rows": len(new_x), "blind_mixture_training_rows": len(mix_x),
               "new_cell_training_wall_seconds": costs["new_cell"].training_wall_seconds,
               "new_cell_training_cpu_seconds": costs["new_cell"].training_cpu_seconds}
    raw = {"summary": summary, "metrics": rows, "train_sources": old_ids+new_ids,
           "test_sources": [old_test[2], new_test[2]],
           "saved_old_record_sha256": hashlib.sha256(original_path.read_bytes()).hexdigest(),
           "new_cell": g.encode_model(fitted["new_cell"]),
           "fit_costs": {name: cost.as_dict() for name, cost in costs.items()},
           "context_forward_cost": forward_cost.as_dict()}
    return rows, summary, raw


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def interval(values):
    values = np.asarray(values, dtype=float)
    radius = t.ppf(.975, len(values)-1) * np.std(values, ddof=1) / np.sqrt(len(values))
    return f"{np.mean(values):.6g} [{np.mean(values)-radius:.6g}, {np.mean(values)+radius:.6g}]"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(); args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"protocol.json").write_text(json.dumps(PROTOCOL, indent=2, allow_nan=False)+"\n")
    env = {"python": sys.version, "numpy": np.__version__, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "growth_source_sha256": SOURCE_SHA, "blas_thread_limit": 1, "complete": False}
    (args.output/"environment.json").write_text(json.dumps(env, indent=2)+"\n")
    all_rows, summaries = [], []; start = time.perf_counter()
    with threadpool_limits(limits=1):
        for seed in PROTOCOL["seeds"]:
            rows, summary, raw = run_seed(seed)
            all_rows.extend(rows); summaries.append(summary)
            (args.output/f"seed_{seed}.json").write_text(json.dumps(raw, indent=2, allow_nan=False)+"\n")
    write_csv(args.output/"metrics_seed.csv", all_rows)
    write_csv(args.output/"summary_seed.csv", summaries)
    lines = ["# Explicit task-context retention probe", "",
             "Twenty fixed seeds reuse the actual saved drift round-4 branches. The old route and every old affine head are frozen; the six-feature encoder is unchanged. A new explicit observed task-context label selects old or new through a fixed router. One new cell is trained only on the original role2 rounds7/8 data. Test roles101/102 are newly isolated and never fitted.", "",
             "## Numerical results", "", "| Panel | Method | Clipped risk | Raw MSE |", "|---|---|---:|---:|"]
    for panel in ("old", "new"):
        for method in dict.fromkeys(r["method"] for r in all_rows if r["panel"] == panel):
            chosen = [r for r in all_rows if r["panel"] == panel and r["method"] == method]
            lines.append(f"| {panel} | {method} | {interval([r['clipped_risk'] for r in chosen])} | {interval([r['raw_mse'] for r in chosen])} |")
    lines += ["", "Intervals are descriptive 95% Student-t intervals across twenty seeds. Clipped loss can saturate; raw MSE is retained. The mixed blind affine and old-topology models each receive 384 old plus 384 new training rows. The context-aware model retains the already learned old branch and fits its added cell on 384 new rows. This is not equal total historical training cost or equal information.", "",
              "## Noninterference and cost", "",
              "All twenty old branch digests are unchanged. In interleaved old/new batches, every old-context output is bitwise equal to an independently decoded saved old branch; maximum absolute change is zero. Unknown context labels are rejected. For any admissible old-context input, the program invokes the same frozen old function of the same encoded features. Under deterministic evaluation, this structural identity gives old-branch equality; the recorded finite test is a numerical check of that implementation, not a guarantee under changing encoders, route mappings or caller labels.", "",
              "Each old tree has four leaves, 56 head scalars, seven nodes and six edges. The contextual extension has five leaves, 70 head scalars, nine nodes and eight edges: 14 additional head scalars (25% more), one context decision and one new leaf. Float64 head arrays rise from 448 to 560 bytes, excluding objects, routing metadata and runtime buffers. Measured local fitting and conditional-forward costs are recorded per seed; no native, GPU or network speed claim is made.", "",
              "## What was repaired and what was assumed", "",
              "The probe repairs the earlier unconditional overwrite/forgetting by adding an observable task-context signal and keeping the old branch. The frozen old branch preserves its existing errors as well as its capabilities. The fixed router knows which branch is required; this extra information and prior are essential, and swapped-label stress results show the dependence. The protocol does not discover task identity, infer an unknown task, learn a general circuit, retain knowledge under a changing shared backbone, or produce a foundation model or Chain receipt. The preceding failed-retention experiment remains intact.", ""]
    (args.output/"RESULTS.md").write_text("\n".join(lines))
    env.update({"complete": True, "wall_seconds": time.perf_counter()-start})
    (args.output/"environment.json").write_text(json.dumps(env, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"seeds": len(summaries), "old_bitwise_preserved": all(s["old_outputs_bitwise_equal"] for s in summaries), "wall_seconds": env["wall_seconds"]}))


if __name__ == "__main__":
    main()
