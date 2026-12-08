"""Frozen diagnostic of the FLR learner's 16-step proxy; no RSI efficacy claim."""

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys
import time
import types

import numpy as np


SOURCE_COMMIT = "27c48ebcffa4c2413adb6be0156a0af6891c048d"
SOURCE_HASHES = {
    "evolve1_reference.py": "dcbb79d0b40d87bb3f977a15dd00019b987487a6b558e337fe230b509aec2cee",
    "_causal_checks.py": "c17c073a94cf29ba442926b2def9e52008b226c13658480f9110e29bc9aa410d",
}
SEEDS = (41, 67, 101)
ARMS = ("uniform", "R16", "R64", "R16x4")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def write_new(path, value):
    with Path(path).open("xb") as stream:
        stream.write(canonical(value) + b"\n")


def reference(directory):
    directory = Path(directory).resolve()
    for name, expected in SOURCE_HASHES.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != expected:
            raise ValueError("original FLR numerical source identity changed")
    package = types.ModuleType("hepta_flr_original")
    package.__path__ = [str(directory)]
    sys.modules[package.__name__] = package
    return importlib.import_module("hepta_flr_original.evolve1_reference")


def proposal_probabilities(scores):
    scores = np.asarray(scores, dtype=float)
    if scores.shape != (8,) or not np.all(np.isfinite(scores)):
        raise ValueError("eight finite policy scores required")
    logits = np.log(np.full(8, 1 / 8)) + 8 * scores
    probabilities = np.exp(logits - max(logits))
    return 0.9 * probabilities / probabilities.sum() + 0.1 / 8


def average_ranks(values):
    values = np.asarray(values)
    return np.array([
        1 + np.sum(values < value) + (np.sum(values == value) - 1) / 2
        for value in values
    ], dtype=float)


def rank_diagnostic(short, long):
    short, long = np.asarray(short), np.asarray(long)
    counts = {"concordant": 0, "discordant": 0, "tie_in_either": 0}
    for i in range(len(short)):
        for j in range(i + 1, len(short)):
            relation = np.sign(short[i] - short[j]) * np.sign(long[i] - long[j])
            key = "concordant" if relation > 0 else "discordant" if relation < 0 else "tie_in_either"
            counts[key] += 1
    a, b = average_ranks(short), average_ranks(long)
    correlation = None if np.std(a) == 0 or np.std(b) == 0 else float(np.corrcoef(a, b)[0, 1])
    chosen = int(np.argmax(short))
    return {
        **counts,
        "spearman_with_average_ties": correlation,
        "short_argmax": chosen,
        "long_argmax": int(np.argmax(long)),
        "short_argmax_long_score_regret": float(max(long) - long[chosen]),
        "argmax_changed": chosen != int(np.argmax(long)),
    }


def fit_proxy(ref, training, seed, arm):
    wall, cpu = time.perf_counter(), time.process_time()
    if arm == "uniform":
        return {"scores": None, "repeated_scores": [], "probabilities": [1 / 8] * 8,
                "updates": 0, "score_calls": 0, "cpu_seconds": 0.0, "wall_seconds": 0.0}
    steps = 64 if arm == "R64" else 16
    repetitions = 4 if arm == "R16x4" else 1
    fitting = tuple(part[:128] for part in training)
    development = tuple(part[128:] for part in training)
    repeated = []
    for repeat in range(repetitions):
        stream = "meta-0" if repeat == 0 else f"meta-repeat-{repeat}"
        numeric_seed = ref.stream_seed(seed, stream)
        scores = []
        for index, policy in enumerate(ref.POLICIES):
            weights = ref.train(np.zeros(9), fitting, policy, numeric_seed + index, steps=steps)
            scores.append(ref.accuracy(weights, development))
        repeated.append(scores)
    mean = np.mean(repeated, axis=0)
    return {
        "scores": mean.tolist(), "repeated_scores": repeated,
        "probabilities": proposal_probabilities(mean).tolist(),
        "updates": 8 * steps * repetitions, "score_calls": 8 * repetitions,
        "cpu_seconds": time.process_time() - cpu,
        "wall_seconds": time.perf_counter() - wall,
    }


def fit_candidates(ref, training, selection, seed, probabilities):
    wall, cpu = time.perf_counter(), time.process_time()
    start = np.zeros(9)
    baseline = ref.accuracy(start, selection)
    policies = np.random.default_rng(ref.stream_seed(seed, "proposals-0")).choice(
        len(ref.POLICIES), size=3, p=probabilities
    )
    best = None
    selected = start
    chosen = None
    attempts = []
    for number, index in enumerate(policies):
        candidate = ref.train(start, training, ref.POLICIES[index],
                              ref.stream_seed(seed, f"train-0-{number}"), steps=64)
        utility = ref.accuracy(candidate, selection)
        attempts.append({"attempt": number, "policy_index": int(index),
                         "B_accuracy": utility, "weights": candidate.tolist(),
                         "model_digest": ref.bind(candidate)})
        if utility > baseline and utility - baseline >= 0.01 and (best is None or utility > best):
            best, selected, chosen = utility, candidate, number
    return {
        "attempts": attempts, "selected_attempt": chosen,
        "selected_weights": selected.tolist(), "selected_model_digest": ref.bind(selected),
        "baseline_B_accuracy": baseline, "updates": 192, "B_queries": 3,
        "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.perf_counter() - wall,
    }


def read_frozen_selection(path, expected_hash):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError("selection changed before final audit")
    value = json.loads(raw)
    if [row["seed"] for row in value["rows"]] != list(SEEDS):
        raise ValueError("complete frozen seed cohort required before final audit")
    for row in value["rows"]:
        if list(row["arms"]) != sorted(ARMS):
            raise ValueError("complete frozen arm cohort required before final audit")
    return value


