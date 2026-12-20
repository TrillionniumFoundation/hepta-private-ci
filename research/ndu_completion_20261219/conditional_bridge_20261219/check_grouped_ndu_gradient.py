"""Enumerate grouped self-normalized CE and unbiased moment gradients on eight atoms."""
import hashlib
import itertools
import json
import math
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from time import perf_counter
import numpy as np


def path_atoms(theta=0.):
    result = []
    for context, base in enumerate((.25, .75)):
        p = 1 / (1 + math.exp(-(math.log(base / (1 - base)) + theta)))
        for bits in itertools.product((0, 1), repeat=2):
            ones = sum(bits)
            result.append((context, bits, .5 * p**ones * (1 - p)**(2 - ones),
                           ones / 2, ones - 2 * p))
    return result


def population(rho):
    atoms = path_atoms()
    moment = sum(p * math.exp(-rho * reward) for _, _, p, reward, _ in atoms)
    numerator = sum(p * math.exp(-rho * reward) * score for _, _, p, reward, score in atoms)
    return moment, numerator, numerator / (rho * moment)


@lru_cache(None)
def histograms(n, numerator):
    counts, probabilities = [], []
    masses = ((4 - numerator)**2, 2 * numerator * (4 - numerator), numerator**2)
    for zero in range(n + 1):
        for one in range(n - zero + 1):
            two = n - zero - one
            weight = (math.comb(n, zero) * math.comb(n - zero, one)
                      * masses[0]**zero * masses[1]**one * masses[2]**two)
            counts.append((zero, one, two))
            probabilities.append(weight / 16**n)
    return np.array(counts, dtype=np.float64), np.array(probabilities)


def exact_histogram_rows(n, numerator):
    masses = ((4 - numerator)**2, 2 * numerator * (4 - numerator), numerator**2)
    rows = []
    for zero in range(n + 1):
        for one in range(n - zero + 1):
            two = n - zero - one
            weight = (math.comb(n, zero) * math.comb(n - zero, one)
                      * masses[0]**zero * masses[1]**one * masses[2]**two)
            rows.append(((zero, one, two), F(weight, 16**n)))
    return rows


def exact_log_four_example(groups):
    # rho=log(4), reward=k/2 gives exact rational weights 1,1/2,1/4.
    weights = (F(1), F(1, 2), F(1, 4))
    expected, loo_expected = F(0), F(0)
    for context_zero in range(groups + 1):
        context_probability = F(math.comb(groups, context_zero), 2**groups)
        for (left, p), (right, q) in itertools.product(
                exact_histogram_rows(2 * context_zero, 1),
                exact_histogram_rows(2 * (groups - context_zero), 3)):
            w = sum((left[k] + right[k]) * weights[k] for k in range(3))
            u = sum(weights[k] * (left[k] * (F(k) - F(1, 2))
                                   + right[k] * (F(k) - F(3, 2))) for k in range(3))
            score = sum(left[k] * (F(k) - F(1, 2)) + right[k] * (F(k) - F(3, 2)) for k in range(3))
            expected += context_probability * p * q * (u / w - score / (2 * groups))
            loo = (u - w * score / (2 * groups)) / (2 * groups - 1)
            loo_expected += context_probability * p * q * loo
    actual = F(-9, 37)
    assert expected != actual
    assert loo_expected == F(-9, 64)
    return {"groups": groups, "paths_per_group": 2, "rho": "log(4)",
            "rho_times_true_gradient": str(actual), "rho_times_expected_estimator": str(expected),
            "rho_times_bias": str(expected - actual), "bias": float(expected - actual) / math.log(4),
            "unbiased_moment_gradient_expectation": str(loo_expected),
            "true_moment_gradient": str(F(-9, 64)), "unbiased_moment_exact_bias": "0"}


