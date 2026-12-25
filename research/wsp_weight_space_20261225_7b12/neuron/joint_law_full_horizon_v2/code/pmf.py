"""Finite common-controller PMFs; component law never selects the action."""
from collections import defaultdict
from fractions import Fraction as F
from hull_core import action_at, utility


class Replay:
    def __init__(self, compiler, counts):
        self.compiler = compiler
        self.laws = compiler.laws
        self.counts = counts
        self.cache = {}
        self.decisions = {}

    def checked(self, value):
        assert type(value) is F
        assert max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 65536
        self.counts['PMF_checked_Fraction_results'] += 1
        assert self.counts['PMF_checked_Fraction_results'] <= 200000
        return value

    def replay(self, index, depth, theta, component):
        assert component in (0, 1) and type(theta) is F and 0 <= theta <= 1
        key = (index, depth, theta, component)
        self.counts['PMF_node_requests'] += 1
        if key in self.cache:
            self.counts['PMF_cache_hits'] += 1
            return self.cache[key]
        assert len(self.cache) < 4096
        heads = self.compiler.compile(index, depth)
        action, _ = action_at(self.compiler.algebra, heads, theta)
        shared = (index, depth, theta)
        if shared in self.decisions:
            assert self.decisions[shared] == action
        else:
            self.decisions[shared] = action
        row = self.laws[component][index]
        values = defaultdict(F)
        if action == 0:
            values[(-row['fee'], 1)] = F(1)
        elif action in (4, 5):
            win = row['positive'] if action == 5 else 1 - row['positive']
            if win:
                values[(1 - row['fee'], 1)] = win
            if win != 1:
                values[(-1 - row['fee'], 1)] = 1 - win
        else:
            assert depth > 0
            first = self.laws[0][index]['edges'][action]
            second = self.laws[1][index]['edges'][action]
            for (p0, child), (p1, child1) in zip(first, second):
                assert child == child1
                probability = (p0, p1)[component]
                if not probability:
                    self.counts['PMF_zero_component_edges'] += 1
                    continue
                mass = self.checked(theta * p0 + (1 - theta) * p1)
                # An off-prior component is still replayed. Its zero-mass history
                # uses the frozen common-controller completion theta=0.
                posterior = self.checked(theta * p0 / mass) if mass else F(0)
                if not mass:
                    self.counts['PMF_off_prior_histories_completed_as_theta_zero'] += 1
                for (reward, calls), weight in self.replay(child, depth - 1, posterior, component).items():
                    atom = (reward, calls + 1)
                    values[atom] = self.checked(values[atom] + probability * weight)
                self.counts['PMF_positive_component_edges'] += 1
        assert 1 <= len(values) <= 1188
        assert all(0 < p <= 1 and -3 <= reward <= 1 and 1 <= calls <= depth + 1
                   for (reward, calls), p in values.items())
        assert sum(values.values(), F(0)) == 1
        assert len(self.cache) < 4096
        self.cache[key] = dict(values)
        self.counts['PMF_nodes_completed'] += 1
        return self.cache[key]


def mix(first, second, theta, counts):
    values = defaultdict(F)
    for coefficient, distribution in ((theta, first), (1 - theta, second)):
        for atom, probability in distribution.items():
            values[atom] += coefficient * probability
    values = {atom: p for atom, p in values.items() if p}
    assert sum(values.values(), F(0)) == 1
    counts['component_PMF_mixtures_completed'] += 1
    return values


def metrics(values, eta, prior_calls, counts):
    assert type(prior_calls) is int and 0 <= prior_calls <= 4
    assert sum(values.values(), F(0)) == 1
    expected_reward = sum((p * reward for (reward, _), p in values.items()), F(0))
    expected_calls = prior_calls + sum((p * calls for (_, calls), p in values.items()), F(0))
    losses = sorted({-reward for reward, _ in values})
    tail = min(threshold + 20 * sum((p * max(-reward - threshold, F(0))
                for (reward, _), p in values.items()), F(0)) for threshold in losses)
    fixed_eta = sum((p * utility(reward, eta) for (reward, _), p in values.items()), F(0))
    fixed_eta -= F(1, 100) * expected_calls + F(1, 4) * eta
    objective = expected_reward - F(1, 4) * tail - F(1, 100) * expected_calls
    assert objective >= fixed_eta
    assert 1 <= expected_calls <= 7
    counts['finite_CVaR_threshold_evaluations'] += len(losses)
    counts['PMF_metrics_completed'] += 1
    return dict(mean=expected_reward, calls=expected_calls, CVaR95=tail,
                research_J=objective, fixed_eta_lower_bound=fixed_eta,
                eta_gap=objective - fixed_eta, prefix_calls=prior_calls)
