"""Exact prefix-density and moment-transfer checks; no neural or random calls."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


HORIZON = 3


def original_edges(t, state):
    alpha = F(2 + t + state, 8)
    for action, policy in ((0, 1 - alpha), (1, alpha)):
        high = F(1 + state, 4) if action == 0 else F(2 + t, 5)
        for successor, probability in ((0, 1 - high), (1, high)):
            yield action, successor, policy * probability


def backward_value():
    value = {(HORIZON, 0): F(1), (HORIZON, 1): F(2)}
    for t in reversed(range(HORIZON)):
        for state in range(2):
            q = sum(p / value[t + 1, child] for _, child, p in original_edges(t, state))
            value[t, state] = F(1, 2) + F(1, 2) / q
            assert 1 <= value[t, state] <= F(3, 2)
    return value


def row(t, state, continuation):
    q = sum(p / continuation[t + 1, child] for _, child, p in original_edges(t, state))
    current = F(1, 2) + F(1, 2) / q
    kappa = 1 / (1 + q)
    live = {(a, child): kappa * p / (q * continuation[t + 1, child])
            for a, child, p in original_edges(t, state)}
    assert sum(live.values()) == kappa <= F(2, 3)
    ratio = current / continuation[t, state]
    gamma = 2 * kappa * kappa * ratio
    # R=2 total-proposal cap. Previous independent sampler reference validates
    # this closed form against every finite race/alive transition.
    p_accept, race_a = q, F(1, 2)
    d, b = 1 - p_accept, 1 - race_a
    capped_alive = kappa - d**2 + (1 - kappa) * (b * d)**2
    assert 0 <= capped_alive <= kappa
    return live, kappa, current, gamma, capped_alive / kappa


def linear_actor_score_square(t, state, action):
    """Exact score norm for all weights/biases of a two-action linear softmax."""
    alpha = F(2 + t + state, 8)
    policy = (1 - alpha, alpha)
    residual = tuple(F(int(action == a)) - policy[a] for a in range(2))
    features_squared = F((state + 1)**2 + (t + 2)**2)
    norm = sum(r * r for r in residual) * (features_squared + 1)
    assert norm <= 2 * (features_squared + 1)
    return norm


def check_profile(name, continuation, exact):
    rows = {(t, s): row(t, s, continuation) for t in range(HORIZON) for s in range(2)}
    # physical mass, direct auxiliary mass, capped mass, telescoping product
    frontier = [(0, F(1), F(1), F(1), F(1))]
    checked, results, gamma_product = 0, [], F(1)
    for t in range(HORIZON):
        gamma_product *= max(rows[t, s][3] for s in range(2))
        following = []
        physical_moment = auxiliary_moment = capped_moment = F(0)
        maximum_density = F(0)
        for state, physical, auxiliary, capped, product in frontier:
            live, kappa, current, gamma, cap_ratio = rows[t, state]
            if name == "exact":
                assert current == exact[t, state]
                assert gamma == 2 * kappa * kappa <= F(8, 9)
            for action, child, original_probability in original_edges(t, state):
                p = physical * original_probability
                q = auxiliary * live[action, child]
                capped_q = capped * live[action, child] * cap_ratio
                product_next = product * gamma
                density = continuation[0, 0] / continuation[t + 1, child] * product_next
                assert q == p * density and 0 <= capped_q <= q
                if name == "exact":
                    assert density <= exact[0, 0] * F(8, 9)**(t + 1)
                assert density <= continuation[0, 0] * gamma_product
                score_square = linear_actor_score_square(t, state, action)
                physical_moment += p * score_square
                auxiliary_moment += q * score_square
                capped_moment += capped_q * score_square
                maximum_density = max(maximum_density, density)
                following.append((child, p, q, capped_q, product_next))
                checked += 1
        assert sum(p for _, p, _, _, _ in following) == 1
        assert capped_moment <= auxiliary_moment <= maximum_density * physical_moment
        results.append({"edge_count": t + 1, "maximum_live_prefix_density": str(maximum_density),
                        "physical_score_second_moment": str(physical_moment),
                        "tilted_score_second_moment": str(auxiliary_moment),
                        "capped_score_second_moment": str(capped_moment),
                        "gamma_product_upper": str(gamma_product)})
        frontier = following
    return {"profile": name, "prefix_checks": checked, "moments": results,
            "maximum_gamma": str(max(data[3] for data in rows.values()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    exact = backward_value()
    incoherent = {state: (F(1) if sum(state) % 2 == 0 else F(2)) for state in exact}
    # Known terminal values stay exact; only nonterminal critic values differ.
    incoherent.update({(HORIZON, s): exact[HORIZON, s] for s in range(2)})
    profiles = [check_profile("exact", exact, exact), check_profile("incoherent", incoherent, exact)]
    # Bounded critic values alone do not force gamma <= 1.
    local_parent, local_children = F(1), F(2)
    local_q = 1 / local_children
    local_aggregate = F(1, 2) + F(1, 2) / local_q
    local_kappa = 1 / (1 + local_q)
    local_gamma = 2 * local_kappa**2 * local_aggregate / local_parent
    assert local_gamma == F(4, 3) > 1
    result = {"schema": "hepta.tilted-actor.moment-transfer.exact-reference.v1", "status": "passed",
              "prefix_checks": sum(item["prefix_checks"] for item in profiles), "profiles": profiles,
              "positive_bounded_critic_is_not_Bellman_consistency": {"parent_V": "1", "child_V": "2", "gamma": "4/3"},
              "scope": {"neural_calls": 0, "random_draws": 0, "optimizer_updates": 0,
                        "native_state_or_wall_clock_moments_measured": False,
                        "conditional_on_survival_moment_claimed": False}}
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, sort_keys=True, indent=2)
        out.write("\n")
    print(json.dumps({"status": result["status"], "prefix_checks": result["prefix_checks"],
                      "result_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == "__main__":
    main()
