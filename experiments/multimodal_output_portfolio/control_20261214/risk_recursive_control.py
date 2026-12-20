#!/usr/bin/env python3
"""Exact nonlinear entropic-policy adjoints for a pinned finite environment.

Action lotteries and environment randomness enter the primary risk operator.
This does not differentiate the repository's quantized recursive.rs program.
"""
import json
from pathlib import Path
import platform
import resource
import time
import traceback

import numpy as np

import learned_control as base

ROOT = Path(__file__).resolve().parent
PIN = "cefaba5d58dbb2ad60003e847c90d843dbeec904585e5c73dcf76956e717da74"
MARKER = "<!-- MEASURED_RESULTS -->"


def aggregate(probability, values, eta):
    """CE, value derivative (tilted law), and stable softmax-logit derivative."""
    mean = (probability*values).sum(axis=-1)
    if eta == 0:
        return mean, probability, probability*(values-mean[..., None])
    centered = -eta*(values-mean[..., None])
    increments = np.expm1(centered)
    delta = (probability*increments).sum(axis=-1)
    denominator = 1+delta
    tilted = probability*np.exp(centered)/denominator[..., None]
    local = probability*(delta[..., None]-increments)/(eta*denominator[..., None])
    return mean-np.log1p(delta)/eta, tilted, local


def action_values(previous, env, eta):
    n = len(previous)
    q = np.empty((n, 16, 5)); q[:, :, 0] = env["utility"]-env["emit"]
    if eta == 0:
        continuation = np.einsum("cask,ck->csa", env["kernel"], previous)
        denominator, scaled = np.ones((n, 16, 4)), np.ones_like(previous)
    else:
        anchor = previous.mean(axis=-1, keepdims=True)
        centered = -eta*(previous-anchor)
        delta = np.einsum("cask,ck->csa", env["kernel"], np.expm1(centered))
        denominator, scaled = 1+delta, np.exp(centered)
        continuation = anchor[:, None, :]-np.log1p(delta)/eta
    q[:, :, 1:] = continuation-env["context"][:, None, 8:]
    return q, denominator, scaled


def values(pi, env, eta, mode="full", derivatives=False):
    n, horizon, states, _ = pi.shape
    utility = np.zeros((n, horizon+1, states)); utility[:, 0] = env["utility"]-env["emit"]
    local = np.empty_like(pi) if derivatives else None
    jacobian = np.empty((n, horizon, states, states)) if derivatives else None
    for h in range(horizon):
        q, denominator, scaled = action_values(utility[:, h], env, eta)
        if mode == "full":
            utility[:, h+1], action_tilt, node_gradient = aggregate(pi[:, h], q, eta)
        elif mode == "environment_only":
            utility[:, h+1] = (pi[:, h]*q).sum(-1)
            action_tilt = pi[:, h]
            node_gradient = pi[:, h]*(q-utility[:, h+1, :, None])
        else:
            raise ValueError("unknown risk convention")
        if derivatives:
            local[:, h] = node_gradient
            jacobian[:, h] = np.einsum("csa,cask->csk", action_tilt[:, :, 1:]/denominator, env["kernel"])*scaled[:, None, :]
    return utility, local, jacobian


def objective(theta, env, bp, eta, mode="full", gradient=True):
    pi, hidden = base.forward(theta, env, bp)
    utility, local, jacobian = values(pi, env, eta, mode, gradient)
    result = float(utility[:, -1, bp["initial_state"]].mean())
    if not gradient:
        return result
    n, horizon, states, _ = pi.shape
    adjoint, delta = np.zeros((n, states)), np.zeros_like(pi)
    adjoint[:, bp["initial_state"]] = 1/n
    for h in range(horizon-1, -1, -1):
        delta[:, h] = adjoint[..., None]*local[:, h]
        adjoint = np.einsum("cs,csk->ck", adjoint, jacobian[:, h])
    w1, _, w2, _ = base.unpack(theta, bp)
    dl = delta.reshape(-1, 5); dh = (dl @ w2.T)*(1-hidden*hidden)
    x = env["features"].reshape(-1, w1.shape[0])
    gradient = np.concatenate([(x.T @ dh).ravel(), dh.sum(0), (hidden.T @ dl).ravel(), dl.sum(0)])
    return result, gradient


