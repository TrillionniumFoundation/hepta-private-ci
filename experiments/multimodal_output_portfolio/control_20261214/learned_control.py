#!/usr/bin/env python3
"""Finite synthetic joint-utility learning; NumPy only, no media or LLM claims.

The frozen environment supplies transition probabilities and a fixed reward.
Policy evaluation uses Bellman expectation; occupancy adjoints differentiate
the actual expected objective. Oracle actions are used only after training.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parent
PIN = "b075fdb1665eee13a83247c47be94454fbe7a19a74bed67cbaff62cdd340bd2e"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def persist(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    os.replace(temporary, path)


def shapes(p):
    d, h = p["policy"]["input_dimension"], p["policy"]["hidden_dimension"]
    return [(d, h), (h,), (h, 5), (5,)]


def unpack(theta, p):
    result, offset = [], 0
    for shape in shapes(p):
        size = int(np.prod(shape))
        result.append(theta[offset:offset + size].reshape(shape))
        offset += size
    assert offset == len(theta)
    return result


def initialize(seed, p):
    rng = np.random.default_rng(seed)
    d, h = shapes(p)[0]
    return np.concatenate([(rng.normal(size=(d, h)) / np.sqrt(d)).ravel(),
                           np.zeros(h), (0.05 * rng.normal(size=(h, 5))).ravel(),
                           np.array([-1., 0., 0., 0., 0.])])


def environment(p, count, seed):
    rng, cp, horizon = np.random.default_rng(seed), p["contexts"], p["horizon"]
    ranges = [cp[k] for k in ("success_range", "interference_range", "refine_utility_price_range")]
    context = np.concatenate([rng.uniform(*r, size=(count, 4)) for r in ranges], axis=1)
    kernel = np.zeros((count, 4, 16, 16))
    for c in range(count):
        for a in range(4):
            success, disruption = context[c, a], context[c, 4 + a]
            for s in range(16):
                for hit in (0, 1):
                    for erase in (0, 1):
                        target = s | (1 << a) if hit else s
                        target = target & ~(1 << ((a + 1) % 4)) if erase else target
                        kernel[c, a, s, target] += (success if hit else 1-success) * (disruption if erase else 1-disruption)
    bits = ((np.arange(16)[:, None] >> np.arange(4)) & 1).astype(float)
    u = p["terminal_utility"]
    utility = u["single_bit_weight"] * bits.sum(axis=1) + u["all_four_weight"] * bits.prod(axis=1)
    utility += u["pair_weight"] * sum(bits[:, i] * bits[:, j] for i, j in u["pairs"])
    center = np.repeat([sum(r)/2 for r in ranges], 4)
    scale = np.repeat([(r[1]-r[0])/2 for r in ranges], 4)
    features = np.zeros((count, horizon, 16, p["policy"]["input_dimension"]))
    features[..., :12] = ((context-center)/scale)[:, None, None, :]
    features[..., 12:16] = 2*bits[None, None, :, :] - 1
    for h in range(horizon):
        features[:, h, :, 16], features[:, h, :, 17] = (h+1)/horizon, (h+2)/p["modeled_budget"]
    assert np.max(np.abs(kernel.sum(axis=-1)-1)) < 1e-14
    assert p["modeled_budget"] == horizon + 1 and p["modeled_refine_cost"] == p["modeled_emit_cost"] == 1
    for array in (context, kernel, utility, features):
        array.setflags(write=False)
    return {"context": context, "kernel": kernel, "utility": utility,
            "features": features, "emit": p["emit_utility_price"]}


def forward(theta, env, p):
    w1, b1, w2, b2 = unpack(theta, p)
    x = env["features"].reshape(-1, w1.shape[0])
    hidden = np.tanh(x @ w1 + b1)
    logits = hidden @ w2 + b2
    logits -= logits.max(axis=1, keepdims=True)
    probability = np.exp(logits)
    probability /= probability.sum(axis=1, keepdims=True)
    return probability.reshape(*env["features"].shape[:-1], 5), hidden


def policy_values(pi, env):
    n, horizon, states, _ = pi.shape
    v, q = np.zeros((n, horizon+1, states)), np.empty_like(pi)
    v[:, 0] = env["utility"]-env["emit"]
    for h in range(horizon):
        q[:, h, :, 0] = env["utility"]-env["emit"]
        q[:, h, :, 1:] = np.einsum("cask,ck->csa", env["kernel"], v[:, h]) - env["context"][:, None, 8:]
        v[:, h+1] = (pi[:, h]*q[:, h]).sum(axis=-1)
    return v, q


def objective(theta, env, p, gradient=True):
    pi, hidden = forward(theta, env, p)
    v, q = policy_values(pi, env)
    value = float(v[:, -1, p["initial_state"]].mean())
    if not gradient:
        return value
    n, horizon, states, _ = pi.shape
    occupancy, delta = np.zeros((n, states)), np.zeros_like(pi)
    occupancy[:, p["initial_state"]] = 1/n
    for h in range(horizon-1, -1, -1):
        delta[:, h] = occupancy[..., None]*pi[:, h]*(q[:, h]-v[:, h+1, :, None])
        occupancy = np.einsum("csa,cask->ck", occupancy[..., None]*pi[:, h, :, 1:], env["kernel"])
    w1, _, w2, _ = unpack(theta, p)
    dl = delta.reshape(-1, 5)
    dh = (dl @ w2.T)*(1-hidden*hidden)
    x = env["features"].reshape(-1, w1.shape[0])
    grad = np.concatenate([(x.T @ dh).ravel(), dh.sum(axis=0), (hidden.T @ dl).ravel(), dl.sum(axis=0)])
    return value, grad


def gradient_check(theta, env, p, phase):
    cfg, rng = p["gradient_check"], np.random.default_rng(p["gradient_check"]["seed"])
    _, grad = objective(theta, env, p)
    directions, offset = [], 0
    for block, (shape, count) in enumerate(zip(shapes(p), cfg["coordinate_count_by_block"], strict=True)):
        size = int(np.prod(shape))
        for index in rng.choice(size, count, replace=False) + offset:
            vector = np.zeros(len(theta)); vector[index] = 1
            directions.append((f"block{block}:coordinate{index}", vector))
        offset += size
    for index in range(cfg["direction_count"]):
        vector = rng.normal(size=len(theta)); vector /= np.linalg.norm(vector)
        directions.append((f"direction{index}", vector))
    rows, step = [], cfg["central_step"]
    for label, direction in directions:
        numeric = (objective(theta+step*direction, env, p, False)-objective(theta-step*direction, env, p, False))/(2*step)
        analytic = float(grad @ direction)
        error = abs(numeric-analytic)
        scale = cfg["absolute_tolerance"] + cfg["relative_tolerance"]*max(abs(numeric), abs(analytic))
        rows.append({"direction": label, "analytic": analytic, "finite_difference": numeric,
                     "absolute_error": error, "tolerance_ratio": error/scale})
    return {"phase": phase, "passed": all(r["tolerance_ratio"] <= 1 for r in rows),
            "maximum_absolute_error": max(r["absolute_error"] for r in rows), "checks": rows}


def one_hot(actions):
    return np.eye(5)[actions]


def baselines(env, p):
    n, horizon = len(env["context"]), p["horizon"]
    v = np.broadcast_to(env["utility"]-env["emit"], (n, 16)).copy()
    oracle, myopic, fixed = np.zeros((n, horizon, 16, 5)), None, np.zeros((n, horizon, 16, 5))
    for h in range(horizon):
        q = np.concatenate([np.broadcast_to((env["utility"]-env["emit"])[None, :, None], (n, 16, 1)),
                            np.einsum("cask,ck->csa", env["kernel"], v)-env["context"][:, None, 8:]], axis=-1)
        oracle[:, h] = one_hot(q.argmax(axis=-1))
        if h == 0:
            myopic = np.repeat(oracle[:, :1], horizon, axis=1)
        v = q.max(axis=-1)
        fixed[:, h, :, 1+horizon-h-1] = 1
    return {"exact_bellman": oracle, "myopic_then_emit": myopic,
            "uniform_including_emit": np.full_like(oracle, 0.2), "fixed_round_robin": fixed}


def measure(pi, env, p, oracle):
    v, _ = policy_values(pi, env)
    n, horizon = pi.shape[:2]
    raw = np.broadcast_to(env["utility"], (n, 16)).copy()
    cost, work = np.full((n, 16), env["emit"]), np.ones((n, 16))
    dist = np.zeros((n, 16, horizon+2)); dist[:, :, 1] = 1
    for h in range(horizon):
        transition = np.einsum("csa,cask->csk", pi[:, h, :, 1:], env["kernel"])
        raw = pi[:, h, :, 0]*env["utility"] + np.einsum("csk,ck->cs", transition, raw)
        cost = pi[:, h, :, 0]*env["emit"] + (pi[:, h, :, 1:]*env["context"][:, None, 8:]).sum(-1) + np.einsum("csk,ck->cs", transition, cost)
        work = 1 + np.einsum("csk,ck->cs", transition, work)
        next_dist = np.zeros_like(dist)
        next_dist[:, :, 1:] = np.einsum("csk,cku->csu", transition, dist[:, :, :-1])
        next_dist[:, :, 1] += pi[:, h, :, 0]
        dist = next_dist
    s, values = p["initial_state"], v[:, -1, p["initial_state"]]
    error = float(np.max(np.abs(values-(raw[:, s]-cost[:, s]))))
    mass_error = float(np.max(np.abs(dist[:, s].sum(-1)-1)))
    work_error = float(np.max(np.abs(work[:, s] - dist[:, s] @ np.arange(horizon+2))))
    assert max(error, mass_error, work_error) < 1e-12
    assert np.min(oracle-values) > -1e-12
    return {"expected_net_utility": float(values.mean()), "expected_terminal_joint_utility": float(raw[:, s].mean()),
            "expected_registered_utility_cost": float(cost[:, s].mean()), "expected_modeled_work": float(work[:, s].mean()),
            "gap_to_oracle": float((oracle-values).mean()), "modeled_budget_violation_probability": 0.0,
            "maximum_supported_modeled_work": int(np.flatnonzero(dist[:, s].sum(0) > 0)[-1]),
            "objective_accounting_error": error, "work_distribution_error": max(mass_error, work_error),
            "per_context_net_utility": values.tolist(), "per_context_expected_work": work[:, s].tolist()}


def write_report(attempt, previous):
    rows = ["# Finite joint-utility policy learning", "", "Synthetic research model; no media generation or foundation-model training is measured.", "",
            f"Status: **{attempt['status']}**. Earlier retained attempts: {previous}.", "",
            f"Protocol SHA-256: `{attempt['protocol_sha256']}`. Source SHA-256: `{attempt['source_sha256']}`.", "",
            "The fixed model has four quality bits, four refinement actions, an emit action, four continuation steps and five modeled work units including emission. Terminal utility is 0.08 per good bit, 0.16 per text/audio or image/video pair, and 0.36 when all four are good. Contexts specify success, interference and one-time refinement prices. Quality bits are not modality-presence masks.", "",
            "A 581-parameter tanh MLP is trained by full-batch Adam ascent on the exact expected terminal utility minus registered action costs. Exact policy-evaluation DP and occupancy adjoints provide the gradient. The environment and utility stay fixed; no Bellman action labels, learned reward, or held-out outcomes train the policy. The final fixed-iteration checkpoint is used for every seed.", ""]
    if "evaluation" in attempt:
        rows += ["## Held-out contexts", "", "| Policy | Net utility | Terminal utility | Cost | Modeled work | Oracle gap |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
        for label, data in attempt["evaluation"]["heldout"].items():
            rows.append(f"| {label} | {data['expected_net_utility']:.6f} | {data['expected_terminal_joint_utility']:.6f} | {data['expected_registered_utility_cost']:.6f} | {data['expected_modeled_work']:.4f} | {data['gap_to_oracle']:.6f} |")
        comp = attempt["comparison"]
        rows += ["", f"Across-seed mean greedy improvement over myopic: **{comp['mean_greedy_minus_myopic']:.6f}**; paired context bootstrap 95% interval {comp['context_bootstrap_95_interval']}. Fraction of contexts where the across-seed greedy mean is worse: {comp['fraction_contexts_greedy_worse_than_myopic']:.4f}. Every seed and context is retained. The interval conditions on the three fitted policies; it does not measure all training-seed uncertainty.", "", "## Learning and derivative checks", "",
                 "| Seed | Initial train objective | Final train objective | Training wall seconds | Process CPU seconds |", "| --- | ---: | ---: | ---: | ---: |"]
        for seed in attempt["seeds"]:
            rows.append(f"| {seed['seed']} | {seed['initial_train_objective']:.6f} | {seed['final_train_objective']:.6f} | {seed['training_wall_seconds']:.3f} | {seed['training_cpu_seconds']:.3f} |")
    for check in attempt["gradient_checks"]:
        rows += ["", f"Central finite differences ({check['phase']}): passed={check['passed']}, {len(check['checks'])} checks, max absolute error={check['maximum_absolute_error']:.3e}."]
    rows += ["", "## Accounting and interpretation", "", "The exact trajectory-work distribution and the decomposition net = terminal utility - one-time costs are checked independently of the policy-gradient calculation. Modeled budget feasibility follows from at most four unit refinements plus one unit emission. It does not assert a physical CPU/GPU latency budget. All costs shown are research model quantities except explicitly measured wall/process CPU times.", "",
             f"Total measured wall seconds: {attempt.get('wall_seconds', 0):.3f}; process CPU seconds: {attempt.get('cpu_seconds', 0):.3f}. Training, gradient verification and held-out evaluation are included in this total.", "",
             "This experiment verifies utility-to-policy-parameter differentiation and measures learned-policy quality for a fixed finite expected-utility profile. It does not establish general recursive-NDU gradients, neural representation sufficiency, learned transition validity, four-modality media fidelity, or global optimality of MLP training. A residual oracle gap and unfavorable contexts are substantive outcomes, retained in LEARNING_RESULTS.json.", ""]
    if "error" in attempt:
        rows += ["## Retained failure", "", "```text", attempt["error"], "```", ""]
    (ROOT/"LEARNING_REPORT.md").write_text("\n".join(rows))


def main():
    protocol_bytes = (ROOT/"LEARNING_PROTOCOL.json").read_bytes()
    assert digest(protocol_bytes) == PIN, "Protocol changed after freezing."
    p = json.loads(protocol_bytes)
    results_path = ROOT/"LEARNING_RESULTS.json"
    archive = json.loads(results_path.read_text()) if results_path.exists() else {"schema": "hepta.research.finite-policy-learning.results.v1", "attempts": []}
    start_wall, start_cpu = time.perf_counter(), time.process_time()
    attempt = {"status": "running", "protocol_sha256": PIN, "source_sha256": digest(Path(__file__).read_bytes()),
               "runtime": {"python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(), "float_dtype": np.dtype(float).str}, "seeds": [], "gradient_checks": []}
    archive["attempts"].append(attempt); persist(results_path, archive)
    try:
        cp, cfg = p["contexts"], p["training"]
        train = environment(p, cp["train_count"], cp["train_seed"])
        check_env = {key: value[:p['gradient_check']['training_contexts']] if isinstance(value, np.ndarray) and key != "utility" else value for key, value in train.items()}
        attempt["train_context_sha256"] = digest(train["context"].tobytes())
        final_parameters = []
        for index, seed in enumerate(p["policy"]["seeds"]):
            theta = initialize(seed, p)
            if index == 0:
                check = gradient_check(theta, check_env, p, "first_seed_initial"); attempt["gradient_checks"].append(check)
                assert check["passed"], "Initial gradient verification failed."
            record = {"seed": seed, "status": "training", "initial_parameter_sha256": digest(theta.tobytes()), "initial_train_objective": objective(theta, train, p, False), "trace": []}
            attempt["seeds"].append(record)
            wall, cpu = time.perf_counter(), time.process_time()
            first, second = np.zeros_like(theta), np.zeros_like(theta)
            for step in range(1, cfg["iterations"]+1):
                _, grad = objective(theta, train, p)
                assert np.all(np.isfinite(grad))
                first = cfg["adam_beta1"]*first + (1-cfg["adam_beta1"])*grad
                second = cfg["adam_beta2"]*second + (1-cfg["adam_beta2"])*grad*grad
                theta += cfg["learning_rate"]*(first/(1-cfg["adam_beta1"]**step))/(np.sqrt(second/(1-cfg["adam_beta2"]**step))+cfg["adam_epsilon"])
                if step % cfg["trace_every"] == 0:
                    record["trace"].append({"step": step, "objective": objective(theta, train, p, False), "gradient_norm_before_update": float(np.linalg.norm(grad))})
            record.update(status="complete", final_train_objective=objective(theta, train, p, False), training_wall_seconds=time.perf_counter()-wall, training_cpu_seconds=time.process_time()-cpu, final_parameter_sha256=digest(theta.tobytes()), final_parameters=theta.tolist())
            if index == 0:
                check = gradient_check(theta, check_env, p, "first_seed_final"); attempt["gradient_checks"].append(check)
                assert check["passed"], "Final gradient verification failed."
            final_parameters.append(theta); persist(results_path, archive)
            print(json.dumps({"seed_completed": seed, "train_objective": record["final_train_objective"], "wall_seconds": record["training_wall_seconds"]}), flush=True)
        attempt["heldout_started_after_completed_seeds"] = len(final_parameters)
        heldout = environment(p, cp["heldout_count"], cp["heldout_seed"])
        attempt["heldout_context_sha256"] = digest(heldout["context"].tobytes())
        attempt["fixed_utility_sha256"] = digest(train["utility"].tobytes())
        attempt["evaluation"] = {}
        for split, env in (("train", train), ("heldout", heldout)):
            policies = baselines(env, p)
            oracle = policy_values(policies["exact_bellman"], env)[0][:, -1, p["initial_state"]]
            for seed, theta in zip(p["policy"]["seeds"], final_parameters, strict=True):
                pi, _ = forward(theta, env, p)
                policies[f"seed{seed}_stochastic"], policies[f"seed{seed}_greedy"] = pi, one_hot(pi.argmax(axis=-1))
            attempt["evaluation"][split] = {label: measure(pi, env, p, oracle) for label, pi in policies.items()}
        test = attempt["evaluation"]["heldout"]
        greedy = np.array([test[f"seed{s}_greedy"]["per_context_net_utility"] for s in p["policy"]["seeds"]])
        difference = greedy.mean(0)-np.array(test["myopic_then_emit"]["per_context_net_utility"])
        rng = np.random.default_rng(p["evaluation"]["bootstrap_seed"])
        boot = difference[rng.integers(len(difference), size=(p["evaluation"]["bootstrap_context_replicates"], len(difference)))].mean(1)
        attempt["comparison"] = {"mean_greedy_minus_myopic": float(difference.mean()), "context_bootstrap_95_interval": np.quantile(boot, [0.025, 0.975]).tolist(), "fraction_contexts_greedy_worse_than_myopic": float((difference < 0).mean()), "greedy_seed_means": greedy.mean(1).tolist(), "greedy_seed_mean_sample_std": float(greedy.mean(1).std(ddof=1))}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], attempt["error"] = "failed", traceback.format_exc()
    finally:
        attempt.update(wall_seconds=time.perf_counter()-start_wall, cpu_seconds=time.process_time()-start_cpu, peak_process_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        persist(results_path, archive); write_report(attempt, len(archive["attempts"])-1)
    print(json.dumps({"status": attempt["status"], "wall_seconds": attempt["wall_seconds"], "comparison": attempt.get("comparison")}), flush=True)
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
