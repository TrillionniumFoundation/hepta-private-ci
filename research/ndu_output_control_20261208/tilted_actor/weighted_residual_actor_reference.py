"""Exact residual certificate and double-sample checks, without sampling."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


HORIZON = 3
RATE = F(8, 9)


def stopped(t, state):
    return t == HORIZON or (t == 2 and state == 1)


def edges(t, state):
    alpha, tangent = F(2 + t + state, 8), F(1, 20)
    for action, policy, derivative in ((0, 1 - alpha, -tangent), (1, alpha, tangent)):
        high = F(1 + state, 4) if action == 0 else F(2 + t, 5)
        for child, probability in ((0, 1 - high), (1, high)):
            yield action, child, policy * probability, derivative * probability, derivative / policy


def aggregate(q):
    return 2 * q / (1 + q)


def truth():
    inverse, derivative = {}, {}
    for t in reversed(range(HORIZON + 1)):
        for state in range(2):
            if stopped(t, state):
                inverse[t, state], derivative[t, state] = (F(1) if state == 0 else F(1, 2)), F(0)
                continue
            q = sum(p * inverse[t + 1, child] for _, child, p, _, _ in edges(t, state))
            dq = sum(dp * inverse[t + 1, child] + p * derivative[t + 1, child]
                     for _, child, p, dp, _ in edges(t, state))
            inverse[t, state], derivative[t, state] = aggregate(q), 2 * dq / (1 + q)**2
    return inverse, -derivative[0, 0] / inverse[0, 0]


def physical_occupation():
    occupancy = {(0, 0): F(1)}
    for t in range(HORIZON):
        for state in range(2):
            if stopped(t, state):
                continue
            for _, child, p, _, _ in edges(t, state):
                key = (t + 1, child)
                occupancy[key] = occupancy.get(key, F(0)) + occupancy.get((t, state), F(0)) * p
    return occupancy


def auxiliary_gradient(inverse_critic, cap):
    gradient = {}
    for t in reversed(range(HORIZON + 1)):
        for state in range(2):
            if stopped(t, state):
                gradient[t, state] = F(0)
                continue
            q = sum(p * inverse_critic[t + 1, child] for _, child, p, _, _ in edges(t, state))
            kappa, d = 1 / (1 + q), 1 - q
            alive = kappa if cap is None else kappa - d**cap + (1 - kappa) * (d / 2)**cap
            gradient[t, state] = sum(alive * p * inverse_critic[t + 1, child] / q
                                    * (-score + gradient[t + 1, child])
                                    for _, child, p, _, score in edges(t, state))
    return gradient[0, 0]


def check_profile(name, inverse_critic, inverse, desired, occupancy):
    residuals, errors, risks = {}, {}, {}
    row_checks = pair_outcomes = 0
    for t in range(HORIZON):
        for state in range(2):
            key = (t, state)
            errors[key] = abs(inverse[key] - inverse_critic[key])
            if stopped(t, state):
                assert errors[key] == 0
                residuals[key] = risks[key] = F(0)
                continue
            law = list(edges(t, state))
            q = sum(p * inverse[t + 1, child] for _, child, p, _, _ in law)
            qb = sum(p * inverse_critic[t + 1, child] for _, child, p, _, _ in law)
            x = inverse_critic[key]
            prediction = x / (2 - x)
            residuals[key] = abs(x - aggregate(qb))
            risks[key] = (prediction - qb)**2
            assert residuals[key] <= abs(prediction - qb)
            pair_mean = F(0)
            for _, child_a, pa, _, _ in law:
                for _, child_b, pb, _, _ in law:
                    z = (prediction - inverse_critic[t + 1, child_a]) * (prediction - inverse_critic[t + 1, child_b])
                    assert -F(1, 16) <= z <= F(4, 9)
                    pair_mean += pa * pb * z
                    pair_outcomes += 1
            assert pair_mean == risks[key]
            kappa, kappab = 1 / (1 + q), 1 / (1 + qb)
            live_difference = sum(abs(kappa * p * inverse[t + 1, child] / q
                                      - kappab * p * inverse_critic[t + 1, child] / qb)
                                  for _, child, p, _, _ in law)
            tv = (live_difference + abs(kappa - kappab)) / 2
            next_error = sum(p * abs(inverse[t + 1, child] - inverse_critic[t + 1, child]) for _, child, p, _, _ in law)
            assert tv <= F(16, 9) * next_error
            assert errors[key] <= residuals[key] + RATE * next_error
            row_checks += 1
    weights = {t: t * RATE**(t - 1) for t in range(1, HORIZON)}
    weight_sum = sum(weights.values())
    residual_risk = sum(weights[t] * occupancy.get((t, s), F(0)) * residuals[t, s]
                        for t in weights for s in range(2))
    squared_risk = sum(weights[t] * occupancy.get((t, s), F(0)) * risks[t, s]
                       for t in weights for s in range(2)) / weight_sum
    assert residual_risk**2 <= weight_sum**2 * squared_risk
    score_bound = max(abs(score) for t in range(HORIZON) for s in range(2)
                      if not stopped(t, s) for _, _, _, _, score in edges(t, s))
    cases = []
    for cap in (2, 12):
        actual = auxiliary_gradient(inverse_critic, cap)
        bias = abs(actual - desired)
        absolute_bound = 16 * score_bound * residual_risk + 18 * score_bound / 2**cap
        assert bias <= absolute_bound and bias <= 4 * score_bound
        after_cap_allowance = max(F(0), bias / score_bound - F(18, 2**cap))
        assert after_cap_allowance**2 <= (16 * weight_sum)**2 * squared_risk
        cases.append({"cap": cap, "actual_bias": str(bias), "residual_L1_certificate": str(absolute_bound)})
    return {"profile": name, "row_checks": row_checks, "double_sample_outcomes": pair_outcomes,
            "weighted_residual_L1": str(residual_risk), "time_mixture_squared_risk": str(squared_risk),
            "weight_sum": str(weight_sum), "uniform_scalar_direction_score_bound": str(score_bound), "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    inverse, desired = truth()
    assert auxiliary_gradient(inverse, None) == desired
    occupancy = physical_occupation()
    profiles = []
    for name in ("small_perturbation", "incoherent"):
        critic = {key: x if stopped(*key) else (x * F(1000, 1001) if name == "small_perturbation"
                   else (F(1) if sum(key) % 2 == 0 else F(1, 2))) for key, x in inverse.items()}
        assert all(F(1, 2) <= x <= 1 for x in critic.values())
        profiles.append(check_profile(name, critic, inverse, desired, occupancy))
    prediction, mean = F(4, 5), F(3, 4)
    independent = (prediction - mean)**2
    shared = ((prediction - F(1, 2))**2 + (prediction - 1)**2) / 2
    antithetic = (prediction - F(1, 2)) * (prediction - 1)
    assert (independent, shared, antithetic) == (F(1, 400), F(13, 200), -F(3, 50))
    assert shared - independent == F(1, 16)
    assert (F(3, 4) - F(1, 2)) * (F(3, 4) - 1) == -F(1, 16)
    assert (F(1, 3) - 1)**2 == F(4, 9)
    result = {"schema": "hepta.actor-weighted-residual.exact-reference.v1", "status": "passed",
              "profiles": profiles, "desired_log_utility_gradient": str(desired),
              "pair_dependence": {"iid": str(independent), "shared_latent_conservative": str(shared),
                                  "antithetic_unsafe": str(antithetic), "sharp_Z_range": ["-1/16", "4/9"]},
              "scope": {"neural_calls": 0, "random_draws": 0, "optimizer_updates": 0,
                        "holdout_samples_drawn": 0, "confidence_certificate_issued_for_native": False,
                        "posterior_oracle_qualified": False}}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write("\n")
    print(json.dumps({"status": result["status"], "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "rows": sum(p["row_checks"] for p in profiles),
                      "pair_outcomes": sum(p["double_sample_outcomes"] for p in profiles)}))


if __name__ == "__main__":
    main()
