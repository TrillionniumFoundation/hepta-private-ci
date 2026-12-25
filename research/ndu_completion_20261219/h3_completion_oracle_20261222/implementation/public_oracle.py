"""Completion viability precedes affine value; the returned policy is replayed."""
from dataclasses import dataclass
from fractions import Fraction as F


@dataclass(frozen=True)
class Solution:
    value: F
    policy: tuple
    tied_actions: tuple


class Oracle:
    def __init__(self, profile):
        self.profile = profile
        self.feasibility, self.values = {}, {}

    def safe(self, node, action):
        if action.stop and node.mask != 3:
            return False
        for o in action.outcomes:
            if o.probability == 0:
                continue
            if o.duration > node.remaining or any(c > b for c, b in zip(o.charge, node.budget)):
                return False
            if not self.viable(o.child):
                return False
        return True

    def viable(self, key):
        if key not in self.feasibility:
            n = self.profile.nodes[key]
            if n.remaining < 0 or any(b < 0 for b in n.budget):
                result = False
            elif n.committed:
                result = True
            else:
                result = any(self.safe(n, a) for a in n.actions)
            self.feasibility[key] = result
        return self.feasibility[key]

    def solve(self, key=None):
        key = self.profile.root if key is None else key
        if key in self.values:
            return self.values[key]
        n = self.profile.nodes[key]
        if not self.viable(key):
            result = None
        elif n.committed:
            result = Solution(self.profile.beta**n.remaining*n.payoff, (), ())
        else:
            candidates = []
            for a in n.actions:
                if not self.safe(n, a):
                    continue
                value, policy = F(0), {n.key: a.name}
                for o in a.outcomes:
                    if o.probability == 0:
                        continue
                    child = self.solve(o.child)
                    assert child is not None
                    value += o.probability*(o.flow+self.profile.beta**o.duration*child.value)
                    for child_key, selected in child.policy:
                        assert policy.setdefault(child_key, selected) == selected
                candidates.append((a.name, value, tuple(sorted(policy.items()))))
            best = max(value for _, value, _ in candidates)
            chosen = next(row for row in candidates if row[1] == best)
            result = Solution(best, chosen[2], tuple(name for name, value, _ in candidates if value == best))
        self.values[key] = result
        return result


def replay_witness(profile, solution):
    """Selected-policy paths give value and costs together; no mixed extrema."""
    assert solution is not None
    policy = dict(solution.policy)
    assert len(policy) == len(solution.policy)
    root = profile.nodes[profile.root]
    zero = tuple(F(0) for _ in root.budget)
    stack = [(profile.root, F(1), F(1), F(0), zero, ())]
    leaves, used = [], set()
    while stack:
        key, mass, discount, paid_flow, charges, path = stack.pop()
        node = profile.nodes[key]
        assert node.remaining >= 0 and all(x >= 0 for x in node.budget)
        if node.committed:
            assert node.mask == 3
            value = paid_flow+discount*profile.beta**node.remaining*node.payoff
            leaves.append(dict(probability=mass, value=value, charges=charges,
                               remaining_budget=node.budget, remaining_h=node.remaining, path=path))
            continue
        assert key in policy
        action = next((a for a in node.actions if a.name == policy[key]), None)
        assert action is not None and (not action.stop or node.mask == 3)
        used.add(key)
        for o in reversed(action.outcomes):
            if o.probability == 0:
                continue
            assert o.duration <= node.remaining and all(c <= b for c, b in zip(o.charge, node.budget))
            next_charges = tuple(x+y for x, y in zip(charges, o.charge))
            stack.append((o.child, mass*o.probability, discount*profile.beta**o.duration,
                          paid_flow+discount*o.flow, next_charges, path+((key, action.name, o.receipt),)))
    assert used == set(policy)
    assert sum((x['probability'] for x in leaves), F(0)) == 1
    value = sum((x['probability']*x['value'] for x in leaves), F(0))
    assert value == solution.value
    expected = tuple(sum((x['probability']*x['charges'][i] for x in leaves), F(0)) for i in range(len(zero)))
    worst = tuple(max(x['charges'][i] for x in leaves) for i in range(len(zero)))
    return dict(value=value, policy=solution.policy, leaves=leaves,
                expected_charge=expected, componentwise_worst_charge=worst)
