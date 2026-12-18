#!/usr/bin/env python3
"""Run the frozen six-run experiment, preserving every attempt and seed."""
import hashlib
import json
import platform
from pathlib import Path
import resource
import time
import traceback

import numpy as np

import joint_control as jc
from verification import gradient_check, numerical_checks

ROOT = Path(__file__).resolve().parent
PIN = "bf7a290974582542db0c84d52bf174d9142235fc4d4e927ea438b56b03183628"
BASE_CODE_PIN = "0ba27b6dcb1fe5bb9567c36ce8f5c62bd3567084d331b0ae58490391ad45a940"


def main():
    protocol_bytes = (ROOT / "PROTOCOL.json").read_bytes()
    if jc.base.digest(protocol_bytes) != PIN:
        raise ValueError("Protocol changed after freeze")
    protocol = json.loads(protocol_bytes)
    base_bytes = (ROOT.parent / "LEARNING_PROTOCOL.json").read_bytes()
    if jc.base.digest(base_bytes) != protocol["base_protocol_sha256"] or jc.base.digest(Path(jc.base.__file__).read_bytes()) != BASE_CODE_PIN:
        raise ValueError("Inherited environment source or protocol changed")
    p = json.loads(base_bytes)
    p["contexts"].update(protocol["contexts"])
    path = ROOT / "RESULTS.json"
    archive = json.loads(path.read_text()) if path.exists() else {"schema": "hepta.research.joint-ce-results.v1", "attempts": []}
    files = [ROOT / n for n in ("PROTOCOL.json", "train.py", "joint_control.py", "verification.py")]
    files += [ROOT.parent / "learned_control.py", ROOT.parent / "LEARNING_PROTOCOL.json"]
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    attempt = {"status": "running", "protocol_sha256": PIN,
               "source_sha256": {str(f.relative_to(ROOT.parent)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files},
               "runtime": {"python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(), "system": platform.system()},
               "training": [], "gradient_checks": []}
    archive["attempts"].append(attempt)
    jc.base.persist(path, archive)
    try:
        attempt["numerical_verification"] = numerical_checks()
        cp, cfg = protocol["contexts"], protocol["training"]
        train = jc.attach_preferences(jc.base.environment(p, cp["train_count"], cp["train_seed"]), protocol, p["horizon"])
        check = jc.attach_preferences(jc.base.environment(p, protocol["verification"]["gradient_contexts"], cp["train_seed"]), protocol, p["horizon"])
        attempt["training_context_sha256"] = jc.base.digest(train["context"].tobytes())
        attempt["preference_ranges"] = {"rho": [float(train["rho"].min()), float(train["rho"].max())],
                                        "discount": [float(train["discount"].min()), float(train["discount"].max())]}
        final = []
        for method in cfg["methods"]:
            for index, seed in enumerate(cfg["policy_seeds"]):
                theta = jc.base.initialize(seed, p)
                if method == "exact_risk_adjoint" and index == 0:
                    initial = gradient_check(theta, check, p, protocol, "first_seed_initial")
                    attempt["gradient_checks"].append(initial)
                    if not initial["passed"] or initial["ablation_max_error"] < 1e-5:
                        raise ArithmeticError("Initial gradient or nondegenerate ablation check failed")
                record = {"method": method, "seed": seed, "status": "training", "trace": [],
                          "initial_parameter_sha256": jc.base.digest(theta.tobytes()),
                          "initial_objective": jc.objective(theta, train, p, gradient=False)}
                attempt["training"].append(record)
                wall, cpu = time.perf_counter(), time.process_time()
                first, second = np.zeros_like(theta), np.zeros_like(theta)
                for step in range(1, cfg["iterations"] + 1):
                    _, grad = jc.objective(theta, train, p, method)
                    if not np.all(np.isfinite(grad)):
                        raise ArithmeticError("Non-finite gradient")
                    first = cfg["adam_beta1"] * first + (1 - cfg["adam_beta1"]) * grad
                    second = cfg["adam_beta2"] * second + (1 - cfg["adam_beta2"]) * grad * grad
                    theta += cfg["learning_rate"] * (first / (1 - cfg["adam_beta1"] ** step)) / (np.sqrt(second / (1 - cfg["adam_beta2"] ** step)) + cfg["adam_epsilon"])
                    if step % cfg["trace_every"] == 0:
                        record["trace"].append({"step": step, "objective": jc.objective(theta, train, p, gradient=False), "gradient_norm_before_update": float(np.linalg.norm(grad))})
                record.update(status="complete", final_objective=jc.objective(theta, train, p, gradient=False),
                              final_parameters=theta.tolist(), final_parameter_sha256=jc.base.digest(theta.tobytes()),
                              wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
                if method == "exact_risk_adjoint" and index == 0:
                    checked = gradient_check(theta, check, p, protocol, "first_seed_final")
                    attempt["gradient_checks"].append(checked)
                    if not checked["passed"]:
                        raise ArithmeticError("Final gradient check failed")
                final.append((method, seed, theta.copy()))
                jc.base.persist(path, archive)
                print(json.dumps({"method": method, "seed": seed, "objective": record["final_objective"], "wall_seconds": record["wall_seconds"]}), flush=True)
        attempt["heldout_started_after_completed_runs"] = len(final)
        heldout = jc.attach_preferences(jc.base.environment(p, cp["heldout_count"], cp["heldout_seed"]), protocol, p["horizon"])
        attempt["heldout_context_sha256"] = jc.base.digest(heldout["context"].tobytes())
        attempt["evaluation"] = {}
        for name, env in (("train", train), ("heldout", heldout)):
            policies = jc.baselines(env, p)
            oracle = jc.evaluate(policies["exact_recursive_bellman"], env)[0][:, -1, p["initial_state"]]
            for method, seed, theta in final:
                pi, _ = jc.base.forward(theta, env, p)
                policies[f"{method}_seed{seed}_stochastic"] = pi
                policies[f"{method}_seed{seed}_greedy"] = jc.base.one_hot(pi.argmax(-1))
            attempt["evaluation"][name] = {label: jc.measure(pi, env, p, oracle) for label, pi in policies.items()}
        test = attempt["evaluation"]["heldout"]
        learned = np.array([test[f"exact_risk_adjoint_seed{seed}_greedy"]["per_context"]["recursive_utility"] for seed in cfg["policy_seeds"]])
        difference = learned.mean(0) - np.array(test["myopic_same_current_preferences"]["per_context"]["recursive_utility"])
        rng = np.random.default_rng(protocol["evaluation"]["bootstrap_seed"])
        samples = difference[rng.integers(len(difference), size=(protocol["evaluation"]["bootstrap_replicates"], len(difference)))].mean(-1)
        attempt["comparison"] = {"mean_greedy_minus_myopic": float(difference.mean()),
                                 "paired_context_bootstrap_95_interval": np.quantile(samples, [.025, .975]).tolist(),
                                 "fraction_contexts_mean_greedy_worse": float(np.mean(difference < 0)),
                                 "per_seed_mean": learned.mean(-1).tolist(), "per_context_difference": difference.tolist()}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], attempt["error"] = "failed", traceback.format_exc()
    finally:
        attempt.update(wall_seconds=time.perf_counter() - start_wall, cpu_seconds=time.process_time() - start_cpu,
                       process_ru_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       ru_maxrss_unit="bytes" if platform.system() == "Darwin" else "KiB")
        jc.base.persist(path, archive)
    print(json.dumps({"status": attempt["status"], "wall_seconds": attempt["wall_seconds"], "comparison": attempt.get("comparison"), "error": attempt.get("error")}), flush=True)
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
