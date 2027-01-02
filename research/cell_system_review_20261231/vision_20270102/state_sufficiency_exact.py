"""Exact finite-state checks for Cell state abstraction and model migration.

All inputs below are declared mathematical fixtures. No task, training, native
execution, production state, or empirical generalization is represented.
"""

from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path


def solve(matrix, vector):
    rows = [list(row) + [value] for row, value in zip(matrix, vector)]
    for col in range(len(rows)):
        pivot = next(i for i in range(col, len(rows)) if rows[i][col])
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        rows[col] = [value / divisor for value in rows[col]]
        for row in range(len(rows)):
            if row != col:
                factor = rows[row][col]
                rows[row] = [x - factor * y for x, y in zip(rows[row], rows[col])]
    return tuple(row[-1] for row in rows)


def value(rewards, transitions, policy, gamma):
    size = len(rewards)
    matrix = [
        [F(i == j) - gamma * transitions[i][policy[i]][j] for j in range(size)]
        for i in range(size)
    ]
    return solve(matrix, [rewards[i][policy[i]] for i in range(size)])


def optimum(rewards, transitions, gamma):
    candidates = [
        (policy, value(rewards, transitions, policy, gamma))
        for policy in product(range(2), repeat=len(rewards))
    ]
    best = tuple(max(values[i] for _, values in candidates) for i in range(len(rewards)))
    policy = next(policy for policy, values in candidates if values == best)
    return policy, best


def contrast_examples():
    correlated = (F(1, 2), F(0), F(0), F(1, 2))
    anticorrelated = (F(0), F(1, 2), F(1, 2), F(0))

    def marginals(belief):
        return (belief[2] + belief[3], belief[1] + belief[3])

    assert marginals(correlated) == marginals(anticorrelated) == (F(1, 2), F(1, 2))
    equal_probability = lambda belief: belief[0] + belief[3]
    assert equal_probability(correlated) == 1
    assert equal_probability(anticorrelated) == 0
    contrasts = []
    for prior in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
        best_without_context = max(prior, 1 - prior)
        regret = 1 - best_without_context
        assert regret == min(prior, 1 - prior)
        contrasts.append({
            "context_probability": str(prior),
            "joint_utility": "1",
            "best_marginal_only_utility": str(best_without_context),
            "regret": str(regret),
        })

    # A and B are distinct single-symbol histories. Their old posterior and
    # sequence length coincide, but their new-model posteriors do not.
    old_z1 = (F(2, 5), F(2, 5), F(1, 5))
    old_z0 = (F(1, 5), F(1, 5), F(3, 5))
    new_z1 = (F(1, 2), F(3, 10), F(1, 5))
    new_z0 = (F(1, 5), F(2, 5), F(2, 5))
    for distribution in (old_z1, old_z0, new_z1, new_z0):
        assert sum(distribution) == 1
    posterior = lambda first, second, symbol: first[symbol] / (first[symbol] + second[symbol])
    old = tuple(posterior(old_z1, old_z0, i) for i in range(2))
    new = tuple(posterior(new_z1, new_z0, i) for i in range(2))
    assert old == (F(2, 3), F(2, 3))
    assert new == (F(5, 7), F(3, 7))
    return {
        "same_marginals": ["1/2", "1/2"],
        "joint_contrasts": contrasts,
        "migration": {
            "history_lengths": [1, 1],
            "old_posteriors": [str(x) for x in old],
            "new_posteriors": [str(x) for x in new],
            "old_likelihood_z1": [str(x) for x in old_z1],
            "old_likelihood_z0": [str(x) for x in old_z0],
            "new_likelihood_z1": [str(x) for x in new_z1],
            "new_likelihood_z0": [str(x) for x in new_z0],
        },
    }


