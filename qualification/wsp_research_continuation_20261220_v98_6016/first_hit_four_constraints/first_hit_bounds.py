"""Exact finite-DAG reference for one-sided first-disagreement bounds.

Terminal fields include the complete fee/history contract. This module has no
model, optimizer, network, native-HIA, or checkpoint interface.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import heapq

ZERO = F(0)
ONE = F(1)


def exact(value):
    if isinstance(value, bool) or not isinstance(value, (int, F)):
        raise ValueError('only integers and exact rational inputs')
    value = F(value)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 16384:
        raise ValueError('bounded rational arithmetic inputs')
    return value


@dataclass(frozen=True)
class Terminal:
    reward: F
    completion: F
    cost: F


@dataclass(frozen=True)
class Decision:
    actions: dict


class Graph:
    def __init__(self, nodes, roots):
        if not 1 <= len(nodes) <= 2048:
            raise ValueError('bounded nonempty finite graph')
        self.nodes = dict(nodes)
        self.roots = {key: exact(prob) for key, prob in roots.items()}
        if not self.roots or sum(self.roots.values()) != ONE:
            raise ValueError('normalized initial mixture')
        if any(k not in nodes or p <= 0 for k, p in self.roots.items()):
            raise ValueError('positive root mass on known nodes')
        incoming = {key: 0 for key in nodes}
        successors = {key: [] for key in nodes}
        edge_count = 0
        for key, node in nodes.items():
            if not isinstance(key, str):
                raise ValueError('string node identifiers')
            if isinstance(node, Terminal):
                reward, completion, cost = (exact(x) for x in (node.reward, node.completion, node.cost))
                if not 0 <= completion <= 1 or cost < 0:
                    raise ValueError('valid completion and nonnegative full cost')
                self.nodes[key] = Terminal(reward, completion, cost)
            elif isinstance(node, Decision):
                if not node.actions:
                    raise ValueError('nonempty legal action set')
                actions = {}
                for action, edges in node.actions.items():
                    if isinstance(action, bool) or not isinstance(action, int) or action < 0:
                        raise ValueError('nonnegative integer action identifier')
                    rows = tuple((exact(p), target) for p, target in edges)
                    if not rows or sum(p for p, _ in rows) != ONE:
                        raise ValueError('normalized conditional transition')
                    for p, target in rows:
                        if p <= 0 or target not in nodes:
                            raise ValueError('positive edge to known node')
                        incoming[target] += 1
                        successors[key].append(target)
                        edge_count += 1
                    actions[action] = rows
                self.nodes[key] = Decision(actions)
            else:
                raise ValueError('unknown node representation')
        if edge_count > 16384:
            raise ValueError('bounded transition count')
        ready = [k for k, n in incoming.items() if n == 0]
        heapq.heapify(ready)
        order = []
        while ready:
            key = heapq.heappop(ready)
            order.append(key)
            for target in successors[key]:
                incoming[target] -= 1
                if incoming[target] == 0:
                    heapq.heappush(ready, target)
        if len(order) != len(nodes):
            raise ValueError('cycles require explicit finite-horizon expansion')
        self.order = tuple(order)


def weighted(edges, values):
    return tuple(sum((p * values[target][j] for p, target in edges), ZERO) for j in range(4))


def continuation_tables(graph, teacher, eta):
    eta = exact(eta)
    values, low, high, action_low, action_high = {}, {}, {}, {}, {}
    for key in reversed(graph.order):
        node = graph.nodes[key]
        if isinstance(node, Terminal):
            row = (node.reward, node.completion, node.cost, max(ZERO, -node.reward-eta))
            values[key] = low[key] = high[key] = row
            continue
        selected = teacher[key]
        if selected not in node.actions:
            raise ValueError('teacher action is legal')
        values[key] = weighted(node.actions[selected], values)
        lower = {a: weighted(edges, low) for a, edges in node.actions.items()}
        upper = {a: weighted(edges, high) for a, edges in node.actions.items()}
        low[key] = tuple(min(row[j] for row in lower.values()) for j in range(4))
        high[key] = tuple(max(row[j] for row in upper.values()) for j in range(4))
        action_low[key], action_high[key] = lower, upper
    return values, action_low, action_high


def first_hit_bounds(graph, teacher, candidate, eta, beta):
    """Candidate is queried only on the common, not-yet-diverged prefix."""
    eta, beta = exact(eta), exact(beta)
    if not 0 < beta <= 1:
        raise ValueError('tail probability in (0,1]')
    values, lower, upper = continuation_tables(graph, teacher, eta)
    alive = dict(graph.roots)
    first = {}
    deltas = [ZERO, ZERO, ZERO, ZERO]
    candidate_queries = []
    surviving_terminal = ZERO
    for key in graph.order:
        mass = alive.get(key, ZERO)
        if mass == 0:
            continue
        node = graph.nodes[key]
        if isinstance(node, Terminal):
            surviving_terminal += mass
            continue
        action = candidate[key]
        candidate_queries.append(key)
        if action not in node.actions:
            raise ValueError('candidate action is legal on common prefix')
        if action == teacher[key]:
            for prob, target in node.actions[action]:
                alive[target] = alive.get(target, ZERO) + mass * prob
            continue
        first[key] = mass
        for j in range(4):
            bound = lower[key][action][j] if j < 2 else upper[key][action][j]
            deltas[j] += mass * (bound-values[key][j])
    delta = sum(first.values(), ZERO)
    if delta+surviving_terminal != ONE:
        raise AssertionError('first-hit and surviving masses partition all trajectories')
    baseline = weighted(tuple((p, s) for s, p in graph.roots.items()), values)
    aggregate = tuple(a+b for a, b in zip(baseline, deltas))
    return {'teacher': baseline, 'delta': delta, 'first_hit_mass': first,
            'surviving_terminal_mass': surviving_terminal, 'directional_deltas': tuple(deltas),
            'reward_lower': aggregate[0], 'completion_lower': aggregate[1],
            'cost_upper': aggregate[2], 'hinge_upper': aggregate[3],
            'risk_upper': eta+aggregate[3]/beta, 'eta': eta, 'beta': beta,
            'candidate_queries': tuple(candidate_queries),
            'new_model_calls': 0, 'candidate_PMFS_computed': 0}


def four_gates(bounds, thresholds):
    mean_floor, completion_floor, cost_cap, risk_cap = map(exact, thresholds)
    gates = {'reward': bounds['reward_lower'] >= mean_floor,
             'completion': bounds['completion_lower'] >= completion_floor,
             'cost': bounds['cost_upper'] <= cost_cap,
             'risk': bounds['risk_upper'] <= risk_cap}
    return gates, all(gates.values())


def symmetric_budget(slacks, reward_width, cost_width, beta):
    mr, ms, mc, risk = map(exact, slacks)
    width, cost, beta = map(exact, (reward_width, cost_width, beta))
    if min(mr, ms, mc, risk, width, cost) < 0 or not 0 < beta <= 1:
        raise ValueError('nonnegative teacher slacks/widths and valid tail probability')
    caps = [ONE, ms]
    if width:
        caps.append(mr/width)
        if risk < width:
            caps.append(beta*risk/width)
    if cost:
        caps.append(mc/cost)
    return min(caps)
