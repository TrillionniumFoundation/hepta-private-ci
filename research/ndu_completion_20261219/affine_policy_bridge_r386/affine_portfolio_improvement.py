"""Exact finite-history policy improvement for a declared affine NDU envelope.

The envelope is an input assumption. This module does not infer a predictive
kernel, a semantic score bound, or a deployment authorization from model bytes.
"""
from dataclasses import dataclass
from fractions import Fraction as Q


def require(condition, message):
    if not condition:
        raise ValueError(message)


def exact(value):
    require(type(value) in (int, Q), "use exact integers or Fraction, never floats/bools")
    return Q(value)


@dataclass(frozen=True)
class Band:
    lo: Q
    hi: Q

    def __post_init__(self):
        object.__setattr__(self, "lo", exact(self.lo))
        object.__setattr__(self, "hi", exact(self.hi))
        require(self.lo <= self.hi, "ordered interval")

    def plus(self, other):
        return Band(self.lo + other.lo, self.hi + other.hi)

    def times(self, other):
        products = tuple(x * y for x in (self.lo, self.hi)
                         for y in (other.lo, other.hi))
        return Band(min(products), max(products))


@dataclass(frozen=True)
class Outcome:
    label: str
    child: str
    probability: Band
    net_flow: Band
    discount: Band
    spent: int


@dataclass(frozen=True)
class Action:
    label: str
    reservation: int
    outcomes: tuple


@dataclass(frozen=True)
class History:
    prefix: tuple
    budget: int
    baseline: str | None
    actions: tuple
    terminal: Band | None = None


@dataclass(frozen=True)
class Problem:
    root: str
    horizon: int
    histories: dict
    objective_id: str


def extremum(probabilities, values, sense):
    """Optimize a linear expectation over a probability box intersected with Σp=1."""
    require(sense in ("minimum", "maximum"), "explicit extremum sense")
    require(len(probabilities) == len(values) > 0, "nonempty joint outcome support")
    values = tuple(exact(v) for v in values)
    require(all(isinstance(p, Band) and 0 <= p.lo <= p.hi <= 1
                for p in probabilities), "probability interval")
    require(sum(p.lo for p in probabilities) <= 1 <= sum(p.hi for p in probabilities),
            "nonempty probability simplex intersection")
    weights = [p.lo for p in probabilities]
    mass = 1 - sum(weights)
    order = sorted(range(len(values)), key=lambda i: (values[i], i),
                   reverse=sense == "maximum")
    for i in order:
        extra = min(mass, probabilities[i].hi - weights[i])
        weights[i] += extra
        mass -= extra
    require(mass == 0 and sum(weights) == 1, "all probability mass allocated")
    return sum(p * v for p, v in zip(weights, values)), tuple(weights)