def run(reference_dir, output):
    outer_wall, outer_cpu = time.perf_counter(), time.process_time()
    ref = reference(reference_dir)
    out = Path(output)
    out.mkdir(parents=True, exist_ok=False)
    plan = {
        "schema": "hepta.flr.horizon_diagnostic.v1", "reference_commit": SOURCE_COMMIT,
        "reference_sha256": SOURCE_HASHES, "seeds": SEEDS, "arms": ARMS,
        "initial_weights": [0.0] * 9, "policy_order": ref.POLICIES,
        "generation": 0, "proxy_fit_rows": 128, "proxy_validation_rows": 128,
        "proxy_steps": {"uniform": 0, "R16": 128, "R64": 512, "R16x4": 512},
        "candidate_steps_per_arm": 192, "candidate_attempts_per_arm": 3,
        "selection_minimum_gain": 0.01, "selection_ties": "first attempted policy",
        "proxy_argmax_ties": "lowest registered policy index",
        "probability_rule": "original uniform prior; 0.9 softmax(log prior + 8 score) + 0.1/8",
        "repeat_seed_labels": ["meta-0", "meta-repeat-1", "meta-repeat-2", "meta-repeat-3"],
        "candidate_rng": "same original proposals-0 and train-0-{attempt} for all arms",
        "A": "original g0-A gaussian 256", "B": "original g0-B gaussian 256",
        "D": "original external-D uniform 256, generated only after all selections freeze",
        "interpretation": "diagnostic reuse of published synthetic seeds; no new confirmation source",
        "budget_scope": "R64/R16x4 equal proxy updates, not equal evaluations or physical resource",
        "energy_joules": None, "provider_charges": None,
    }
    write_new(out / "plan.json", plan)
    raw_inputs, rows, tables = [], [], []
    for seed in SEEDS:
        training = ref.dataset(ref.stream_seed(seed, "g0-A"), 256)
        selection = ref.dataset(ref.stream_seed(seed, "g0-B"), 256)
        raw_inputs.append({"seed": seed, "A": [x.tolist() for x in training],
                           "B": [x.tolist() for x in selection]})
        arms = {}
        for arm in ARMS:
            proxy = fit_proxy(ref, training, seed, arm)
            candidate = fit_candidates(ref, training, selection, seed, proxy["probabilities"])
            arms[arm] = {"proxy": proxy, "candidate": candidate}
        rows.append({"seed": seed, "A_digest": ref.data_pin(training),
                     "B_digest": ref.data_pin(selection), "arms": arms})
        tables.append({"seed": seed,
                       "R16_to_R64": rank_diagnostic(arms["R16"]["proxy"]["scores"], arms["R64"]["proxy"]["scores"]),
                       "R16x4_to_R64": rank_diagnostic(arms["R16x4"]["proxy"]["scores"], arms["R64"]["proxy"]["scores"])})
    write_new(out / "inputs_AB.json", raw_inputs)
    write_new(out / "policy_tables.json", tables)
    frozen = {"plan_digest": digest(plan), "rows": rows}
    selection_path = out / "selection_frozen.json"
    write_new(selection_path, frozen)
    frozen_hash = hashlib.sha256(selection_path.read_bytes()).hexdigest()
    # All four arms and three seeds must be frozen before any final D sample is generated.
    reopened = read_frozen_selection(selection_path, frozen_hash)
    finals, audit_inputs = [], []
    for row in reopened["rows"]:
        audit = ref.dataset(ref.stream_seed(row["seed"], "external-D"), 256, "uniform")
        audit_inputs.append({"seed": row["seed"], "D": [x.tolist() for x in audit]})
        scores = {}
        for arm, values in row["arms"].items():
            candidate = values["candidate"]
            weights = np.asarray(candidate["selected_weights"])
            if ref.bind(weights) != candidate["selected_model_digest"]:
                raise ValueError("frozen model readback mismatch")
            scores[arm] = ref.accuracy(weights, audit)
        finals.append({"seed": row["seed"], "D_digest": ref.data_pin(audit), "accuracy": scores,
                       "R64_minus_R16": scores["R64"] - scores["R16"],
                       "R64_minus_R16x4": scores["R64"] - scores["R16x4"]})
    write_new(out / "inputs_D.json", audit_inputs)
    report = {
        "schema": plan["schema"], "plan_digest": digest(plan), "selection_sha256": frozen_hash,
        "reference_sha256": SOURCE_HASHES, "python": platform.python_version(), "numpy": np.__version__,
        "platform": platform.platform(), "initial_parent": "original zero-weight generation-0 state",
        "policy_rank_diagnostics": tables, "final_D": finals,
        "R64_minus_R16_descriptive_mean": float(np.mean([x["R64_minus_R16"] for x in finals])),
        "R64_minus_R16x4_descriptive_mean": float(np.mean([x["R64_minus_R16x4"] for x in finals])),
        "proxy_updates_per_seed": plan["proxy_steps"], "candidate_updates_per_arm_seed": 192,
        "proxy_score_calls_per_seed": {"uniform": 0, "R16": 8, "R64": 8, "R16x4": 32},
        "B_queries_per_arm_seed": 3, "unique_real_task_families": 0,
        "metered_body_cpu_seconds": time.process_time() - outer_cpu,
        "metered_body_wall_seconds": time.perf_counter() - outer_wall,
        "meter_scope": "body includes reference import and file I/O before final publication; bootstrap/import/startup separately measured",
        "energy_joules": None, "provider_charges": None,
        "rsi_success_claim": False, "production_adoption": False,
    }
    write_new(out / "report.json", report)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.reference_dir, args.output)
