"""Exact small-world actor differentiation of the declared STOP/RR profile.

No neural dependency, RNG or optimizer exists here. All finite probabilities,
values and first derivatives are rational numbers. This is a component model,
not replacement data for the actual Hepta output population.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from stopped_rr import Edge, Node, Profile, capped_mean, harmonic, require


WIDTH = 3
ZERO = (F(),)*WIDTH


def add(left, right):
    return tuple(a+b for a, b in zip(left, right, strict=True))


def scale(vector, value):
    return tuple(x*value for x in vector)


@dataclass(frozen=True)
class Dual:
    value: F
    derivative: tuple = ZERO

    @classmethod
    def variable(cls, value, coordinate):
        return cls(F(value), tuple(F(i == coordinate) for i in range(WIDTH)))

    def __add__(self, other):
        other = dual(other)
        return Dual(self.value+other.value, add(self.derivative, other.derivative))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, scale(self.derivative, -1))

    def __sub__(self, other):
        return self+-dual(other)

    def __rsub__(self, other):
        return dual(other)+-self

    def __mul__(self, other):
        other = dual(other)
        return Dual(self.value*other.value,
                    add(scale(self.derivative, other.value), scale(other.derivative, self.value)))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = dual(other)
        require(other.value != 0, "A rational denominator vanished")
        return Dual(self.value/other.value,
                    tuple((a*other.value-self.value*b)/other.value**2
                          for a, b in zip(self.derivative, other.derivative, strict=True)))

    def __rtruediv__(self, other):
        return dual(other)/self

    def __pow__(self, exponent):
        require(type(exponent) is int and exponent >= 0, "A nonnegative integer power is required")
        if not exponent:
            return dual(1)
        return Dual(self.value**exponent, scale(self.derivative, exponent*self.value**(exponent-1)))


def dual(value):
    if isinstance(value, Dual):
        return value
    require(isinstance(value, (int, F)), "The exact component must not silently convert a floating value")
    return Dual(F(value))


@dataclass(frozen=True)
class ActorEvent:
    address: tuple
    action: str
    score: tuple


@dataclass(frozen=True)
class World:
    tree: Node
    probability: Dual
    events: tuple


class Model:
    state_depth = {"root": 0, "low": 1, "high": 1}
    # One frozen external law serves both terminal harmonic utility and proper
    # risk. For the two-atom diagonal kernel, E_Q[1/(1+k(y,T))]=1-Q(y)/2.
    target = (F(3, 5), F(2, 5))
    terminal_inverse = tuple(1-q/2 for q in target)
    stop_laws = {"root": (F(3, 4), F(1, 4)), "low": (F(4, 5), F(1, 5)),
                 "high": (F(1, 5), F(4, 5))}
    advance_laws = {"low": (F(1, 4), F(3, 4)), "high": (F(3, 5), F(2, 5))}

    def __init__(self, point):
        require(len(point) == WIDTH and all(0 < value < 1 for value in point), "Full-support actor rows required")
        self.policy = {state: Dual.variable(value, i)
                       for i, (state, value) in enumerate(zip(self.state_depth, point, strict=True))}
        self.profile = Profile(horizon=2, cap=1)

    def action_probability(self, state, action):
        return self.policy[state] if action == "advance" else 1-self.policy[state]

    def outcomes(self, state, action):
        if state == "root" and action == "advance":
            return ((F(2, 3), "low"), (F(1, 3), "high"))
        law = self.stop_laws[state] if action == "stop" else self.advance_laws[state]
        return tuple((probability, label) for label, probability in enumerate(law))

    def population(self, state="root", capped=False):
        conditional, terminal_law, cost = dual(0), [dual(0), dual(0)], dual(0)
        for action in ("stop", "advance"):
            action_probability = self.action_probability(state, action)
            for transition_probability, successor in self.outcomes(state, action):
                probability = action_probability*transition_probability
                if isinstance(successor, str):
                    value, law, child_cost = self.population(successor, capped)
                else:
                    value = self.terminal_inverse[successor]
                    law, child_cost = [F(i == successor) for i in range(2)], F(1)
                conditional += probability*value
                for i in range(2):
                    terminal_law[i] += probability*law[i]
                cost += probability*(int(action == "advance")+child_cost)
        value = capped_mean(conditional, self.profile) if capped else harmonic(conditional)
        return value, tuple(terminal_law), cost


def enumerate_worlds(model, state="root", address=(), incoming=None):
    """Enumerate only reached actions; unreached potential variables integrate to one."""
    result = []
    require(model.state_depth[state] == len(address), "State/active-clock mismatch")
    for n, count_probability in model.profile.child_count_law():
        branch_options = []
        for i in range(n):
            following, options = address+(i,), []
            for action in ("stop", "advance"):
                actor_probability = model.action_probability(state, action)
                event = ActorEvent(following, action,
                                   tuple(value/actor_probability.value for value in actor_probability.derivative))
                for transition_probability, successor in model.outcomes(state, action):
                    edge = Edge(action, True, action == "advance",
                                action == "advance" and state != "root")
                    if isinstance(successor, str):
                        continuations = enumerate_worlds(model, successor, following, edge)
                    else:
                        node = Node(following, "delivered", edge=edge,
                                    observation={"terminal_label": successor,
                                                 "abstract_service": len(following)+(action == "advance")})
                        continuations = (World(node, dual(1), ()),)
                    for child in continuations:
                        probability = actor_probability*transition_probability*child.probability
                        options.append(World(child.tree, probability, (event,)+child.events))
            require(sum(row.probability.value for row in options) == 1, "One complete child law lost mass")
            branch_options.append(options)
        for children in product(*branch_options):
            probability = dual(count_probability)
            for child in children:
                probability *= child.probability
            tree = Node(address, "active", tuple(child.tree for child in children), edge=incoming)
            result.append(World(tree, probability, tuple(event for child in children for event in child.events)))
    require(sum(row.probability.value for row in result) == 1, "The exact complete tree population lost mass")
    return tuple(result)


def replace_terminal_values(node, selected, value, leaves):
    """Incorrect control: retain an action-dependent subtree's preference/topology."""
    result = dict(leaves)
    for address in leaves:
        if address[:len(selected)] == selected:
            result[address] = value
    return result


def original_terminal_distribution(model):
    return tuple(value.value for value in model.population()[1])


def dot(left, right):
    return sum((a*b for a, b in zip(left, right, strict=True)), F())


def four_root_risk(measures, target):
    require(len(measures) == 4 and all(sum(row) == 1 and min(row) >= 0 for row in measures),
            "Four normalized independently generated root measures are required")
    return (sum(dot(measures[i], measures[j]) for i in range(4) for j in range(i+1, 4))/6
            -sum(dot(row, target) for row in measures)/2+dot(target, target))
