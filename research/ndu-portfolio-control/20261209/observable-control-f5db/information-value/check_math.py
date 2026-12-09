"""Independent finite witnesses for the analytic bound and mean-test direction."""

from fractions import Fraction as F
import itertools
import json
import math
from pathlib import Path

from replay import RANGE, TAIL_ALPHA, betting_capital, g, mean_upper


def witness(outcomes, probabilities):
    means = [[sum(row[a] for row in conditional) / len(conditional) for a in (0, 1)]
             for conditional in outcomes]
    q = [[g(z, F(1, 4)) for z in row] for row in means]
    policies = list(itertools.product((0, 1), repeat=len(q)))
    values = [sum(p * row[a] for p, row, a in zip(probabilities, q, policy, strict=True))
              for policy in policies]
    dynamic = min(values)
    static = min(values[policies.index((0,) * len(q))], values[policies.index((1,) * len(q))])
    delta = [row[1] - row[0] for row in q]
    identity = (sum(p * abs(d) for p, d in zip(probabilities, delta, strict=True))
                - abs(sum(p * d for p, d in zip(probabilities, delta, strict=True)))) / 2
    positive = sum(p * sum(max(pair[1] - pair[0], F(0)) for pair in conditional) / len(conditional)
                   for p, conditional in zip(probabilities, outcomes, strict=True))
    negative = sum(p * sum(max(pair[0] - pair[1], F(0)) for pair in conditional) / len(conditional)
                   for p, conditional in zip(probabilities, outcomes, strict=True))
    utility_gap = 1 / dynamic - 1 / static
    assert static - dynamic == identity and 0 <= utility_gap <= 4 * min(positive, negative)
    assert (utility_gap > 0) == (min(delta) < 0 < max(delta))
    # Every rational constant mixture belongs to the original whole static family.
    for p_audio in (F(0), F(1, 3), F(1, 2), F(1)):
        mixture = sum(p * g((1 - p_audio) * z[0] + p_audio * z[1], F(1, 4))
                      for p, z in zip(probabilities, means, strict=True))
        assert 1 / dynamic - 1 / mixture <= 4 * (p_audio * positive + (1 - p_audio) * negative)
    return utility_gap


def main():
    count = 0
    for terminal in itertools.product((F(1, 2), F(3, 4), F(1)), repeat=4):
        outcomes = [[terminal[:2]], [terminal[2:]]]
        witness(outcomes, (F(1, 3), F(2, 3)))
        count += 1
    revealed = witness([[(F(1, 2), F(1))], [(F(1), F(1, 2))]], (F(1, 2), F(1, 2)))
    hidden = witness([[(F(1, 2), F(1)), (F(1), F(1, 2))]], (F(1),))
    assert revealed == F(9, 14) and hidden == 0
    rejection_probabilities = []
    for n, p in itertools.product((4, 8, 16), (F(1, 4), F(1, 2), F(3, 4))):
        probability = F(0)
        for k in range(n + 1):
            values = [RANGE] * k + [F(0)] * (n - k)
            if betting_capital(values, RANGE * p) >= 1 / TAIL_ALPHA:
                probability += math.comb(n, k) * p**k * (1 - p)**(n - k)
        assert probability <= TAIL_ALPHA
        rejection_probabilities.append({"n": n, "p": str(p), "rejection_probability": str(probability)})
    assert mean_upper([RANGE] * 8)["upper"] == RANGE
    assert mean_upper([F(0)] * 8)["upper"] < RANGE
    result = {"exact_action_enumeration_cases": count, "same_terminal_pairs_information_counterexample": {
        "revealed_advantage": str(revealed), "hidden_advantage": str(hidden)},
        "exact_bounded_Bernoulli_rejection_probabilities": rejection_probabilities,
        "status": "passed", "finite_witnesses_are_not_the_continuous_proof": True}
    output = Path(__file__).with_name("MATH_CHECK.json")
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
