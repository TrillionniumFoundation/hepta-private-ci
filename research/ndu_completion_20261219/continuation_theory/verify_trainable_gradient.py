"""Exact finite-path checks for the declared masked exponential objective.

These are algebraic/implementation diagnostics, not decoder training or an
empirical quality comparison. All paths and terminal weights are artificial.
"""
import argparse
from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path
import random


def add(left, right):
    return tuple(a + b for a, b in zip(left, right))


def scale(value, vector):
    return tuple(value * x for x in vector)


ZERO = (F(0), F(0))


def tree(seed):
    rng = random.Random(seed)
    nodes, weights, explicit = {}, {}, {}

    def visit(prefix):
        if len(prefix) == 3 or (prefix and prefix[-1] == 2):
            weights[prefix] = F(rng.randint(2, 10), 8)
            explicit[prefix] = (F(rng.randint(-3, 3), 5), F(rng.randint(-3, 3), 7))
            return
        # Legal supports depend on a fixed prefix, never on the parameters.
        count = 2 + (sum(prefix) + len(prefix) + seed) % 2
        rows = [(action, F(rng.randint(1, 7)),
                 (F(rng.randint(-4, 4), 3), F(rng.randint(-4, 4), 5)))
                for action in range(count)]
        nodes[prefix] = rows
        for action, _, _ in rows:
            visit(prefix + (action,))
    visit(())
    return nodes, weights, explicit


def enumerate_paths(nodes, weights):
    """Quotient/product differentiation and log-score accumulation separately."""
    result = []

    def visit(prefix, mass, derivative, score, history):
        if prefix in weights:
            result.append({"path": prefix, "p": mass, "dp": derivative,
                           "s": score, "w": weights[prefix], "history": history})
            return
        rows = nodes[prefix]
        total = sum(row[1] for row in rows)
        derivative_total = tuple(sum(r * feature[k] for _, r, feature in rows) for k in range(2))
        for action, r, feature in rows:
            probability = r / total
            dp = tuple((r * feature[k] * total - r * derivative_total[k]) / total**2 for k in range(2))
            local_score = tuple(feature[k] - derivative_total[k] / total for k in range(2))
            visit(prefix + (action,), mass * probability,
                  add(scale(probability, derivative), scale(mass, dp)),
                  add(score, local_score), history + [(prefix, local_score)])
    visit((), F(1), ZERO, ZERO, [])
    return result


def exact_check(seed):
    nodes, weights, explicit = tree(seed)
    paths = enumerate_paths(nodes, weights)
    assert sum(row["p"] for row in paths) == 1
    assert tuple(sum(row["dp"][k] for row in paths) for k in range(2)) == ZERO
    assert tuple(sum(row["p"] * row["s"][k] for row in paths) for k in range(2)) == ZERO
    direct = tuple(sum(row["w"] * row["dp"][k] for row in paths) for k in range(2))
    score = tuple(sum(row["p"] * row["w"] * row["s"][k] for row in paths) for k in range(2))
    assert direct == score
    pairs = tuple(sum(a["p"] * b["p"] * (a["w"] - b["w"]) * (a["s"][k] - b["s"][k]) / 2
                      for a, b in itertools.product(paths, repeat=2)) for k in range(2))
    assert pairs == direct
    # The baseline may depend on the prefix and seed, but not its next action.
    baseline = lambda prefix: F(1 + seed % 5 + sum(prefix), 7 + len(prefix))
    centered = tuple(sum(row["p"] * sum((row["w"] - baseline(prefix)) * local[k]
                         for prefix, local in row["history"]) for row in paths) for k in range(2))
    assert centered == direct
    # R_theta = R_0 + explicit[path] dot theta, so w'_0 = -w_0 * explicit[path].
    explicit_direct = tuple(sum(row["w"] * row["dp"][k] - row["p"] * row["w"] * explicit[row["path"]][k]
                                for row in paths) for k in range(2))
    restored = add(score, tuple(-sum(row["p"] * row["w"] * explicit[row["path"]][k]
                                    for row in paths) for k in range(2)))
    assert explicit_direct == restored
    z = sum(row["p"] * row["w"] for row in paths)
    # For batch size one, (w*s)/w=s: its expectation is zero, not grad log Z.
    same_batch_ratio = tuple(sum(row["p"] * row["w"] * row["s"][k] / row["w"] for row in paths) for k in range(2))
    assert same_batch_ratio == ZERO
    return nodes, weights, {"seed": seed, "terminal_paths": len(paths), "independent_path_pairs": len(paths)**2,
        "z": str(z), "gradient_z": [str(x) for x in direct],
        "gradient_ce": [str(-x / z) for x in direct],
        "all_exact_identities_passed": True, "same_batch_ratio_is_biased": direct != ZERO,
        "identical_path_pair_is_biased": direct != ZERO,
        "omitting_explicit_reward_derivative_changes_gradient": explicit_direct != score}


