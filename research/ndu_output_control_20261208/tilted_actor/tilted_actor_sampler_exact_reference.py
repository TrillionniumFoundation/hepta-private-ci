"""Pure Fraction checks of the killed tilted actor sampler and new bounds.

No generator, neural library, random draw, or optimizer is called. Finite
probability propagation is independent of the closed-form cap expressions.
"""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def total_variation(left, right):
    assert sum(left) == sum(right) == 1
    return sum((abs(a - b) for a, b in zip(left, right, strict=True)), F(0)) / 2


def capped_race(a, accepted_weights, cap):
    """Propagate all finite probability mass through the two phase automaton."""
    p = sum(accepted_weights)
    assert 0 < a <= 1 and 0 < p <= 1 and cap >= 1
    race, alive = F(1), F(0)
    edges, killed, proposals = [F(0)] * len(accepted_weights), F(0), F(0)
    for _ in range(cap):
        proposals += race + alive
        alive += a * race
        race *= 1 - a
        killed += p * race
        for j, weight in enumerate(accepted_weights):
            edges[j] += weight * alive
        race *= 1 - p
        alive *= 1 - p
    timeout = race + alive
    killed += timeout
    assert sum(edges) + killed == 1
    return tuple(edges), killed, proposals, timeout


def check_full_kernel_tv():
    checked = 0
    for z in (F(1), F(5, 4), F(2), F(4), F(16)):
        low, high = 1 / z, z
        bound = (z - 1) / (z + 1)
        for numerator in range(21):
            high_mass = F(numerator, 20)
            mean = (1 - high_mass) * low + high_mass * high
            for c in (F(0), F(1, 100), F(1, 10), F(1, 4), F(1, 2), F(1), F(2), F(4), F(10), F(100)):
                kappa = 1 / (1 + c)
                approximate = 1 / (1 + c * mean)
                original = (kappa * (1 - high_mass), kappa * high_mass, 1 - kappa)
                changed = (approximate * (1 - high_mass) * low / mean,
                           approximate * high_mass * high / mean, 1 - approximate)
                assert total_variation(original, changed) <= bound
                checked += 1
    extremizers = []
    for z in (F(2), F(4), F(16)):
        high_mass = 1 / (1 + z)
        original = (1 - high_mass, high_mass, F(0))
        changed = ((1 - high_mass) / z, high_mass * z, F(0))
        tv = total_variation(original, changed)
        assert tv == (z - 1) / (z + 1)
        extremizers.append({"exp_epsilon": str(z), "high_ratio_mass": str(high_mass), "TV": str(tv), "i": "0"})
    return {"exact_endpoint_grid_cases": checked, "sharp_extremizers": extremizers,
            "bound": "tanh(epsilon/2) for the COMPLETE live-plus-kill transition"}


def check_shared_cap():
    checked, rows = 0, []
    for a in (F(1), F(3, 4), F(1, 2), F(1, 4), F(1, 17)):
        for p in (F(1), F(4, 5), F(1, 2), F(1, 17)):
            b, d = 1 - a, 1 - p
            kappa = a / (1 - b * d)
            tilt = (F(1, 3), F(2, 3))
            for cap in (1, 2, 3, 12):
                edges, kill, cost, timeout = capped_race(a, tuple(p * w for w in tilt), cap)
                alive = sum(edges)
                closed = kappa - d**cap + (1 - kappa) * (b * d)**cap
                assert alive == closed and kill == 1 - closed
                assert tuple(edge / alive for edge in edges) == tilt
                exact_loss = d**cap - (1 - kappa) * (b * d)**cap
                full = tuple(kappa * w for w in tilt) + (1 - kappa,)
                assert total_variation(full, edges + (kill,)) == exact_loss <= d**cap
                assert cost == (1 - d**cap) / p <= 1 / p and cost <= cap
                assert timeout == d**cap
                checked += 1
                if (a, p, cap) in ((F(1, 2), F(1, 2), 3), (F(1), F(1, 17), 12), (F(1, 17), F(1), 1)):
                    rows.append({"a": str(a), "p": str(p), "cap": cap, "kappa": str(kappa),
                                 "capped_alive": str(alive), "exact_TV_loss": str(exact_loss),
                                 "expected_proposals": str(cost), "timeout_mass": str(timeout)})
    return {"exact_finite_automaton_cases": checked, "examples": rows,
            "successor_conditional_law_unchanged": True, "hard_proposals_per_step": "R"}


def check_actor_reward():
    rows = []
    for policy_high in (F(1, 5), F(2, 5), F(4, 5)):
        q = 1 - policy_high / 2
        tilt = ((1 - policy_high) / q, policy_high / (2 * q))
        scores = (-1 / (1 - policy_high), 1 / policy_high)
        for instant in (F(0), F(1, 2), F(2)):
            beta = F(1, 2)
            value = instant + beta / q
            kappa = beta / (q * value)
            exact_derivative = beta / (2 * q * q * value)
            alive_edge_reward = -kappa * sum((p * score for p, score in zip(tilt, scores, strict=True)), F(0))
            assert alive_edge_reward == exact_derivative
            wrong_ignore_kill = -sum((p * score for p, score in zip(tilt, scores, strict=True)), F(0))
            assert (wrong_ignore_kill == exact_derivative) == (instant == 0)
            rows.append({"policy_high": str(policy_high), "i": str(instant), "value": str(value),
                         "correct_log_value_derivative": str(exact_derivative),
                         "incorrect_reward_ignoring_kill": str(wrong_ignore_kill)})
    return {"exact_binary_actor_cases": len(rows), "examples": rows,
            "only_alive_returned_edge_receives_negative_policy_score": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = {"schema": "hepta.tilted-actor-sampler.exact-reference.v1", "status": "passed",
              "full_transition_TV": check_full_kernel_tv(), "shared_total_cap": check_shared_cap(),
              "actor_score_reward": check_actor_reward(),
              "scope": {"neural_calls": 0, "random_draws": 0, "optimizer_updates": 0,
                        "native_critic_certificate": False, "native_score_moment_certificate": False}}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, sort_keys=True, indent=2); out.write("\n")
    print(json.dumps({"status": result["status"], "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
                      "TV_cases": 1050, "cap_cases": 80, "actor_cases": 9}))


if __name__ == "__main__":
    main()
