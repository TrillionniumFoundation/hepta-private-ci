"""R2 fixed-representation ridge ablation; run only after protocol review.

No scientific work runs on import. All policies fit the same chosen rewards
with the pinned R1 ridge helper. Representations are fixed functions of the six
observed input columns. Analytic query values are generated only after every
policy is frozen, and are report-only. This is a synthetic hand-designed prior
control, not automatic stem discovery, real-task closure, or native adoption.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform

import numpy as np

import decision_credit as dc
import decision_experiment as r1


PROTOCOL = {
    "version": "stem-representation-ablation-v2",
    "seeds": [1301, 1409, 1511, 1601, 1709, 1801, 1907, 2003, 2111, 2203, 2309, 2411],
    "regimes": ["linear_gap", "xor_gap", "unobserved_gap"],
    "rows": {"train": 1024, "eval": 8192, "query": 4096},
    "split_ids": {"train": 0, "eval": 1, "query": 2},
    "seed_sequence": "SeedSequence([seed, regime_index, split_id])",
    "latent": {"dimensions": 6, "distribution": "independent Uniform[-1,1]"},
    "observed_features": {
        "dimensions": 6, "ordinary": "intercept + latent[:, :5]",
        "unobserved_gap": "intercept + latent[:, 1:6]; latent[:, 0] hidden",
    },
    "common": "0.5 + 0.1*sin(pi*latent[:, 2])",
    "gap": {
        "linear_gap": "0.3*tanh(2*latent[:, 0] + latent[:, 1])",
        "xor_gap": "0.3*sign(latent[:, 0]*latent[:, 1])",
        "unobserved_gap": "0.3*sign(latent[:, 0])",
    },
    "raw_outcome_means": "[common-gap, common+gap]",
    "actions": 2, "behavior": [0.5, 0.5], "propensity_floor": 0.5,
    "action_1_cost": 0.03,
    "reward": "(Bernoulli(chosen_action_mean) - 0.03*action + 0.03)/1.03",
    "reward_bounds": [0.0, 1.0],
    "ridge": {"lambda": 0.1, "policy_scale": 20.0, "penalize_intercept": True},
    "representations": {
        "raw": [0, 1, 2, 3, 4, 5],
        "interaction": [0, 1, 2, 3, 4, 6],
        "sham": [0, 1, 2, 3, 4, 7],
    },
    "bank": {
        "observed_x6": "[1,z0,z1,z2,z3,z4]; z denotes observed features only",
        "columns": ["1", "z0", "z1", "z2", "z3", "z4", "z0*z1", "z2*z3"],
        "dimensions": 8, "active_features_per_policy": 6,
        "fitted_coefficients_per_policy": 12, "stored_coefficients_per_policy": 16,
        "fixed_zero_coefficients_per_policy": 4,
        "dtype": "float64", "extra_scalar_multiplications_per_row": 2,
        "extra_feature_payload_bytes_per_row": 16,
        "dense_inference_feature_width": 8,
        "extra_information_beyond_observed_x": False,
    },
    "baseline": "uniform stochastic policy with zero 8x2 weights",
    "formal_comparisons": [
        {"name": "raw_vs_uniform", "candidate": "raw", "baseline": "uniform"},
        {"name": "interaction_vs_raw", "candidate": "interaction", "baseline": "raw"},
        {"name": "sham_vs_raw", "candidate": "sham", "baseline": "raw"},
    ],
    "evaluation": {
        "alpha": 0.05, "comparisons": 108, "minimum_gain": 0.0,
        "assumption": "iid_frozen", "fixed_cost_delta": 0.0,
    },
    "query": "analytic expected utility only; no training, selection, or adoption",
    "shared_training_observations": True,
    "all_policies_frozen_before_eval_and_query_generation": True,
    "adaptive_holdout_reuse": False, "automatic_representation_discovery": False,
    "equal_fitted_coefficient_count": True, "equal_nominal_fit_shapes": True,
    "equal_measured_compute": False, "full_compute_cost_in_utility": False,
    "real_task": False, "rsi": False, "production_adoption": False,
    "r1_protocol_sha256": "59a36559d91b3153dd851da7f92d60bf435a8eb54c09db9f9820d80a30bf0205",
    "source_pins": {
        "decision_credit.py": "ebc40b0d0ca877f0b23fb22261c84752707f153eb3fdc31c91f6d05d03eda944",
        "decision_experiment.py": "7919948a7b8b181107b2ce694301b794c20fe745ae1c311769607db16d68bb87",
    },
}


def source_hashes():
    paths = {"decision_credit.py": Path(dc.__file__), "decision_experiment.py": Path(r1.__file__),
             "stem_experiment.py": Path(__file__)}
    return {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in paths.items()}


def verify_contracts(sources):
    for name, expected in PROTOCOL["source_pins"].items():
        if sources[name] != expected:
            raise ValueError(f"{name} differs from the frozen R1 source")
    if hashlib.sha256(r1.canonical(r1.PROTOCOL)).hexdigest() != PROTOCOL["r1_protocol_sha256"]:
        raise ValueError("R1 protocol differs from the frozen dependency")
    for name in ("regimes", "rows", "split_ids", "seed_sequence", "latent", "common", "gap",
                 "raw_outcome_means", "actions", "behavior", "propensity_floor", "action_1_cost",
                 "reward", "reward_bounds", "ridge"):
        if PROTOCOL[name] != r1.PROTOCOL[name]:
            raise ValueError(f"R1 simulation/ridge contract drift: {name}")
    if PROTOCOL["observed_features"] != r1.PROTOCOL["features"]:
        raise ValueError("R1 observed feature contract drift")
    seeds = PROTOCOL["seeds"]
    if len(seeds) != 12 or len(set(seeds)) != 12 or set(seeds) & set(r1.PROTOCOL["seeds"]):
        raise ValueError("R2 needs twelve distinct seeds disjoint from R1")
    comparisons = len(seeds) * len(PROTOCOL["regimes"]) * len(PROTOCOL["formal_comparisons"])
    if comparisons != 108 or comparisons != PROTOCOL["evaluation"]["comparisons"]:
        raise ValueError("formal family differs from the 108 frozen comparisons")
    for active in PROTOCOL["representations"].values():
        if len(active) != 6 or len(set(active)) != 6 or min(active) < 0 or max(active) >= 8:
            raise ValueError("each representation requires six distinct bank columns")


def observed_bank(x):
    """Only observed x enters this map, including in the unobserved regime."""
    if x.ndim != 2 or x.shape[1] != 6:
        raise ValueError("representation requires the six observed columns")
    return np.column_stack((x, x[:, 1] * x[:, 2], x[:, 3] * x[:, 4]))


def with_features(batch, x):
    return dc.LoggedBandit(x, batch.actions, batch.rewards, batch.behavior, batch.support,
                          batch.row_ids, reward_bounds=batch.reward_bounds,
                          propensity_floor=batch.propensity_floor)


def freeze_record(actor):
    return {"weights": actor.weights.tolist(), "sha256": r1.digest_arrays(
        {"weights": actor.weights}, {"training_ids": actor.training_ids})}


def feature_accounting(x, bank):
    return {"rows": len(x), "raw_feature_shape": list(x.shape), "bank_shape": list(bank.shape),
            "raw_feature_payload_bytes": int(x.nbytes), "bank_payload_bytes": int(bank.nbytes),
            "extra_bank_payload_bytes": int(bank.nbytes - x.nbytes),
            "bank_extra_scalar_multiplications": 2 * len(x),
            "scope": "Array payload only; excludes labels, copies, temporaries, and allocator/peak memory."}


def run_case(seed, regime_index, protocol_sha256):
    total_start = r1.clock()
    train = r1.logged_split(seed, regime_index, "train")
    timings = {"train_log_generation": r1.elapsed(total_start)}
    start = r1.clock()
    train_bank = observed_bank(train.x)
    timings["train_bank"] = r1.elapsed(start)
    actors = {"uniform": dc.FrozenActor(np.zeros((8, 2)))}
    fit_accounting = {}
    for name, active in PROTOCOL["representations"].items():
        start = r1.clock()
        training_view = with_features(train, train_bank[:, active])
        fitted = r1.fit_ridge(training_view)
        padded = np.zeros((8, 2))
        padded[active, :] = fitted.weights
        actors[name] = dc.FrozenActor(padded, fitted.training_ids)
        timings[f"fit_{name}"] = r1.elapsed(start)
        inactive = [column for column in range(8) if column not in active]
        if fitted.weights.shape != (6, 2) or np.any(actors[name].weights[inactive] != 0):
            raise ValueError("active coefficient shape or zero padding changed")
        fit_accounting[name] = {
            "active_columns": active, "fitted_coefficient_shape": list(fitted.weights.shape),
            "fitted_coefficient_count": int(fitted.weights.size),
            "stored_coefficient_shape": list(actors[name].weights.shape),
            "stored_coefficient_count": int(actors[name].weights.size),
            "stored_coefficient_payload_bytes": int(actors[name].weights.nbytes),
            "fixed_zero_rows": inactive, "active_training_feature_bytes": int(training_view.x.nbytes),
        }
    # No eval/query stream is created until all three padded policies are frozen.
    frozen = {name: freeze_record(actor) for name, actor in actors.items()}
    start = r1.clock()
    evaluation_raw = r1.logged_split(seed, regime_index, "eval")
    timings["eval_log_generation"] = r1.elapsed(start)
    start = r1.clock()
    evaluation_bank = observed_bank(evaluation_raw.x)
    timings["eval_bank"] = r1.elapsed(start)
    start = r1.clock()
    evaluation = with_features(evaluation_raw, evaluation_bank)
    del evaluation_bank
    timings["eval_bank_log_copy"] = r1.elapsed(start)
    start = r1.clock()
    bounds = {comparison["name"]: dc.evaluate_pair(
        evaluation, actors[comparison["candidate"]], actors[comparison["baseline"]],
        **PROTOCOL["evaluation"]) for comparison in PROTOCOL["formal_comparisons"]}
    timings["formal_evaluation"] = r1.elapsed(start)
    start = r1.clock()
    _, query_x, common, gap, query_ids = r1.context(seed, regime_index, "query")
    timings["query_context_generation"] = r1.elapsed(start)
    start = r1.clock()
    query_bank = observed_bank(query_x)
    timings["query_bank"] = r1.elapsed(start)
    start = r1.clock()
    raw_means = np.column_stack((common - gap, common + gap))
    query = {name: r1.query_report(actor, query_bank, raw_means) for name, actor in actors.items()}
    timings["query_report_only"] = r1.elapsed(start)
    if frozen != {name: freeze_record(actor) for name, actor in actors.items()}:
        raise ValueError("a frozen policy changed during evaluation/query")
    hashes = {"train_raw": r1.logged_digest(train), "eval_raw": r1.logged_digest(evaluation_raw),
              "eval_shared_bank": r1.logged_digest(evaluation),
              "train_bank": r1.digest_arrays({"bank": train_bank}, {"row_ids": train.row_ids}),
              "query_report_only": r1.digest_arrays(
                  {"observed_x": query_x, "bank": query_bank, "raw_means": raw_means},
                  {"row_ids": query_ids, "report_only": True})}
    timings["total"] = r1.elapsed(total_start)
    return {
        "regime": PROTOCOL["regimes"][regime_index], "seed": seed,
        "parameters": {"protocol_sha256": protocol_sha256, "regime_index": regime_index},
        "data_sha256": hashes, "frozen_policies": frozen,
        "frozen_before_eval_and_query_generation": True,
        "frozen_policies_unchanged_after_reports": True,
        "formal_paired_ips": bounds, "query_analytic_report_only": query,
        "resource_accounting": {
            "train": feature_accounting(train.x, train_bank),
            "eval": feature_accounting(evaluation_raw.x, evaluation.x),
            "query": feature_accounting(query_x, query_bank), "fit": fit_accounting,
            "training_rows_by_action": np.bincount(train.actions, minlength=2).tolist(),
            "dense_inference_multiplications_per_row_per_policy": 16,
            "raw_six_feature_dense_reference_multiplications_per_row": 12,
        },
        "timings": timings, "production_adoption": False,
    }


def summarize(cases):
    result = {}
    for regime in PROTOCOL["regimes"]:
        group = [case for case in cases if case["regime"] == regime]
        formal_names = [row["name"] for row in PROTOCOL["formal_comparisons"]]
        result[regime] = {
            "cases": len(group),
            "positive_lcb_count": {name: sum(case["formal_paired_ips"][name]["lower_bound"] > 0
                                             for case in group) for name in formal_names},
            "mean_formal_paired_ips_gain": {name: float(np.mean([
                case["formal_paired_ips"][name]["mean_gain"] for case in group])) for name in formal_names},
            "mean_query_analytic_report_only": {name: {metric: float(np.mean([
                case["query_analytic_report_only"][name][metric] for case in group]))
                for metric in group[0]["query_analytic_report_only"][name]}
                for name in ("uniform", "raw", "interaction", "sham")},
            "mean_timing_seconds": {phase: {kind: float(np.mean([
                case["timings"][phase][kind] for case in group])) for kind in ("wall_seconds", "cpu_seconds")}
                for phase in group[0]["timings"]},
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("stem_ablation_results.json"))
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("output already exists; use a fresh result path")
    started = datetime.now(timezone.utc).isoformat()
    total_start = r1.clock()
    sources = source_hashes()
    verify_contracts(sources)
    protocol_sha256 = hashlib.sha256(r1.canonical(PROTOCOL)).hexdigest()
    cases = [run_case(seed, regime_index, protocol_sha256)
             for regime_index in range(len(PROTOCOL["regimes"])) for seed in PROTOCOL["seeds"]]
    if source_hashes() != sources or hashlib.sha256(r1.canonical(PROTOCOL)).hexdigest() != protocol_sha256:
        raise ValueError("source or protocol changed during the run")
    verify_contracts(sources)
    result = {
        "protocol": PROTOCOL, "protocol_sha256": protocol_sha256, "source_sha256": sources,
        "started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
        "runtime": {"python": platform.python_version(), "numpy": np.__version__,
                    "platform": platform.platform(), "cpu_count": os.cpu_count(),
                    "thread_environment": {name: os.environ.get(name) for name in
                        ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
        "cases": cases, "summary": summarize(cases), "timings": r1.elapsed(total_start),
        "timing_limits": "In-process only; excludes setup, provider queueing, and output write. Bank/copy payload is not peak memory.",
        "bound_assumptions": "Correct behavior; iid simulation rows; all policies and thresholds frozen before eval; fixed n and 108 predeclared comparisons.",
        "query_used_for_training_or_selection": False, "full_compute_cost_in_utility": False,
        "equal_measured_compute": False, "automatic_representation_discovery": False,
        "real_task": False, "rsi": False, "production_adoption": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({"output": str(args.output), "cases": len(cases),
                      "protocol_sha256": protocol_sha256, "production_adoption": False}))


if __name__ == "__main__":
    main()