def group_moments(rho):
    moment, numerator, gradient = population(rho)
    ratio = numerator / moment
    atoms, groups = path_atoms(), []
    for context in (0, 1):
        conditional = [row for row in atoms if row[0] == context]
        for left, right in itertools.product(conditional, repeat=2):
            probability = 2 * left[2] * right[2]  # (1/2)*(2p_left)*(2p_right)
            weights = [math.exp(-rho * row[3]) for row in (left, right)]
            a = sum(weights) / 2
            b = sum(w * row[4] for w, row in zip(weights, (left, right))) / 2
            c = (left[4] + right[4]) / 2
            groups.append((probability, a, b, c))
    assert abs(sum(p for p, _, _, _ in groups) - 1) < 1e-14
    var_a = sum(p * (a - moment)**2 for p, a, _, _ in groups)
    var_z = sum(p * (b - ratio * a)**2 for p, a, b, _ in groups)
    var_c = sum(p * c*c for p, _, _, c in groups)
    conditional = []
    for context in (0, 1):
        rows = [row for row in atoms if row[0] == context]
        m = sum(2 * p * math.exp(-rho * reward) for _, _, p, reward, _ in rows)
        u = sum(2 * p * math.exp(-rho * reward) * score for _, _, p, reward, score in rows)
        variance = sum(2 * p * (math.exp(-rho * reward) - m)**2 for _, _, p, reward, _ in rows)
        conditional.append((m, u, variance))
    between = sum((row[0] - moment)**2 for row in conditional) / 2
    within = sum(row[2] for row in conditional) / 2
    assert abs(var_a - (between + within / 2)) < 1e-14
    return moment, gradient, var_a, var_z, var_c, conditional, between, within


def enumerated_batch(groups, rho, constant_reward=None):
    total_n, mean, mse, mass, maximum_absolute = 2 * groups, 0., 0., 0., 0.
    loo_mean, loo_mse, loo_maximum = 0., 0., 0.
    reward = np.arange(3) / 2 if constant_reward is None else np.full(3, constant_reward)
    weights = np.exp(-rho * reward)
    true = population(rho)[2] if rho else -3 / 16
    if constant_reward is not None:
        true = 0.
    true_moment_gradient = population(rho)[1] if rho and constant_reward is None else 0.
    outcome_count = 0
    for context_zero in range(groups + 1):
        l, p = histograms(2 * context_zero, 1)
        r, q = histograms(2 * (groups - context_zero), 3)
        probability = math.comb(groups, context_zero) / 2**groups * p[:, None] * q[None, :]
        s0, s1 = np.arange(3) - .5, np.arange(3) - 1.5
        total_score = (l @ s0)[:, None] + (r @ s1)[None, :]
        if rho:
            total_weight = (l @ weights)[:, None] + (r @ weights)[None, :]
            weighted_score = (l @ (weights * s0))[:, None] + (r @ (weights * s1))[None, :]
            estimate = (weighted_score / total_weight - total_score / total_n) / rho
            loo_moment = (weighted_score - total_weight * total_score / total_n) / (total_n - 1)
        else:
            total_reward = (l @ reward)[:, None] + (r @ reward)[None, :]
            reward_score = (l @ (reward * s0))[:, None] + (r @ (reward * s1))[None, :]
            estimate = -reward_score / total_n + total_reward * total_score / total_n**2
            loo_moment = np.zeros_like(estimate)
        mean += float(np.sum(probability * estimate))
        mse += float(np.sum(probability * (estimate - true)**2))
        mass += float(probability.sum())
        maximum_absolute = max(maximum_absolute, float(np.abs(estimate).max()))
        loo_mean += float(np.sum(probability * loo_moment))
        loo_mse += float(np.sum(probability * (loo_moment - true_moment_gradient)**2))
        loo_maximum = max(loo_maximum, float(np.abs(loo_moment).max()))
        outcome_count += probability.size
    assert abs(mass - 1) < 1e-12
    return {"groups": groups, "paths_per_group": 2, "paths_per_batch": total_n,
            "aggregated_batch_outcomes_enumerated": outcome_count, "expectation": mean,
            "true_gradient": true, "bias": mean - true, "mean_squared_error": mse,
            "maximum_absolute_estimator": maximum_absolute,
            "unbiased_moment_gradient_expectation": loo_mean,
            "true_moment_gradient": true_moment_gradient,
            "unbiased_moment_gradient_bias": loo_mean - true_moment_gradient,
            "unbiased_moment_gradient_mse": loo_mse,
            "unbiased_moment_gradient_max_absolute": loo_maximum}


