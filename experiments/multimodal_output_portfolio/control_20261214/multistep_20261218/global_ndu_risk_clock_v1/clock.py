"""Finite atomic global entropic control with a multiplicative discount state."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Atom:
    probability: float
    reward: float
    discount: float
    cost: int
    successor: str | None


@dataclass(frozen=True)
class Action:
    name: str
    atoms: tuple[Atom, ...]


def ce(values, probabilities, eta):
    """Stable CE; inputs are the original normalized finite law, never repaired."""
    if not math.isfinite(eta) or eta < 0:
        raise ValueError("eta must be finite and nonnegative")
    if len(values) != len(probabilities) or not values:
        raise ValueError("empty or mismatched finite law")
    if (any(not math.isfinite(x) for x in values)
            or any(not math.isfinite(p) or p <= 0 for p in probabilities)
            or abs(math.fsum(probabilities) - 1) > 1e-14):
        raise ValueError("invalid finite law")
    mean = math.fsum(p * x for p, x in zip(probabilities, values, strict=True))
    if eta == 0:
        return mean
    centered = [-eta * (x - mean) for x in values]
    if max(abs(x) for x in centered) < .5:
        deviation = math.fsum(p * math.expm1(x)
                              for p, x in zip(probabilities, centered, strict=True))
        return mean - math.log1p(deviation) / eta
    exponents = [math.log(p) - eta * x
                 for p, x in zip(probabilities, values, strict=True)]
    top = max(exponents)
    return -(top + math.log(math.fsum(math.exp(x - top) for x in exponents))) / eta


def ce_risk_derivative(values, probabilities, eta):
    """Derivative in eta for the fixed law/payoffs used by the tangent check."""
    value = ce(values, probabilities, eta)
    if eta == 0:
        return -math.fsum(p * (x - value) ** 2
                          for p, x in zip(probabilities, values, strict=True)) / 2
    terms = [math.log(p) - eta * x
             for p, x in zip(probabilities, values, strict=True)]
    top = max(terms)
    raw = [math.exp(x - top) for x in terms]
    total = math.fsum(raw)
    tilted_mean = math.fsum(w * x for w, x in zip(raw, values, strict=True)) / total
    return (tilted_mean - value) / eta


class FiniteClock:
    """Acyclic finite decision tree; eta is a state coordinate, not a preference reset."""

    def __init__(self, graph):
        self.graph = graph
        self._validate()

    def _validate(self):
        visiting, visited = set(), set()

        def visit(node):
            if node in visiting:
                raise ValueError("cycle in finite reference graph")
            if node in visited:
                return
            if node not in self.graph or not self.graph[node]:
                raise ValueError("missing nonterminal node")
            visiting.add(node)
            names = set()
            for action in self.graph[node]:
                if action.name in names:
                    raise ValueError("duplicate action name")
                names.add(action.name)
                ce([a.reward for a in action.atoms], [a.probability for a in action.atoms], 0)
                for atom in action.atoms:
                    if (type(atom.cost) is not int or atom.cost < 0
                            or not math.isfinite(atom.discount)
                            or not 0 <= atom.discount <= 1):
                        raise ValueError("invalid physical cost or discount")
                    if atom.successor is not None:
                        visit(atom.successor)
            visiting.remove(node)
            visited.add(node)

        for node in self.graph:
            visit(node)

    def feasible(self, node, budget):
        if type(budget) is not int or budget < 0:
            raise ValueError("invalid physical budget")
        if node is None:
            return True
        return bool(self.actions(node, budget))

    def actions(self, node, budget):
        return tuple(action for action in self.graph[node]
                     if all(atom.cost <= budget
                            and self.feasible(atom.successor, budget - atom.cost)
                            for atom in action.atoms))

    def value(self, node, budget, eta, policy=None, reset_risk=False):
        """reset_risk=True evaluates a deliberately different recursive objective."""
        if not self.feasible(node, budget):
            raise ValueError("no pathwise feasible completion")
        if node is None:
            return 0., None
        if not math.isfinite(eta) or eta < 0:
            raise ValueError("invalid risk state")
        candidates = self.actions(node, budget)
        if policy is not None:
            chosen = policy[node]
            candidates = tuple(a for a in candidates if a.name == chosen)
            if not candidates:
                raise ValueError("policy chooses an infeasible action")
        values = []
        for action in candidates:
            payoffs = []
            for atom in action.atoms:
                next_eta = eta if reset_risk else eta * atom.discount
                child = self.value(atom.successor, budget - atom.cost,
                                   next_eta, policy, reset_risk)[0]
                payoffs.append(atom.reward + atom.discount * child)
            values.append((ce(payoffs, [a.probability for a in action.atoms], eta), action.name))
        # Stable source order breaks exact value ties; no epsilon changes the maximizer.
        return max(values, key=lambda entry: entry[0])


def example_graph(discounts=(1., .125), root_costs=(1, 2)):
    """Two observed histories, two output actions, joint root cost/time outcomes."""
    terminal = (
        Action("safe", (Atom(1., .5, 1., 1, None),)),
        Action("risky", (Atom(.5, -1., 1., 2, None), Atom(.5, 2.5, 1., 2, None))),
    )
    return {
        "root": (Action("observe", (
            Atom(.5, -.125, discounts[0], root_costs[0], "fast"),
            Atom(.5, -.25, discounts[1], root_costs[1], "slow"),
        )),),
        "fast": terminal,
        "slow": terminal,
    }
