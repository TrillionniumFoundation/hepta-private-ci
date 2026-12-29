"""Freeze actor evaluation first; use finite DP only for subsequent scoring."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np
from scipy.optimize import brentq, minimize

from .policy_residual import PolicyBatch, feasible, quantize, symmetric_gradient, symmetric_policy
from .train import contexts, features, forward


def refine(profile, q, trigger):
    model = PolicyBatch([profile]); before = model.evaluate(q[None])
    if before["observed_root_budgeted_gap"][0] <= trigger:
        return q.copy(), {"triggered": False}
    def fun(uv):
        r = model.evaluate(symmetric_policy(uv)[None], check_feasible=False)
        return -r["value"][0], -symmetric_gradient(r["gradient"])[0]
    solution = minimize(fun, [q[0, 0], q[1, 0]], jac=True, method="SLSQP", bounds=[(0, .25), (0, 1)],
        constraints={"type": "ineq", "fun": lambda uv: 1-4*uv[0]-uv[1], "jac": lambda uv: np.array([-4., -1.])},
        options={"maxiter": 40, "ftol": 1e-12})
    u = float(np.clip(solution.x[0], 0, .25)); v = float(np.clip(solution.x[1], 0, 1-4*u))
    candidate = symmetric_policy(np.array([u, v])); result = model.evaluate(candidate[None])
    return candidate, {"triggered": True, "optimizer_success": bool(solution.success),
        "iterations": int(solution.nit), "function_calls": int(solution.nfev), "message": str(solution.message),
        "observed_gap": float(result["observed_root_budgeted_gap"][0]),
        "target_passed": bool(result["observed_root_budgeted_gap"][0] <= 1e-5)}


def wait_policy(profile):
    alpha = 51*profile.budget/160; denominator = -np.expm1(-alpha); d = profile.service_cost*profile.budget
    derivative = lambda v: 2*alpha*np.exp(-alpha*v)/denominator*(1+np.expm1(-alpha*v)/denominator)-d
    v = 0 if derivative(0) <= 0 else (1 if derivative(1) >= 0 else brentq(derivative, 0, 1))
    return symmetric_policy(np.array([0., v]))


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--training-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True); args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=False); source = Path(__file__).parent
    protocol = json.loads((source/"PRE_RUN_PROTOCOL.json").read_text()); training_path = args.training_dir/"TRAINING.json"
    freeze_path = source/"SOURCE_FREEZE.json"; freeze = json.loads(freeze_path.read_text())
    for name, record in freeze["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest() == record["sha256"]
    training = json.loads(training_path.read_text()); assert training["all_passed"]
    profiles = contexts(protocol["heldout_cartesian"])
    known = protocol["known_regression"]; profiles.append(replace(profiles[0], **{k:v for k,v in known.items() if k != "previously_observed"}))
    model = PolicyBatch(profiles); inputs = features(profiles); n = len(profiles); n_seed = len(protocol["seeds"])
    started = time.perf_counter(); arrays = {"contexts": np.array([[p.budget,p.deadline_probability,p.service_cost] for p in profiles])}
    report = {"schema": "hepta.residual-controller-heldout.v1", "execution_complete": False,
        "training_sha256": hashlib.sha256(training_path.read_bytes()).hexdigest(), "heldout_contexts": n-1,
        "known_regression_index": n-1, "seeds": [], "numerical_scope": "Observed F64 dual gaps, not interval certificates"}
    try:
        for label in ("initial", "raw", "refined"):
            arrays[label+"_q"] = np.empty((n_seed,n,5,4))
            for metric in ("value", "gap", "observed_root_budgeted_gap", "root_value_budget"):
                arrays[label+"_"+metric] = np.empty((n_seed,n))
        weight_freeze = {}
        for s, seed in enumerate(protocol["seeds"]):
            row = training["seeds"][s]; assert row["seed"] == seed
            weight_path = args.training_dir/row["weight_file"]
            assert hashlib.sha256(weight_path.read_bytes()).hexdigest() == row["weight_sha256"]
            weight_freeze[str(seed)] = row["weight_sha256"]
            initial = {k:v for k,v in np.load(args.training_dir/f"initial_{seed}.npz", allow_pickle=False).items()}
            final = {k:v for k,v in np.load(weight_path, allow_pickle=False).items()}
            initial_q = forward(initial, inputs)[0]; raw_q = forward(final, inputs)[0]
            refined, statuses = zip(*(refine(p,q,protocol["refinement"]["trigger_observed_gap"]) for p,q in zip(profiles,raw_q)))
            for label, q in (("initial",initial_q),("raw",raw_q),("refined",np.array(refined))):
                assert feasible(q); arrays[label+"_q"][s] = q; result = model.evaluate(q)
                for metric in ("value", "gap", "observed_root_budgeted_gap", "root_value_budget"):
                    arrays[label+"_"+metric][s] = result[metric]
            raw_gap = arrays["raw_observed_root_budgeted_gap"][s,:-1]
            report["seeds"].append({"seed":seed, "weight_sha256":row["weight_sha256"],
                "raw_primary_gate_passed":bool(raw_gap.max() <= .005), "raw_max_gap":float(raw_gap.max()),
                "raw_mean_gap":float(raw_gap.mean()), "raw_failed_contexts":np.flatnonzero(raw_gap > .005).tolist(),
                "refinement":list(statuses), "refinement_target_failures":sum(r["triggered"] and not r["target_passed"] for r in statuses[:-1])})
        arrays["wait_q"] = np.array([wait_policy(p) for p in profiles]); arrays["wait_value"] = model.evaluate(arrays["wait_q"])["value"]
        actor_path = args.output_dir/"ACTOR_EVALUATION.npz"; np.savez_compressed(actor_path, **arrays)
        report["actor_and_refinement_seconds"] = time.perf_counter()-started
        seal = {"schema":"hepta.actor-before-oracle-seal.v1", "oracle_calls_so_far":0, "weight_sha256":weight_freeze,
                "actor_evaluation_sha256":hashlib.sha256(actor_path.read_bytes()).hexdigest(), "seed_results":report["seeds"]}
        (args.output_dir/"ACTOR_BEFORE_ORACLE.json").write_text(json.dumps(seal,indent=2,allow_nan=False)+"\n")
        # Only now import and call the exhaustive oracle. No parameter updates follow.
        from ..finite_ndu_hcsn_bridge_20261229.finite_control import solve, evaluate_policy
        oracle_started = time.perf_counter()
        units_list = protocol["oracle_units"]; shape = (n_seed,n,len(units_list),2)
        arrays["integer_value"] = np.empty(shape); arrays["integer_gap"] = np.empty(shape)
        arrays["integer_q"] = np.empty(shape+(5,4)); arrays["oracle_value"] = np.empty((n,len(units_list)))
        arrays["oracle_early"] = np.empty((n,len(units_list),4),dtype=int)
        arrays["oracle_final"] = np.empty((n,len(units_list),4,4),dtype=int); replay_error = 0.
        for i, profile in enumerate(profiles):
            for k, units in enumerate(units_list):
                p = replace(profile, units=units); optimum = solve(p); arrays["oracle_value"][i,k] = optimum["value"]
                arrays["oracle_early"][i,k] = optimum["early_counts"]; arrays["oracle_final"][i,k] = optimum["late_final_counts"]
                for s in range(n_seed):
                    for a, label in enumerate(("raw","refined")):
                        q, early, final = quantize(arrays[label+"_q"][s,i],units)
                        result = PolicyBatch([p]).evaluate(q[None]); replay = evaluate_policy(p,early,final)
                        replay_error = max(replay_error,abs(result["value"][0]-replay["value"]))
                        arrays["integer_q"][s,i,k,a] = q; arrays["integer_value"][s,i,k,a] = result["value"][0]
                        arrays["integer_gap"][s,i,k,a] = result["observed_root_budgeted_gap"][0]
            print(json.dumps({"scored_contexts":i+1,"total_contexts":n}),flush=True)
        arrays["integer_regret"] = arrays["oracle_value"][None,:,:,None]-arrays["integer_value"]
        regret = arrays["integer_regret"]; assert regret.min() >= -3e-11
        assert np.max(regret-arrays["integer_gap"]) <= 3e-11 and replay_error < 2e-12
        report.update({"execution_complete":True,"oracle_calls":n*len(units_list),
            "all_raw_primary_gates_passed":all(r["raw_primary_gate_passed"] for r in report["seeds"]),
            "all_triggered_refinement_targets_passed":all(r["refinement_target_failures"] == 0 for r in report["seeds"]),
            "fixed_integer_policy_replay_error":replay_error,
            "oracle_scoring_seconds":time.perf_counter()-oracle_started,
            "heldout_integer_regret_mean_by_K_and_method":regret[:,:-1].mean(axis=(0,1)).tolist(),
            "heldout_integer_regret_max_by_K_and_method":regret[:,:-1].max(axis=(0,1)).tolist(),
            "heldout_integer_gap_mean_by_K_and_method":arrays["integer_gap"][:,:-1].mean(axis=(0,1)).tolist(),
            "array_axes":"integer arrays: seed,context,K(12,24),method(raw,refined); last context is known regression"})
        np.savez_compressed(args.output_dir/"SCORED_POLICIES.npz", **arrays)
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"ASSESSMENT.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k != "seeds"}),flush=True)


if __name__ == "__main__":
    main()