def main():
    started, rho = perf_counter(), 2.
    mu, gradient, var_a, var_z, var_c, conditional, between, within = group_moments(rho)

    def loss(theta):
        return math.log(sum(p * math.exp(-rho * reward)
                            for _, _, p, reward, _ in path_atoms(theta))) / rho

    numerical = (loss(1e-5) - loss(-1e-5)) / 2e-5
    assert abs(gradient - numerical) < 1e-10
    rows = []
    lower = math.exp(-rho)
    for groups in (1, 2, 4, 8, 16):
        row = enumerated_batch(groups, rho)
        row["proved_bias_bound"] = math.sqrt(var_a * var_z) / (rho * groups * mu * lower)
        row["proved_mse_bound"] = 2 * (var_z / lower**2 + var_c) / (rho**2 * groups)
        assert abs(row["bias"]) <= row["proved_bias_bound"] + 1e-13
        assert row["mean_squared_error"] <= row["proved_mse_bound"] + 1e-13
        assert abs(row["unbiased_moment_gradient_bias"]) < 2e-14
        rows.append(row)
    assert abs(rows[2]["bias"]) > 1e-5
    assert abs(rows[-1]["bias"]) < abs(rows[0]["bias"])
    assert rows[-1]["mean_squared_error"] < rows[0]["mean_squared_error"]
    constant = enumerated_batch(4, rho, constant_reward=.37)
    assert constant["maximum_absolute_estimator"] < 2e-15
    assert constant["unbiased_moment_gradient_max_absolute"] < 2e-15
    low_risk = enumerated_batch(4, 0.)
    assert abs(low_risk["expectation"] - (1 - 1 / 8) * (-3 / 16)) < 1e-14
    context_limit = 0.
    groups = 4
    for context_zero in range(groups + 1):
        denominator = context_zero * conditional[0][0] + (groups - context_zero) * conditional[1][0]
        numerator = context_zero * conditional[0][1] + (groups - context_zero) * conditional[1][1]
        context_limit += math.comb(groups, context_zero) / 2**groups * numerator / (rho * denominator)
    assert abs(context_limit - gradient) > 1e-5
    result = {"scope": "Eight finite joint context/path atoms; exact finite-sum expectation, no neural model, data labels or optimizer training.",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "model": {"context_probabilities": [.5, .5], "bit_success_probabilities": [.25, .75],
                        "path_length": 2, "reward": "number of one bits / 2", "paths_per_context": 4,
                        "shared_parameter": "adds theta to both context Bernoulli logits",
                        "path_score": "number of one bits - 2*p_context", "path_score_absolute_bound": 1.5},
              "rho": rho, "population_moment": mu, "true_gradient": gradient,
              "central_difference_gradient": numerical, "gradient_absolute_error": abs(gradient - numerical),
              "group_moments": {"var_A": var_a, "var_B_minus_rA": var_z, "var_mean_score": var_c,
                                "between_context_weight_variance": between,
                                "within_context_weight_variance": within,
                                "identity": "Var(A_group)=between+within/2"},
              "enumerated_batches": rows,
              "exact_rational_nonzero_bias": [exact_log_four_example(g) for g in (1, 4)],
              "constant_reward_check": constant,
              "zero_risk_limit": low_risk,
              "fixed_four_groups_infinite_paths_per_context": {"expected_gradient_limit": context_limit,
                                                               "bias_limit": context_limit - gradient},
              "elapsed_seconds": perf_counter() - started}
    destination = Path(__file__).with_name("grouped_ndu_gradient_checks.json")
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result": str(destination), "true_gradient": gradient,
                      "four_group_mean_estimator": rows[2]["expectation"],
                      "four_group_bias": rows[2]["bias"],
                      "four_group_unbiased_moment_mean": rows[2]["unbiased_moment_gradient_expectation"],
                      "four_group_unbiased_moment_bias": rows[2]["unbiased_moment_gradient_bias"],
                      "sixteen_group_bias": rows[-1]["bias"],
                      "fixed_four_group_infinite_K_bias": context_limit - gradient,
                      "elapsed_seconds": result["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    main()