def full_path_moments(pi, env, eta):
    """Independent linear DP of the exponential cumulative realized return."""
    n, horizon, states, _ = pi.shape
    terminal = np.exp(-eta*(env["utility"]-env["emit"]))
    moments = np.empty((n, horizon+1, states)); moments[:, 0] = terminal
    for h in range(horizon):
        weighted_actions = pi[:, h, :, 1:]*np.exp(eta*env["context"][:, None, 8:])
        transition = np.einsum("csa,cask->csk", weighted_actions, env["kernel"])
        moments[:, h+1] = pi[:, h, :, 0]*terminal + np.einsum("csk,ck->cs", transition, moments[:, h])
    return -np.log(moments)/eta


def check_gradient(theta, env, bp, rp, phase, mode="full"):
    cfg, eta = rp["verification"], rp["profile"]["risk_aversion"]
    rng = np.random.default_rng(cfg["finite_difference_seed"])
    _, gradient = objective(theta, env, bp, eta, mode)
    directions, offset = [], 0
    for block, (shape, count) in enumerate(zip(base.shapes(bp), cfg["coordinate_count_by_block"], strict=True)):
        size = int(np.prod(shape))
        for index in rng.choice(size, count, replace=False)+offset:
            direction = np.zeros_like(theta); direction[index] = 1
            directions.append((f"block{block}:coordinate{index}", direction))
        offset += size
    for index in range(cfg["direction_count"]):
        direction = rng.normal(size=len(theta)); direction /= np.linalg.norm(direction)
        directions.append((f"direction{index}", direction))
    checks, step = [], cfg["central_step"]
    for label, direction in directions:
        numerical = (objective(theta+step*direction, env, bp, eta, mode, False)-objective(theta-step*direction, env, bp, eta, mode, False))/(2*step)
        analytic = float(gradient @ direction); error = abs(analytic-numerical)
        tolerance = cfg["absolute_tolerance"]+cfg["relative_tolerance"]*max(abs(analytic), abs(numerical))
        checks.append({"direction": label, "analytic": analytic, "finite_difference": numerical, "absolute_error": error, "tolerance_ratio": error/tolerance})
    return {"phase": phase, "mode": mode, "passed": all(c["tolerance_ratio"] <= 1 for c in checks), "maximum_absolute_error": max(c["absolute_error"] for c in checks), "checks": checks}


def structural_checks(theta, env, bp, rp):
    cfg, eta = rp["verification"], rp["profile"]["risk_aversion"]
    pi, _ = base.forward(theta, env, bp)
    u = values(pi, env, eta)[0]; external = values(pi, env, eta, "environment_only")[0]
    path_error = float(np.max(np.abs(u-full_path_moments(pi, env, eta))))
    deterministic = base.one_hot(pi.argmax(-1))
    deterministic_error = float(np.max(np.abs(values(deterministic, env, eta)[0]-values(deterministic, env, eta, "environment_only")[0])))
    mean_value, mean_gradient = base.objective(theta, env, bp)
    small_value, small_gradient = objective(theta, env, bp, cfg["mean_limit_eta"])
    _, actual_gradient = objective(theta, env, bp, eta)
    fixture, _, local = aggregate(np.array([0.5, 0.5]), np.array([0., 1.]), eta)
    expected_local = np.array([-0.25, 0.25])
    checks = {"full_path_identity_error": path_error, "deterministic_convention_error": deterministic_error,
              "small_eta_value_error": abs(mean_value-small_value), "small_eta_gradient_max_error": float(np.max(np.abs(mean_gradient-small_gradient))),
              "eta2_vs_expected_gradient_l2_difference": float(np.linalg.norm(actual_gradient-mean_gradient)),
              "full_risk_minus_environment_only_max": float(np.max(u-external)),
              "lottery_fixture": {"full_risk_value": float(fixture), "environment_only_value": 0.5, "full_risk_logit_gradient": local.tolist(), "environment_only_logit_gradient": expected_local.tolist()}}
    assert max(path_error, deterministic_error) <= cfg["identity_tolerance"]
    assert max(checks["small_eta_value_error"], checks["small_eta_gradient_max_error"]) <= cfg["mean_limit_tolerance"]
    assert checks["full_risk_minus_environment_only_max"] <= cfg["identity_tolerance"]
    assert abs(float(fixture)-0.5) > 0.1 and np.max(np.abs(local-expected_local)) > 0.01
    return checks


