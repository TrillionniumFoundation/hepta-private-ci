"""Frozen synthetic IPS-versus-ridge diagnostic; execute only after protocol review.

No experiment runs on import. This is not a real-task evaluation, an equal-compute
comparison, native seven-cell adoption, or evidence of RSI. Query oracle values
are report-only and are generated after both trained policies are frozen.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import time

import numpy as np

from decision_credit import FrozenActor, LoggedBandit, evaluate_pair, fit_ips, probabilities


PROTOCOL = {
    "version": "decision-objective-v1",
    "seeds": [101, 211, 307, 401, 503, 601, 701, 809, 907, 1009, 1103, 1201],
    "regimes": ["linear_gap", "xor_gap", "unobserved_gap"],
    "rows": {"train": 1024, "eval": 8192, "query": 4096},
    "split_ids": {"train": 0, "eval": 1, "query": 2},
    "seed_sequence": "SeedSequence([seed, regime_index, split_id])",
    "latent": {"dimensions": 6, "distribution": "independent Uniform[-1,1]"},
    "features": {
        "dimensions": 6,
        "ordinary": "intercept + latent[:, :5]",
        "unobserved_gap": "intercept + latent[:, 1:6]; latent[:, 0] hidden",
    },
    "common": "0.5 + 0.1*sin(pi*latent[:, 2])",
    "gap": {
        "linear_gap": "0.3*tanh(2*latent[:, 0] + latent[:, 1])",
        "xor_gap": "0.3*sign(latent[:, 0]*latent[:, 1])",
        "unobserved_gap": "0.3*sign(latent[:, 0])",
    },
    "raw_outcome_means": "[common-gap, common+gap]",
    "actions": 2,
    "behavior": [0.5, 0.5],
    "propensity_floor": 0.5,
    "action_1_cost": 0.03,
    "reward": "(Bernoulli(chosen_action_mean) - 0.03*action + 0.03)/1.03",
    "reward_bounds": [0.0, 1.0],
    "actor": {"steps": 200, "learning_rate": 0.05, "l2": 0.001},
    "ridge": {"lambda": 0.1, "policy_scale": 20.0, "penalize_intercept": True},
    "baseline": "uniform stochastic policy",
    "evaluation": {
        "alpha": 0.05, "comparisons": 72, "minimum_gain": 0.0,
        "assumption": "iid_frozen", "fixed_cost_delta": 0.0,
    },
    "formal_comparisons": "36 cases times 2 trained policies versus uniform",
    "query": "analytic expected utility only; no training, selection or adoption",
    "ips_greater_than_ridge_count": "descriptive query normalized expected utility",
    "adaptive_holdout_reuse": False,
    "full_compute_cost_in_utility": False,
    "equal_compute_comparison": False,
    "real_task": False,
    "rsi": False,
    "production_adoption": False,
    "decision_credit_sha256": "ebc40b0d0ca877f0b23fb22261c84752707f153eb3fdc31c91f6d05d03eda944",
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest_arrays(arrays, metadata):
    """Hash names, dtypes, shapes, bytes, and metadata with length framing."""
    digest = hashlib.sha256()
    parts = [canonical(metadata)]
    for name, values in arrays.items():
        values = np.ascontiguousarray(values)
        parts.extend((canonical([name, values.dtype.str, list(values.shape)]), values.tobytes()))
    for part in parts:
        digest.update(len(part).to_bytes(8, "big"))
        digest.update(part)
    return digest.hexdigest()


def context(seed, regime_index, split):
    rng = np.random.default_rng(np.random.SeedSequence(
        [seed, regime_index, PROTOCOL["split_ids"][split]]))
    latent = rng.uniform(-1.0, 1.0, (PROTOCOL["rows"][split], 6))
    regime = PROTOCOL["regimes"][regime_index]
    common = 0.5 + 0.1 * np.sin(np.pi * latent[:, 2])
    if regime == "linear_gap":
        gap = 0.3 * np.tanh(2 * latent[:, 0] + latent[:, 1])
    elif regime == "xor_gap":
        gap = 0.3 * np.sign(latent[:, 0] * latent[:, 1])
    else:
        gap = 0.3 * np.sign(latent[:, 0])
    observed = latent[:, 1:6] if regime == "unobserved_gap" else latent[:, :5]
    x = np.column_stack((np.ones(len(latent)), observed))
    ids = tuple(f"{regime}:{seed}:{split}:{i}" for i in range(len(x)))
    return rng, x, common, gap, ids


def logged_split(seed, regime_index, split):
    rng, x, common, gap, ids = context(seed, regime_index, split)
    actions = rng.integers(0, 2, len(x))
    # Only the selected action's Bernoulli outcome is ever sampled.
    chosen_mean = common + (2 * actions - 1) * gap
    outcome = rng.binomial(1, chosen_mean)
    cost = PROTOCOL["action_1_cost"]
    reward = (outcome - cost * actions + cost) / (1.0 + cost)
    behavior = np.tile(PROTOCOL["behavior"], (len(x), 1))
    return LoggedBandit(x, actions, reward, behavior, behavior > 0, ids,
                       reward_bounds=tuple(PROTOCOL["reward_bounds"]),
                       propensity_floor=PROTOCOL["propensity_floor"])


def logged_digest(batch):
    return digest_arrays({name: getattr(batch, name) for name in
                          ("x", "actions", "rewards", "behavior", "support")},
                         {"row_ids": batch.row_ids, "reward_bounds": batch.reward_bounds,
                          "propensity_floor": batch.propensity_floor})


def fit_ridge(batch):
    """Per-action ridge uses only rows where that action was observed."""
    coefficients = np.empty((batch.x.shape[1], batch.behavior.shape[1]))
    for action in range(batch.behavior.shape[1]):
        mask = batch.actions == action
        if not mask.any():
            raise ValueError("ridge has no observed reward for an action")
        x, reward = batch.x[mask], batch.rewards[mask]
        coefficients[:, action] = np.linalg.solve(
            x.T @ x + PROTOCOL["ridge"]["lambda"] * np.eye(x.shape[1]), x.T @ reward)
    return FrozenActor(PROTOCOL["ridge"]["policy_scale"] * coefficients, batch.row_ids)


def clock():
    return time.perf_counter(), time.process_time()


def elapsed(start):
    return {"wall_seconds": time.perf_counter() - start[0],
            "cpu_seconds": time.process_time() - start[1]}


def query_report(actor, x, raw_means):
    pi = probabilities(actor, x)
    net_means = raw_means - PROTOCOL["action_1_cost"] * np.arange(2)[None, :]
    normalized = (net_means + PROTOCOL["action_1_cost"]) / (1 + PROTOCOL["action_1_cost"])
    return {
        "expected_success": float(np.mean(np.sum(pi * raw_means, axis=1))),
        "expected_net_reward": float(np.mean(np.sum(pi * net_means, axis=1))),
        "expected_normalized_reward": float(np.mean(np.sum(pi * normalized, axis=1))),
        "action_1_probability": float(np.mean(pi[:, 1])),
    }


def run_case(seed, regime_index, protocol_sha256):
    total_start = clock()
    train = logged_split(seed, regime_index, "train")
    baseline = FrozenActor(np.zeros((PROTOCOL["features"]["dimensions"], 2)))
    timings = {}
    start = clock()
    ips_actor = fit_ips(train, baseline, **PROTOCOL["actor"])
    timings["ips_fit"] = elapsed(start)
    start = clock()
    ridge_actor = fit_ridge(train)
    timings["ridge_fit"] = elapsed(start)
    actors = {"ips": ips_actor, "ridge": ridge_actor, "uniform": baseline}
    # Both candidates are immutable and fully frozen before eval/query generation.
    frozen = {name: {"weights": actor.weights.tolist(),
                     "sha256": digest_arrays({"weights": actor.weights},
                                              {"training_ids": actor.training_ids})}
              for name, actor in actors.items()}
    start = clock()
    evaluation = logged_split(seed, regime_index, "eval")
    bounds = {name: evaluate_pair(evaluation, actors[name], baseline,
                                 **PROTOCOL["evaluation"]) for name in ("ips", "ridge")}
    timings["evaluation"] = elapsed(start)
    start = clock()
    _, query_x, common, gap, query_ids = context(seed, regime_index, "query")
    raw_means = np.column_stack((common - gap, common + gap))
    oracle = {name: query_report(actor, query_x, raw_means) for name, actor in actors.items()}
    timings["query_report"] = elapsed(start)
    data_hashes = {"train": logged_digest(train), "eval": logged_digest(evaluation),
                   "query": digest_arrays({"x": query_x, "raw_means": raw_means},
                                          {"row_ids": query_ids, "report_only": True})}
    timings["total"] = elapsed(total_start)
    return {
        "regime": PROTOCOL["regimes"][regime_index], "seed": seed,
        "parameters": {"protocol_sha256": protocol_sha256, "regime_index": regime_index,
                       "rows": PROTOCOL["rows"], "actor": PROTOCOL["actor"],
                       "ridge": PROTOCOL["ridge"], "evaluation": PROTOCOL["evaluation"]},
        "data_sha256": data_hashes, "frozen_policies": frozen,
        "frozen_before_eval_and_query_generation": True,
        "paired_ips_vs_uniform": bounds, "query_analytic_report_only": oracle,
        "timings": timings, "production_adoption": False,
    }


def summarize(cases):
    result = {}
    for regime in PROTOCOL["regimes"]:
        group = [case for case in cases if case["regime"] == regime]
        mean_query = {name: {metric: float(np.mean([
            case["query_analytic_report_only"][name][metric] for case in group]))
            for metric in group[0]["query_analytic_report_only"][name]}
            for name in ("ips", "ridge", "uniform")}
        result[regime] = {
            "cases": len(group), "mean_query_analytic_report_only": mean_query,
            "mean_paired_ips_gain_vs_uniform": {name: float(np.mean([
                case["paired_ips_vs_uniform"][name]["mean_gain"] for case in group]))
                for name in ("ips", "ridge")},
            "positive_lcb_count": {name: sum(
                case["paired_ips_vs_uniform"][name]["lower_bound"] > 0 for case in group)
                for name in ("ips", "ridge")},
            "ips_query_greater_than_ridge_count": sum(
                case["query_analytic_report_only"]["ips"]["expected_normalized_reward"] >
                case["query_analytic_report_only"]["ridge"]["expected_normalized_reward"]
                for case in group),
            "mean_timing_seconds": {phase: {kind: float(np.mean([
                case["timings"][phase][kind] for case in group]))
                for kind in ("wall_seconds", "cpu_seconds")}
                for phase in group[0]["timings"]},
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("decision_objective_results.json"))
    args = parser.parse_args()
    started = datetime.now(timezone.utc).isoformat()
    total_start = clock()
    directory = Path(__file__).resolve().parent
    sources = {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
               for name in ("decision_credit.py", "decision_experiment.py")}
    if sources["decision_credit.py"] != PROTOCOL["decision_credit_sha256"]:
        raise ValueError("decision_credit.py differs from the frozen reviewed module")
    if 2 * len(PROTOCOL["seeds"]) * len(PROTOCOL["regimes"]) != PROTOCOL["evaluation"]["comparisons"]:
        raise ValueError("formal comparison count differs from the frozen protocol")
    protocol_sha256 = hashlib.sha256(canonical(PROTOCOL)).hexdigest()
    cases = [run_case(seed, regime_index, protocol_sha256)
             for regime_index in range(len(PROTOCOL["regimes"])) for seed in PROTOCOL["seeds"]]
    result = {
        "protocol": PROTOCOL, "protocol_sha256": protocol_sha256, "source_sha256": sources,
        "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "platform": platform.platform(), "cpu_count": os.cpu_count(),
                    "thread_environment": {name: os.environ.get(name) for name in
                        ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
        "cases": cases, "summary": summarize(cases), "timings": elapsed(total_start),
        "timing_limits": "In-process only; excludes environment setup, provider queueing and output write.",
        "bound_assumptions": "Correct behavior; iid simulation rows; fixed n, policies, thresholds and 72 comparisons.",
        "full_compute_cost_in_utility": False, "equal_compute_comparison": False,
        "real_task": False, "rsi": False, "production_adoption": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "cases": len(cases),
                      "protocol_sha256": protocol_sha256, "production_adoption": False}))


if __name__ == "__main__":
    main()
