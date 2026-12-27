"""Independent path enumeration and gradients; no evaluation datasets are read."""

import argparse
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import time

import numpy as np
import scipy

import method


def fixture(seed=731):
    rng = np.random.default_rng(seed)
    n, g, d = 3, 3, 4
    tree = {"features_root": rng.normal(0, 0.4, (n, g, d)),
            "features_after_t": rng.normal(0, 0.4, (n, g, g, d)),
            "features_after_i": rng.normal(0, 0.4, (n, g, d))}
    for name, shape in (("p0", (n, g)), ("p_t", (n, g, g)), ("p_it", (n, g, g))):
        value = rng.uniform(0.1, 1.0, shape)
        tree[name] = value / value.sum(-1, keepdims=True)
    rewards = {"q0": rng.uniform(0, 1, (n, g)), "q_i": rng.uniform(0, 1, (n, g)),
               "q_ti": rng.uniform(0, 1, (n, g, g)), "q_it": rng.uniform(0, 1, (n, g, g))}
    policy = {"width": d, "margin": 0.013}
    for h in method.HEADS:
        out = 2 if h == "root" else 1
        policy[h] = {"weight": rng.normal(0, 0.08, (g, d, out)),
                     "bias": rng.normal(0, 0.03, (g, out))}
    return tree, rewards, policy


def literal_moments(tree, rewards, policy, temperature, eta=2.0, fee=0.000005,
                    soft_heads=method.HEADS):
    """Enumerate all complete routes using independent scalar products and fsum."""
    n, groups = tree["p0"].shape
    width, margin = policy["width"], policy["margin"]
    root_cost = 5792 + 2 * width

    def probabilities(head, features, token):
        scores = [math.fsum(float(x) * float(w) for x, w in zip(features, column))
                  + float(b) - margin
                  for column, b in zip(policy[head]["weight"][token].T, policy[head]["bias"][token])]
        if head == "root":
            values = [0.0] + scores
            if temperature is None or head not in soft_heads:
                best = values.index(max(values))
                return [float(i == best) for i in range(3)]
            maximum = max(values)
            masses = [math.exp((v - maximum) / temperature) for v in values]
            return [v / math.fsum(masses) for v in masses]
        if temperature is None or head not in soft_heads:
            p = float(scores[0] > 0)
        else:
            z = scores[0] / temperature
            p = 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))
        return [1 - p, p]

    rows = []
    for row in range(n):
        paths = []
        for i in range(groups):
            p0 = float(tree["p0"][row, i])
            stop, text, image = probabilities("root", tree["features_root"][row, i], i)
            paths.append(p0 * stop * math.exp(-eta * (float(rewards["q0"][row, i]) - fee * root_cost)))
            child_i = probabilities("after_i", tree["features_after_i"][row, i], i)
            paths.append(p0 * image * child_i[0] * math.exp(-eta *
                         (float(rewards["q_i"][row, i]) - fee * (root_cost + 4928 + width))))
            for j in range(groups):
                child_t = probabilities("after_t", tree["features_after_t"][row, i, j], j)
                pt = p0 * text * float(tree["p_t"][row, i, j])
                paths.append(pt * child_t[0] * math.exp(-eta *
                             (float(rewards["q0"][row, j]) - fee * (root_cost + 3200 + width))))
                paths.append(pt * child_t[1] * math.exp(-eta *
                             (float(rewards["q_ti"][row, i, j]) - fee * (root_cost + 3200 + width + 4928))))
                paths.append(p0 * image * child_i[1] * float(tree["p_it"][row, i, j]) * math.exp(-eta *
                             (float(rewards["q_it"][row, i, j]) - fee * (root_cost + 4928 + width + 3200))))
        rows.append(math.fsum(paths))
    return np.array(rows)


