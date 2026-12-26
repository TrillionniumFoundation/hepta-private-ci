"""Independent Cartesian policy-tree and normalized-Bayes reference."""
from fractions import Fraction as F
from itertools import product


def checked(value, counts):
    assert type(value) is F
    assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 65536
    counts['reference_checked_results'] += 1
    assert counts['reference_checked_results'] <= 2000000
    return value


def reward_utility(reward, eta):
    excess = -reward - eta
    return reward if excess <= 0 else reward - 5 * excess


class Reference:
    def __init__(self, laws, eta, call_cost, counts):
        self.laws = laws
        self.eta = eta
        self.call_cost = call_cost
        self.counts = counts
        self.tree_cache = {}
        self.bayes_cache = {}

    def terminal_pair(self, index, action):
        answer = []
        for nodes in self.laws:
            row = nodes[index]
            if action == 0:
                value = reward_utility(-row['fee'], self.eta)
            else:
                positive = row['positive']
                returns = ((positive, 1 - row['fee']), (1 - positive, -1 - row['fee'])) if action == 5 else ((positive, -1 - row['fee']), (1 - positive, 1 - row['fee']))
                value = sum((weight * reward_utility(reward, self.eta) for weight, reward in returns), F(0))
            answer.append(checked(value - self.call_cost, self.counts))
        return tuple(answer)

    def trees(self, index, depth):
        key = (index, depth)
        self.counts['reference_tree_requests'] += 1
        if key in self.tree_cache:
            return self.tree_cache[key]
        assert 0 <= depth <= 2 and len(self.tree_cache) < 64
        answer = {action: (self.terminal_pair(index, action),) for action in (0, 4, 5)}
        if depth:
            for action, edges in self.laws[0][index]['edges'].items():
                alternatives = []
                for _, child in edges:
                    sub = self.trees(child, depth - 1)
                    alternatives.append(tuple(sorted({vector for vectors in sub.values() for vector in vectors})))
                product_size = 1
                for values in alternatives:
                    product_size *= len(values)
                assert product_size <= 4096
                vectors = []
                for choice in product(*alternatives):
                    value = []
                    for law in range(2):
                        continuation = sum((probability * selected[law] for (probability, _), selected in zip(self.laws[law][index]['edges'][action], choice)), F(0))
                        value.append(checked(continuation - self.call_cost, self.counts))
                    vectors.append(tuple(value))
                    self.counts['reference_cartesian_policy_vectors'] += 1
                    assert self.counts['reference_cartesian_policy_vectors'] <= 20000
                answer[action] = tuple(sorted(set(vectors)))
        assert sum(len(x) for x in answer.values()) <= 4096
        assert len(self.tree_cache) < 64
        self.tree_cache[key] = answer
        self.counts['reference_tree_nodes_completed'] += 1
        return answer

    def bayes(self, index, depth, theta):
        assert type(theta) is F and 0 <= theta <= 1
        key = (index, depth, theta)
        self.counts['normalized_Bayes_requests'] += 1
        if key in self.bayes_cache:
            self.counts['normalized_Bayes_cache_hits'] += 1
            return self.bayes_cache[key]
        assert len(self.bayes_cache) < 8192
        left, right = (nodes[index] for nodes in self.laws)
        assert left['fee'] == right['fee']
        fee = left['fee']
        marginal_positive = checked(theta * left['positive'] + (1 - theta) * right['positive'], self.counts)
        low = reward_utility(-1 - fee, self.eta)
        high = reward_utility(1 - fee, self.eta)
        answer = {0: checked(reward_utility(-fee, self.eta) - self.call_cost, self.counts),
                  4: checked((1 - marginal_positive) * high + marginal_positive * low - self.call_cost, self.counts),
                  5: checked(marginal_positive * high + (1 - marginal_positive) * low - self.call_cost, self.counts)}
        if depth:
            for action in left['edges']:
                total = -self.call_cost
                probabilities = F(0)
                for (p0, child), (p1, child1) in zip(left['edges'][action], right['edges'][action]):
                    assert child == child1
                    probability = checked(theta * p0 + (1 - theta) * p1, self.counts)
                    probabilities += probability
                    if probability:
                        posterior = checked(theta * p0 / probability, self.counts)
                        scores = self.bayes(child, depth - 1, posterior)
                        total = checked(total + probability * max(scores.values()), self.counts)
                        self.counts['normalized_Bayes_positive_branches'] += 1
                    else:
                        self.counts['normalized_Bayes_zero_branches'] += 1
                assert probabilities == 1
                answer[action] = total
        assert len(self.bayes_cache) < 8192
        self.bayes_cache[key] = answer
        self.counts['normalized_Bayes_nodes_completed'] += 1
        return answer