def risk_baselines(env, bp, eta):
    n, horizon = len(env["context"]), bp["horizon"]
    utility = np.broadcast_to(env["utility"]-env["emit"], (n, 16)).copy()
    oracle = np.empty((n, horizon, 16, 5)); myopic = None
    for h in range(horizon):
        q = action_values(utility, env, eta)[0]
        oracle[:, h] = base.one_hot(q.argmax(-1)); utility = q.max(-1)
        if h == 0:
            myopic = np.repeat(oracle[:, :1], horizon, axis=1)
    old = base.baselines(env, bp)
    return {"entropic_oracle": oracle, "entropic_myopic": myopic, "expected_oracle": old["exact_bellman"],
            "expected_myopic": old["myopic_then_emit"], "uniform_including_emit": old["uniform_including_emit"], "fixed_round_robin": old["fixed_round_robin"]}


def measure(pi, env, bp, rp, risk_oracle, expected_oracle):
    eta, tolerance = rp["profile"]["risk_aversion"], rp["verification"]["identity_tolerance"]
    u = values(pi, env, eta)[0]
    expected = base.measure(pi, env, bp, expected_oracle)
    start = u[:, -1, bp["initial_state"]]
    path_error = float(np.max(np.abs(u-full_path_moments(pi, env, eta))))
    exempt = values(pi, env, eta, "environment_only")[0][:, -1, bp["initial_state"]]
    assert path_error <= tolerance and np.min(risk_oracle-start) > -tolerance
    premium = np.array(expected["per_context_net_utility"])-start
    assert np.min(premium) > -tolerance and np.max(start-exempt) <= tolerance
    expected.update(conditional_entropic_utility=float(start.mean()), entropic_oracle_gap=float((risk_oracle-start).mean()),
                    risk_premium=float(premium.mean()), full_path_identity_error=path_error, environment_only_utility=float(exempt.mean()),
                    per_context_entropic_utility=start.tolist())
    return expected


def write_report(attempt, prefix, previous):
    rows = [prefix+MARKER, "", "## 7. Measured results", "", f"Status: **{attempt['status']}**. Earlier retained attempts: {previous}.", "",
            f"Protocol SHA-256: `{PIN}`. Executed source SHA-256: `{attempt['source_sha256']}`.", ""]
    if "evaluation" in attempt:
        rows += ["### Held-out policies", "", "The table shows every deterministic deployment policy and all baselines. Stochastic results and all per-context values are retained in RISK_RESULTS.json.", "",
                 "| Policy | Entropic utility | Entropic oracle gap | Expected net utility | Expected work |", "| --- | ---: | ---: | ---: | ---: |"]
        for name, data in attempt["evaluation"]["heldout"].items():
            if not name.endswith("_stochastic"):
                rows.append(f"| {name} | {data['conditional_entropic_utility']:.6f} | {data['entropic_oracle_gap']:.6f} | {data['expected_net_utility']:.6f} | {data['expected_modeled_work']:.4f} |")
        for group, data in attempt["comparisons"].items():
            rows += ["", f"{group}: across-seed mean greedy improvement over entropic myopic = **{data['mean_improvement']:.6f}**, paired-context bootstrap 95% interval {data['context_bootstrap_95_interval']}; fraction of contexts with a lower across-seed mean = {data['fraction_contexts_worse']:.4f}. This interval conditions on the three fitted policies."]
        rows += ["", "### All prescribed training runs", "", "| Initialization | Seed | Initial train CE | Final train CE | Wall seconds | Process CPU seconds |", "| --- | --- | ---: | ---: | ---: | ---: |"]
        for run in attempt["runs"]:
            rows.append(f"| {run['initialization']} | {run['seed']} | {run['initial_train_utility']:.6f} | {run['final_train_utility']:.6f} | {run['training_wall_seconds']:.3f} | {run['training_cpu_seconds']:.3f} |")
    for check in attempt["gradient_checks"]:
        rows += ["", f"Finite differences {check['phase']}: passed={check['passed']}, {len(check['checks'])} checks, maximum absolute error {check['maximum_absolute_error']:.3e}."]
    if "structural_checks" in attempt:
        rows += ["", "### Structural checks", "", "```json", json.dumps(attempt["structural_checks"], indent=2), "```", ""]
    rows += ["", f"New experiment wall time: {attempt.get('wall_seconds', 0):.3f} seconds; process CPU time: {attempt.get('cpu_seconds', 0):.3f} seconds. Prior expected-policy experiment: {attempt.get('prior_experiment_wall_seconds', 0):.3f} wall seconds. Warm starts consume those pretraining artifacts and their training data; cold versus warm is not an equal-total-training-compute comparison.", "",
             "Reproduction: `OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 python risk_recursive_control.py`. Re-execution appends an attempt. All original learning files remain unchanged.", "",
             "The measured claim is exact differentiation and finite-model policy adaptation under one fixed nonlinear recursive profile. Residual gaps, policy-lottery effects, local optimization failures and unfavorable contexts remain results. No general NDU/FBSDE, full-model learning, physical latency bound, or four-modality media-quality conclusion follows.", ""]
    if "error" in attempt:
        rows += ["### Retained failure", "", "```text", attempt["error"], "```", ""]
    (ROOT/"RISK_REPORT.md").write_text("\n".join(rows))


