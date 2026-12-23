"""Finite public-receipt frontier; callers must establish aggregator monotonicity."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product


@dataclass(frozen=True)
class State:
    rank: int
    time: F
    paid: F
    complete: bool = False
    hinge: F = F(0)
    value: F = F(0)


@dataclass(frozen=True)
class Edge:
    probability: F
    receipt: str
    child: str
    duration: F
    cost: F
    hidden: str = ""


@dataclass(frozen=True)
class Action:
    name: str
    edges: tuple
    aggregate: object


@dataclass(frozen=True)
class Model:
    states: dict
    actions: dict
    cap: F
    deadline: F
    risk_bound: F


@dataclass(frozen=True)
class Entry:
    risk: F
    value: F
    action: str
    children: tuple = ()


def validate(m):
    """Validate finite ledger closure, not an arbitrary callable's monotonicity."""
    if not all(isinstance(x, F) and x >= 0
               for x in (m.cap, m.deadline, m.risk_bound)):
        raise ValueError("invalid resource bounds")
    if set(m.actions) - set(m.states):
        raise ValueError("unknown action state")
    for key, s in m.states.items():
        if type(s.rank) is not int or s.rank < 0:
            raise ValueError("invalid finite rank")
        if not all(isinstance(x, F) for x in (s.time, s.paid, s.hinge, s.value)):
            raise ValueError("state fields must be rational")
        if s.time < 0 or s.paid < 0 or not 0 <= s.hinge <= m.risk_bound:
            raise ValueError("invalid state ledger or terminal risk")
        actions = m.actions.get(key, ())
        if s.complete and actions:
            raise ValueError("completed state has actions")
        if len({a.name for a in actions}) != len(actions):
            raise ValueError("duplicate action")
        for a in actions:
            if a.name == "done" or not a.edges or not callable(a.aggregate):
                raise ValueError("invalid macro contract")
            if sum((e.probability for e in a.edges), F(0)) != 1:
                raise ValueError("physical kernel mass")
            receipt_state = {}
            for e in a.edges:
                if not all(isinstance(x, F) for x in
                           (e.probability, e.duration, e.cost)):
                    raise ValueError("edge fields must be rational")
                if e.probability <= 0 or min(e.duration, e.cost) < 0:
                    raise ValueError("invalid positive support")
                child = m.states[e.child]
                if child.rank >= s.rank:
                    raise ValueError("rank must decrease, including zero-time edges")
                if (child.time, child.paid) != (s.time + e.duration, s.paid + e.cost):
                    raise ValueError("physical ledger mismatch")
                if e.receipt in receipt_state and receipt_state[e.receipt] != e.child:
                    raise ValueError("one public receipt cannot reveal hidden state")
                receipt_state[e.receipt] = e.child


def public_groups(action):
    groups = {}
    for e in action.edges:
        if e.receipt not in groups:
            groups[e.receipt] = [F(0), e.child]
        groups[e.receipt][0] += e.probability
    return tuple((o, p, child) for o, (p, child) in groups.items())


def admissible(m, state):
    return state.time <= m.deadline and state.paid <= m.cap


def upward(risk, step, bound):
    if step == 0:
        return risk
    return min(bound, step * (-(-risk // step)))


def pareto(entries):
    out, best = [], None
    for e in sorted(entries, key=lambda x: (x.risk, -x.value)):
        if best is None or e.value > best:
            out.append(e)
            best = e.value
    return tuple(out)


def frontier(m, root, step=F(0)):
    """Exact for the declared finite rectangular policy class if Phi is monotone."""
    validate(m)
    if not isinstance(step, F) or step < 0:
        raise ValueError("invalid upward grid")
    memo = {}

    def visit(key):
        if key in memo:
            return memo[key]
        s = m.states[key]
        if not admissible(m, s):
            result = ()
        elif s.complete:
            result = (Entry(upward(s.hinge, step, m.risk_bound), s.value, "done"),)
        else:
            candidates = []
            for a in m.actions.get(key, ()):
                groups = public_groups(a)
                if any(not admissible(m, m.states[child]) for _, _, child in groups):
                    continue
                choices = [visit(child) for _, _, child in groups]
                for selected in product(*choices):
                    weights = tuple(g[1] for g in groups)
                    risk = sum((p * e.risk for p, e in zip(weights, selected)), F(0))
                    value = a.aggregate(weights, tuple(e.value for e in selected))
                    if not isinstance(value, F):
                        raise ValueError("aggregator must return an exact rational")
                    children = tuple((g[0], e) for g, e in zip(groups, selected))
                    candidates.append(Entry(upward(risk, step, m.risk_bound),
                                            value, a.name, children))
            result = pareto(candidates)
        memo[key] = result
        return result

    return visit(root)


def select(entries, budget):
    feasible = [e for e in entries if e.risk <= budget]
    return max(feasible, key=lambda e: e.value) if feasible else None


def policy(entry):
    return (entry.action, tuple((o, policy(e)) for o, e in entry.children))