def admit(problem):
    """Admit a finite tree of full observable histories, including every action's future."""
    require(type(problem) is Problem, "typed declared problem")
    require(type(problem.root) is str and problem.root, "typed root identifier")
    require(type(problem.horizon) is int and 0 <= problem.horizon <= 32, "bounded horizon")
    nodes = problem.histories
    require(type(nodes) is dict and 1 <= len(nodes) <= 2048 and problem.root in nodes,
            "complete bounded history table")
    require(isinstance(problem.objective_id, str) and bool(problem.objective_id),
            "one fixed external objective identity")
    require(all(isinstance(k, str) and k for k in nodes), "history identifiers")
    require(all(type(node) is History for node in nodes.values()), "typed histories before field access")
    require(nodes[problem.root].prefix == (), "initial full history")
    reached, pending, prefixes, edge_count = set(), [problem.root], set(), 0
    while pending:
        key = pending.pop()
        require(key not in reached, "histories may not merge or be visited twice")
        reached.add(key)
        node = nodes[key]
        require(isinstance(node, History) and type(node.prefix) is tuple,
                "typed full observable history")
        require(all(type(pair) is tuple and len(pair) == 2
                    and all(type(label) is str and label for label in pair)
                    for pair in node.prefix), "full observable prefix labels")
        require(node.prefix not in prefixes, "unique full observable prefix")
        prefixes.add(node.prefix)
        require(type(node.budget) is int and node.budget >= 0, "nonnegative integer resource budget")
        depth = len(node.prefix)
        require(depth <= problem.horizon and type(node.actions) is tuple, "finite history depth")
        if depth == problem.horizon:
            require(isinstance(node.terminal, Band) and not node.actions and node.baseline is None,
                    "common fixed terminal horizon and utility")
            continue
        require(node.terminal is None and 1 <= len(node.actions) <= 16,
                "early stopping must have explicit zero-cost absorbing continuation")
        require(all(type(a) is Action and type(a.label) is str and a.label for a in node.actions),
                "typed named actions before field access")
        labels = [a.label for a in node.actions]
        require(len(set(labels)) == len(labels) and node.baseline in labels,
                "baseline action defined at every reachable history")
        for action in node.actions:
            require(isinstance(action, Action) and isinstance(action.label, str) and action.label,
                    "typed named action")
            require(type(action.reservation) is int and 0 <= action.reservation <= node.budget,
                    "resource reservation is feasible before selection")
            require(type(action.outcomes) is tuple and 1 <= len(action.outcomes) <= 64,
                    "complete bounded joint outcome support")
            require(all(type(e) is Outcome and type(e.label) is str and e.label
                        and type(e.child) is str for e in action.outcomes),
                    "typed named outcomes before field access")
            require(len({e.label for e in action.outcomes}) == len(action.outcomes),
                    "distinct observable outcome labels")
            extremum(tuple(e.probability for e in action.outcomes),
                     tuple(Q(0) for _ in action.outcomes), "minimum")
            for edge in action.outcomes:
                edge_count += 1
                require(edge_count <= 8192 and isinstance(edge, Outcome)
                        and isinstance(edge.label, str) and edge.label, "typed finite outcomes")
                require(isinstance(edge.net_flow, Band) and isinstance(edge.discount, Band)
                        and 0 <= edge.discount.lo <= edge.discount.hi <= 1,
                        "bounded flow and nonnegative discount at most one")
                require(type(edge.spent) is int and 0 <= edge.spent <= action.reservation,
                        "actual resource spending covered by the reservation")
                require(edge.child in nodes, "no omitted successor, even at zero baseline probability")
                child = nodes[edge.child]
                require(child.prefix == node.prefix + ((action.label, edge.label),)
                        and child.budget == node.budget - edge.spent,
                        "successor preserves full information and exact budget transition")
                pending.append(edge.child)
    require(reached == set(nodes), "no disconnected or unaudited histories")
    return sorted(nodes, key=lambda k: (-len(nodes[k].prefix), k))


def action_band(action, continuation):
    branches = tuple(e.net_flow.plus(e.discount.times(continuation[e.child]))
                     for e in action.outcomes)
    probs = tuple(e.probability for e in action.outcomes)
    low, _ = extremum(probs, tuple(b.lo for b in branches), "minimum")
    high, _ = extremum(probs, tuple(b.hi for b in branches), "maximum")
    return Band(low, high)


def improve(problem):
    """Return a conservative policy and a uniform initial improvement lower bound.

    The theorem concerns a single fixed true conditional model inside the declared
    envelope and the original baseline, not an optimal robust-policy assertion.
    Observation, clock and selector costs must belong to that common operator.
    An additional policy-dependent deployment fee voids the common-model premise.
"""
    order = admit(problem)
    baseline, action_bounds, selected, margins, gain = {}, {}, {}, {}, {}
    for key in order:
        node = problem.histories[key]
        if node.terminal is not None:
            baseline[key] = node.terminal
            action_bounds[key] = {}
            continue
        bounds = {a.label: action_band(a, baseline) for a in node.actions}
        action_bounds[key] = bounds
        baseline[key] = bounds[node.baseline]
    for key in order:
        node = problem.histories[key]
        if node.terminal is not None:
            selected[key], margins[key], gain[key] = None, Q(0), Q(0)
            continue
        choice, margin = node.baseline, Q(0)
        for label in sorted(action_bounds[key]):
            if label == node.baseline:
                continue
            proposed = action_bounds[key][label].lo - baseline[key].hi
            if proposed > margin:
                choice, margin = label, proposed
        selected[key], margins[key] = choice, margin
        action = next(a for a in node.actions if a.label == choice)
        future, witness = extremum(
            tuple(e.probability for e in action.outcomes),
            tuple(e.discount.lo * gain[e.child] for e in action.outcomes), "minimum")
        require(future >= 0 and all(x >= 0 for x in witness), "nonnegative improvement propagation")
        gain[key] = margin + future
    return {"schema": "hepta.finite-history.affine-safe-improvement.v1",
            "scope": "DECLARED_AFFINE_HISTORY_ENVELOPE_ONLY", "objective_id": problem.objective_id,
            "actual_generator_admitted": False, "global_optimum_claimed": False,
            "unmodeled_selector_cost_supported": False,
            "baseline_value_bounds": baseline, "baseline_continuation_action_bounds": action_bounds,
            "selected_policy": selected, "local_advantage_lower": margins,
            "gain_lower_by_history": gain, "initial_gain_lower": gain[problem.root],
            "strict_improvement_for_every_model_in_envelope": gain[problem.root] > 0}