def main():
    raw = (ROOT/"RISK_PROTOCOL.json").read_bytes(); assert base.digest(raw) == PIN
    rp = json.loads(raw)
    for name, pin in rp["dependencies"].items():
        assert base.digest((ROOT/name).read_bytes()) == pin, f"changed dependency: {name}"
    bp = json.loads((ROOT/"LEARNING_PROTOCOL.json").read_text())
    prior = json.loads((ROOT/"LEARNING_RESULTS.json").read_text())["attempts"][0]
    assert prior["status"] == "complete"
    prior_parameters = {row["seed"]: np.array(row["final_parameters"]) for row in prior["seeds"]}
    prefix = (ROOT/"RISK_REPORT.md").read_text().split(MARKER)[0]
    output = ROOT/"RISK_RESULTS.json"
    archive = json.loads(output.read_text()) if output.exists() else {"schema": "hepta.research.recursive-entropic-gradient.results.v1", "attempts": []}
    wall, cpu = time.perf_counter(), time.process_time()
    attempt = {"status": "running", "protocol_sha256": PIN, "source_sha256": base.digest(Path(__file__).read_bytes()),
               "theory_prefix_sha256": base.digest(prefix.encode()), "prior_experiment_wall_seconds": prior["wall_seconds"],
               "runtime": {"python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine()}, "runs": [], "gradient_checks": []}
    archive["attempts"].append(attempt); base.persist(output, archive)
    try:
        cp, cfg, eta = rp["contexts"], rp["training"], rp["profile"]["risk_aversion"]
        train = base.environment(bp, cp["train_count"], cp["train_seed"])
        check_env = {key: value[:rp['verification']['finite_difference_contexts']] if isinstance(value, np.ndarray) and key != "utility" else value for key, value in train.items()}
        initial = base.initialize(cfg["seeds"][0], bp)
        attempt["structural_checks"] = structural_checks(initial, check_env, bp, rp)
        for mode in ("full", "environment_only"):
            check = check_gradient(initial, check_env, bp, rp, f"cold_seed11_initial_{mode}", mode)
            attempt["gradient_checks"].append(check); assert check["passed"]
        attempt["train_context_sha256"] = base.digest(train["context"].tobytes())
        fitted = {}
        for group in cfg["initializations"]:
            for seed in cfg["seeds"]:
                theta = base.initialize(seed, bp) if group == "cold" else prior_parameters[seed].copy()
                record = {"initialization": group, "seed": seed, "status": "training", "initial_parameter_sha256": base.digest(theta.tobytes()), "initial_train_utility": objective(theta, train, bp, eta, gradient=False), "trace": []}
                attempt["runs"].append(record)
                started_wall, started_cpu = time.perf_counter(), time.process_time()
                first, second = np.zeros_like(theta), np.zeros_like(theta)
                for step in range(1, cfg["iterations"]+1):
                    _, grad = objective(theta, train, bp, eta); assert np.all(np.isfinite(grad))
                    first = cfg["adam_beta1"]*first+(1-cfg["adam_beta1"])*grad
                    second = cfg["adam_beta2"]*second+(1-cfg["adam_beta2"])*grad*grad
                    theta += cfg["learning_rate"]*(first/(1-cfg["adam_beta1"]**step))/(np.sqrt(second/(1-cfg["adam_beta2"]**step))+cfg["adam_epsilon"])
                    if step % cfg["trace_every"] == 0:
                        record["trace"].append({"step": step, "utility": objective(theta, train, bp, eta, gradient=False), "gradient_norm_before_update": float(np.linalg.norm(grad))})
                record.update(status="complete", final_train_utility=objective(theta, train, bp, eta, gradient=False), training_wall_seconds=time.perf_counter()-started_wall, training_cpu_seconds=time.process_time()-started_cpu, final_parameter_sha256=base.digest(theta.tobytes()), final_parameters=theta.tolist())
                if seed == cfg["seeds"][0]:
                    label = "cold" if group == "cold" else "pretrained"
                    check = check_gradient(theta, check_env, bp, rp, f"{label}_seed11_final_full")
                    attempt["gradient_checks"].append(check); assert check["passed"]
                fitted[f"{group}_seed{seed}"] = theta; base.persist(output, archive)
                print(json.dumps({"completed": f"{group}_seed{seed}", "train_ce": record["final_train_utility"], "wall_seconds": record["training_wall_seconds"]}), flush=True)
        attempt["heldout_started_after_completed_runs"] = len(fitted)
        heldout = base.environment(bp, cp["heldout_count"], cp["heldout_seed"])
        attempt["heldout_context_sha256"] = base.digest(heldout["context"].tobytes())
        attempt["evaluation"] = {}
        for split, env in (("train", train), ("heldout", heldout)):
            policies = risk_baselines(env, bp, eta)
            oracle = values(policies["entropic_oracle"], env, eta)[0][:, -1, 0]
            expected_oracle = base.policy_values(policies["expected_oracle"], env)[0][:, -1, 0]
            parameters = {f"prior_seed{seed}": prior_parameters[seed] for seed in cfg["seeds"]} | fitted
            for label, theta in parameters.items():
                pi, _ = base.forward(theta, env, bp)
                policies[label+"_stochastic"], policies[label+"_greedy"] = pi, base.one_hot(pi.argmax(-1))
            attempt["evaluation"][split] = {label: measure(pi, env, bp, rp, oracle, expected_oracle) for label, pi in policies.items()}
        test, ec = attempt["evaluation"]["heldout"], rp["evaluation"]
        rng = np.random.default_rng(ec["bootstrap_seed"]); attempt["comparisons"] = {}
        for group in cfg["initializations"]:
            value = np.array([test[f"{group}_seed{s}_greedy"]["per_context_entropic_utility"] for s in cfg["seeds"]])
            difference = value.mean(0)-np.array(test["entropic_myopic"]["per_context_entropic_utility"])
            bootstrap = difference[rng.integers(len(difference), size=(ec["bootstrap_replicates"], len(difference)))].mean(1)
            attempt["comparisons"][group] = {"mean_improvement": float(difference.mean()), "context_bootstrap_95_interval": np.quantile(bootstrap, [0.025, 0.975]).tolist(), "fraction_contexts_worse": float((difference < 0).mean()), "seed_means": value.mean(1).tolist()}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], attempt["error"] = "failed", traceback.format_exc()
    finally:
        attempt.update(wall_seconds=time.perf_counter()-wall, cpu_seconds=time.process_time()-cpu, peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        base.persist(output, archive); write_report(attempt, prefix, len(archive["attempts"])-1)
    print(json.dumps({"status": attempt["status"], "wall_seconds": attempt["wall_seconds"], "comparisons": attempt.get("comparisons")}), flush=True)
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