def qualify():
    start = time.monotonic()
    tree, rewards, policy = fixture()
    batch = method.prepare_batch(tree, rewards)
    vector = method.pack_policy(policy)
    report = {"schema": "hepta.root-moment-method-qualification.v1", "checks": {}}
    errors = []
    for temperature in (0.05, 0.01, 0.2):
        value, _ = method.objective_and_gradient(vector, batch, policy, temperature)
        reference = float(literal_moments(tree, rewards, policy, temperature).mean())
        errors.append(abs(value - reference))
    assert max(errors) < 2e-14
    report["checks"]["full_path_soft_moments"] = {"passed": True, "max_abs_error": max(errors)}
    value, gradient = method.objective_and_gradient(vector, batch, policy, 0.2)
    finite_difference = np.empty_like(gradient)
    for index in range(len(vector)):
        plus, minus = vector.copy(), vector.copy()
        plus[index] += 1e-6
        minus[index] -= 1e-6
        fplus = literal_moments(tree, rewards, method.unpack_policy(plus, policy), 0.2).mean()
        fminus = literal_moments(tree, rewards, method.unpack_policy(minus, policy), 0.2).mean()
        finite_difference[index] = (fplus - fminus) / 2e-6
    gradient_error = float(np.max(np.abs(gradient - finite_difference)))
    assert gradient_error < 2e-8
    report["checks"]["full_shared_parameter_gradient"] = {"passed": True, "parameters": len(vector),
                                                           "max_abs_error": gradient_error}
    root_value, root_gradient = method.objective_and_gradient(vector, batch, policy, 0.2, ("root",))
    root_reference = literal_moments(tree, rewards, policy, 0.2, soft_heads=("root",)).mean()
    assert abs(root_value - root_reference) < 2e-14
    root_size = policy["root"]["weight"].size + policy["root"]["bias"].size
    root_error = 0.0
    for index in range(root_size):
        plus, minus = vector.copy(), vector.copy()
        plus[index] += 1e-6
        minus[index] -= 1e-6
        fplus = literal_moments(tree, rewards, method.unpack_policy(plus, policy), 0.2,
                               soft_heads=("root",)).mean()
        fminus = literal_moments(tree, rewards, method.unpack_policy(minus, policy), 0.2,
                                soft_heads=("root",)).mean()
        root_error = max(root_error, abs(root_gradient[index] - (fplus - fminus) / 2e-6))
    assert root_error < 2e-8 and np.array_equal(root_gradient[root_size:], np.zeros(len(vector) - root_size))
    report["checks"]["root_only_preserves_hard_child_law"] = {"passed": True,
        "active_parameters": root_size, "max_gradient_abs_error": root_error}
    hard = method.evaluate_policy(batch, policy)
    hard_reference = literal_moments(tree, rewards, policy, None)
    assert np.max(np.abs(hard["moment"] - hard_reference)) < 2e-14
    assert abs(hard["root_ce"] + math.log(float(hard_reference.mean())) / 2) < 2e-14
    assert abs(hard["root_ce"] - float((-np.log(hard_reference) / 2).mean())) > 1e-5
    report["checks"]["hard_law_and_root_ce"] = {"passed": True, "root_ce": hard["root_ce"],
                                                "average_conditional_ce": float((-np.log(hard_reference) / 2).mean())}
    no_fee = method.evaluate_policy(method.prepare_batch(tree, rewards, fee=0), policy)
    assert hard["root_ce"] <= no_fee["root_ce"] - 0.000005 * (5792 + 2 * policy["width"]) + 1e-14
    report["checks"]["all_route_costs_include_controller"] = {"passed": True,
        "fee_zero_ce": no_fee["root_ce"], "charged_ce": hard["root_ce"]}
    original = method.pack_policy(policy).copy()
    hard_callback = lambda candidate: float(literal_moments(tree, rewards, candidate, None).mean())
    fit = method.fit_direct_moment(tree, rewards, policy, temperature_schedule=(0.05, 0.01),
                                  maxiter=8, trainable=("root",), hard_objective=hard_callback)
    assert fit["final_hard_moment"] <= fit["initial_hard_moment"] + 1e-12
    for head in ("after_t", "after_i"):
        for key in ("weight", "bias"):
            assert np.array_equal(fit["policy"][head][key], policy[head][key])
    assert np.array_equal(original, method.pack_policy(policy))
    assert all(b["best_hard_moment"] <= a["best_hard_moment"]
               for a, b in zip(fit["history"], fit["history"][1:]))
    report["checks"]["nested_incumbent_and_frozen_children"] = {"passed": True,
        "initial_root_ce": fit["initial_root_ce"], "final_root_ce": fit["final_root_ce"],
        "candidate_evaluations": fit["work"]["hard_candidate_evaluations"]}
    unchanged = method.fit_direct_moment(tree, rewards, policy, maxiter=2,
                                       temperature_schedule=(0.05,), hard_objective=lambda p: 1.0)
    assert np.array_equal(method.pack_policy(unchanged["policy"]), original)
    report["checks"]["equal_hard_candidates_retain_incumbent"] = {"passed": True}
    bad_tree = deepcopy(tree)
    bad_tree["p_t"][0, 0, 0] += 0.1
    rejected = 0
    for args in ((bad_tree, rewards, {}), (tree, rewards, {"budget_macs": 6000})):
        try:
            method.prepare_batch(args[0], args[1], **args[2])
        except ValueError:
            rejected += 1
    assert rejected == 2
    report["checks"]["probability_support_and_budget_rejections"] = {"passed": True, "cases": rejected}
    report.update(passed=True, check_count=len(report["checks"]), wall_seconds=time.monotonic() - start,
                  numpy_version=np.__version__, scipy_version=scipy.__version__,
                  data_scope="Finite synthetic fixtures; no historical evaluation or new MNIST arrays read",
                  source_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                 for name in ("method.py", "qualify_method.py")})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = qualify()
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