def floating_objective(nodes, weights, theta):
    def visit(prefix):
        if prefix in weights:
            return float(weights[prefix])
        rows = nodes[prefix]
        logits = [math.log(float(r)) + math.fsum(float(f) * t for f, t in zip(feature, theta))
                  for _, r, feature in rows]
        offset = max(logits)
        unnormalized = [math.exp(x - offset) for x in logits]
        total = math.fsum(unnormalized)
        return math.fsum(p / total * visit(prefix + (row[0],)) for p, row in zip(unnormalized, rows))
    return visit(())


def lora_zero_initialization():
    # Scalar rank-one linear adapter, loss .5*(base + B*A*x - target)^2.
    base, target, x, a, b = F(1, 3), F(4, 3), F(2), F(3, 5), F(0)
    residual = base + b*a*x - target
    grad_a, grad_b = residual*b*x, residual*a*x
    assert grad_a == 0 and grad_b != 0 and base + b*a*x == base
    assert residual*F(0)*x == 0  # Both zero factors have both derivatives zero.
    rate = F(1, 10)
    new_b = b - rate*grad_b
    before, after = residual**2 / 2, (base + new_b*a*x - target)**2 / 2
    assert after < before
    return {"scope": "artificial scalar LoRA derivative, no model update", "a_nonzero_b_zero_preserves_base": True,
            "gradient_a": str(grad_a), "gradient_b": str(grad_b), "both_zero_gradients": True,
            "one_step_squared_loss_before": str(before), "one_step_squared_loss_after": str(after)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("refuse to replace prior gradient evidence")
    results, worst_error = [], 0.0
    step = 1e-5
    for seed in range(32):
        nodes, weights, result = exact_check(seed)
        for k in range(2):
            positive, negative = [0.0, 0.0], [0.0, 0.0]
            positive[k], negative[k] = step, -step
            observed = (floating_objective(nodes, weights, positive) - floating_objective(nodes, weights, negative)) / (2*step)
            error = abs(observed - float(F(result["gradient_z"][k])))
            worst_error = max(worst_error, error)
            assert error < 1e-8
        results.append(result)
    assert all(row["same_batch_ratio_is_biased"] and row["identical_path_pair_is_biased"] for row in results)
    assert any(row["omitting_explicit_reward_derivative_changes_gradient"] for row in results)
    payload = {"schema": "hepta.ndu.trainable-gradient-finite-check.v1", "passed": True,
        "models_updated": 0, "real_labels_read": False, "all_terminal_weights_artificial": True,
        "parameter_coordinates": 2, "finite_tree_cases": len(results),
        "terminal_paths_total": sum(row["terminal_paths"] for row in results),
        "independent_pairs_total": sum(row["independent_path_pairs"] for row in results),
        "finite_difference_step": step, "maximum_absolute_finite_difference_error": worst_error,
        "identities": ["mass conservation", "expected score zero", "score versus product derivative",
                       "independent paired estimator", "causal prefix baseline", "explicit reward derivative"],
        "counterexamples": ["same-batch normalization at sample size one", "identical training path pairs",
                            "omitted parameter-dependent reward term"],
        "lora_initialization": lora_zero_initialization(), "cases": results,
        "limits": ["Finite artificial paths check algebra and implementation, not decoder performance.",
                   "No exact GPU sampling or floating-point autograd equivalence is asserted.",
                   "The two-token top-k discontinuity is proved analytically in the companion document."]}
    args.out.write_text(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(json.dumps({key: payload[key] for key in ("passed", "finite_tree_cases", "terminal_paths_total",
                                                  "independent_pairs_total", "maximum_absolute_finite_difference_error")}))


if __name__ == "__main__":
    main()