def abstraction_checks():
    perturbations = (F(-1, 4), F(-1, 8), F(0), F(1, 8), F(1, 4))
    gammas = (F(1, 2), F(3, 4))
    probabilities = (F(1, 4), F(3, 4))
    abstract_rewards = ((F(0), F(1, 4)), (F(1, 2), F(0)))
    mapping = (0, 0, 1)
    max_value_error = F(0)
    max_policy_regret = F(0)
    max_bound_ratio = F(0)
    positive_regret = 0
    exact_models = 0
    exact_policy_equalities = 0
    records = []
    for gamma, qa, qb, reward_delta, probability_delta in product(
        gammas, probabilities, probabilities, perturbations, perturbations
    ):
        abstract_transitions = (
            ((1 - qa, qa), (1 - qb, qb)),
            ((F(0), F(1)), (F(0), F(1))),
        )
        rewards = (
            abstract_rewards[0],
            (reward_delta, F(1, 4) - reward_delta),
            abstract_rewards[1],
        )
        transitions = []
        for state in range(2):
            row = []
            for action, q in enumerate((qa, qb)):
                change = probability_delta if action == 0 else -probability_delta
                probability = q + (change if state == 1 else 0)
                assert 0 <= probability <= 1
                row.append(((1 - probability) / 2, (1 - probability) / 2, probability))
            transitions.append(tuple(row))
        transitions.append(((F(0), F(0), F(1)), (F(0), F(0), F(1))))
        reward_error = max(
            abs(rewards[s][a] - abstract_rewards[mapping[s]][a])
            for s in range(3) for a in range(2)
        )
        transition_error = max(
            sum(abs(
                sum(transitions[s][a][j] for j in range(3) if mapping[j] == z)
                - abstract_transitions[mapping[s]][a][z]
            ) for z in range(2)) / 2
            for s in range(3) for a in range(2)
        )
        assert reward_error == abs(reward_delta)
        assert transition_error == abs(probability_delta)
        assert max(abs(x) for row in rewards for x in row) <= F(1, 2)
        abstract_policy, abstract_value = optimum(abstract_rewards, abstract_transitions, gamma)
        _, full_value = optimum(rewards, transitions, gamma)
        lifted_policy = tuple(abstract_policy[z] for z in mapping)
        lifted_value = value(rewards, transitions, lifted_policy, gamma)
        error = max(abs(full_value[s] - abstract_value[mapping[s]]) for s in range(3))
        regret = max(full_value[s] - lifted_value[s] for s in range(3))
        bound = reward_error / (1 - gamma) + gamma * transition_error / (1 - gamma) ** 2
        assert error <= bound
        assert 0 <= regret <= 2 * bound
        if bound:
            max_bound_ratio = max(max_bound_ratio, error / bound)
        else:
            exact_models += 1
            for policy in product(range(2), repeat=2):
                abstract = value(abstract_rewards, abstract_transitions, policy, gamma)
                lifted = value(rewards, transitions, tuple(policy[z] for z in mapping), gamma)
                assert lifted == tuple(abstract[z] for z in mapping)
                exact_policy_equalities += 1
        positive_regret += int(regret > 0)
        max_value_error = max(max_value_error, error)
        max_policy_regret = max(max_policy_regret, regret)
        records.append({
            "gamma": str(gamma), "qa": str(qa), "qb": str(qb),
            "reward_delta": str(reward_delta), "probability_delta": str(probability_delta),
            "value_error": str(error), "policy_regret": str(regret), "bound": str(bound),
        })
    assert len(records) == 200
    assert exact_models == 8 and exact_policy_equalities == 32
    return {
        "models": len(records), "full_states": 3, "abstract_states": 2, "actions": 2,
        "mapping": list(mapping), "reward_bound": "1/2",
        "exact_models": exact_models, "exact_policy_equalities": exact_policy_equalities,
        "positive_regret_models": positive_regret,
        "maximum_value_error": str(max_value_error),
        "maximum_policy_regret": str(max_policy_regret),
        "maximum_value_error_to_bound_ratio": str(max_bound_ratio),
        "records": records,
    }


def main():
    result = {
        "schema": "hepta-cell-state-sufficiency-exact-v1",
        "scope": "finite rational fixtures; not agent or training performance",
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "contrasts": contrast_examples(),
        "abstraction": abstraction_checks(),
        "actual_agent_episodes": 0,
        "model_parameter_updates": 0,
        "production_adoptions": 0,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
