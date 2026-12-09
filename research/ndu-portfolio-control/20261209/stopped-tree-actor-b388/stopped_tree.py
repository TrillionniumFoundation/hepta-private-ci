"""Exact finite stopped-tree experiments; no Torch, RNG or neural execution.

The model is a fully specified finite component, not a replacement for the
qualified neural path. It makes random topology, STOP scores, conditional
baselines and normalized terminal-law weights executable with rational numbers.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product


WIDTH = 3
ZERO = (F(),) * WIDTH


def require(value, message):
    if not value:
        raise ValueError(message)


def vector_add(left, right):
    return tuple(a + b for a, b in zip(left, right, strict=True))


def vector_scale(value, scale):
    return tuple(scale * x for x in value)


@dataclass(frozen=True)
class Dual:
    value: F
    derivative: tuple = ZERO

    @classmethod
    def variable(cls, value, coordinate):
        return cls(F(value), tuple(F(int(i == coordinate)) for i in range(WIDTH)))

    def __add__(self, other):
        other = dual(other)
        return Dual(self.value + other.value, vector_add(self.derivative, other.derivative))

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.value, vector_scale(self.derivative, -1))

    def __sub__(self, other):
        return self + -dual(other)

    def __rsub__(self, other):
        return dual(other) + -self

    def __mul__(self, other):
        other = dual(other)
        return Dual(self.value * other.value, vector_add(vector_scale(self.derivative, other.value),
                                                       vector_scale(other.derivative, self.value)))

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = dual(other)
        require(other.value != 0, "Zero rational denominator")
        return Dual(self.value / other.value,
                    tuple((a * other.value - self.value * b) / other.value**2
                          for a, b in zip(self.derivative, other.derivative, strict=True)))

    def __rtruediv__(self, other):
        return dual(other) / self


def dual(value):
    return value if isinstance(value, Dual) else Dual(F(value))


def transform(value, income, beta=F(1)):
    return value / (income * value + beta)


@dataclass(frozen=True)
class Node:
    address: tuple
    state: str
    children: tuple = ()
    income: F = F()
    beta: F = F(1)
    terminal_label: object = None
    inverse: object = None
    spent: int = 0


@dataclass(frozen=True)
class Event:
    address: tuple
    state: str
    action: str
    probability: F
    score: tuple
    remaining_before: int
    complete_descendant_outputs: int


@dataclass(frozen=True)
class World:
    tree: Node
    probability: Dual
    actor_events: tuple
    core_calls: int
    deliveries: int


class ComponentModel:
    """Two active levels, complete live observation, three policy coordinates.

    Service units are deliberately abstract: ADVANCE costs one and terminal
    delivery costs one, with an unchanged per-path budget of three. STOP is a
    terminal bundle, including its actual output draw. The observations low/high
    are revealed by the first ADVANCE before their separate policy rows act.
    """

    initial_budget = 3
    branching = (2, 2)
    state_depth = {"root": 0, "low": 1, "high": 1}
    income = {"root": F(1, 16), "low": F(1, 8), "high": F(1, 32)}
    terminal_inverse = (F(1), F(1, 2))
    stop_laws = {"root": (F(3, 4), F(1, 4)), "low": (F(4, 5), F(1, 5)),
                 "high": (F(1, 5), F(4, 5))}
    advance_laws = {"low": (F(1, 4), F(3, 4)), "high": (F(3, 5), F(2, 5))}

    def __init__(self, policy_coordinates):
        require(len(policy_coordinates) == WIDTH and all(F() < p < 1 for p in policy_coordinates),
                "All fixed legal categorical probabilities must have full support")
        self.policy = {state: Dual.variable(value, i)
                       for i, (state, value) in enumerate(zip(self.state_depth, policy_coordinates, strict=True))}

    def action_probability(self, state, action):
        require(action in ("stop", "advance"), "Unknown action")
        return self.policy[state] if action == "advance" else 1 - self.policy[state]

    def outcomes(self, state, action):
        if state == "root" and action == "advance":
            return ((F(2, 3), "low"), (F(1, 3), "high"))
        law = self.stop_laws[state] if action == "stop" else self.advance_laws[state]
        return tuple((probability, label) for label, probability in enumerate(law))

    def population(self, state="root"):
        conditional, terminal_law, expected_cost = dual(0), [dual(0), dual(0)], dual(0)
        for action in ("stop", "advance"):
            action_probability = self.action_probability(state, action)
            for transition_probability, successor in self.outcomes(state, action):
                probability = action_probability * transition_probability
                if isinstance(successor, str):
                    value, law, cost = self.population(successor)
                else:
                    value, law, cost = self.terminal_inverse[successor], [F(int(i == successor)) for i in range(2)], F(1)
                conditional += probability * value
                for i in range(2):
                    terminal_law[i] += probability * law[i]
                expected_cost += probability * (int(action == "advance") + cost)
        return transform(conditional, self.income[state]), tuple(terminal_law), expected_cost


def node_value(node, replacement=None):
    if replacement is not None and node.address == replacement[0]:
        return replacement[1]
    if not node.children:
        require(node.inverse is not None and node.terminal_label in (0, 1), "Terminal atom required")
        return node.inverse
    require(node.inverse is None and node.income >= 0 and node.beta > 0, "Active preference required")
    mean = sum(node_value(child, replacement) for child in node.children) / len(node.children)
    return transform(mean, node.income, node.beta)


def terminal_measure(node):
    if not node.children:
        return tuple(F(int(i == node.terminal_label)) for i in range(2))
    children = [terminal_measure(child) for child in node.children]
    result = tuple(sum(row[i] for row in children) / len(children) for i in range(2))
    require(sum(result) == 1, "Stopped-tree terminal law lost mass")
    return result


def terminals(node):
    return [leaf for child in node.children for leaf in terminals(child)] if node.children else [node]


def enumerate_worlds(model, state="root", address=(), spent=0):
    """Return every actual variable-topology tree, without padding after STOP."""
    depth = model.state_depth[state]
    require(depth == len(address) and spent == depth and spent + 2 <= model.initial_budget,
            "The active prefix budget or information depth differs")
    branch_worlds = []
    for index in range(model.branching[depth]):
        next_address = address + (index,)
        options = []
        for action in ("stop", "advance"):
            actor_probability = model.action_probability(state, action)
            score = tuple(d / actor_probability.value for d in actor_probability.derivative)
            for transition_probability, successor in model.outcomes(state, action):
                edge_probability = actor_probability * transition_probability
                next_spent = spent + int(action == "advance")
                if isinstance(successor, str):
                    continuations = enumerate_worlds(model, successor, next_address, next_spent)
                else:
                    final_spent = next_spent + 1
                    require(final_spent <= model.initial_budget, "A delivered path exceeded its hard budget")
                    node = Node(next_address, "absorbed", terminal_label=successor,
                                inverse=model.terminal_inverse[successor], spent=final_spent)
                    continuations = (World(node, dual(1), (), 0, 1),)
                for child in continuations:
                    event = Event(next_address, state, action, actor_probability.value, score,
                                  model.initial_budget - spent, child.deliveries)
                    options.append(World(child.tree, edge_probability * child.probability,
                                         (event,) + child.actor_events,
                                         int(action == "advance") + child.core_calls, child.deliveries))
        require(sum(option.probability.value for option in options) == 1,
                "The entire stopped branch law is not normalized")
        branch_worlds.append(options)
    result = []
    for children in product(*branch_worlds):
        probability = dual(1)
        for child in children:
            probability *= child.probability
        node = Node(address, state, tuple(child.tree for child in children), model.income[state])
        world = World(node, probability, tuple(event for child in children for event in child.actor_events),
                      sum(child.core_calls for child in children), sum(child.deliveries for child in children))
        require(len({event.address for event in world.actor_events}) == len(world.actor_events),
                "An actual policy decision was scored more than once")
        require(all(event.probability > 0 and event.action in ("advance", "stop") for event in world.actor_events),
                "Unknown or zero-support realized actor factor")
        require(len(terminals(node)) == world.deliveries, "Absorbing padding was counted as a new delivery")
        result.append(world)
    require(sum(world.probability.value for world in result) == 1, "The complete tree law is not normalized")
    require(tuple(sum(world.probability.derivative[i] for world in result) for i in range(WIDTH)) == ZERO,
            "The normalized full-tree law has a nonzero mass derivative")
    return tuple(result)


def actor_gradient(world, baseline=False, omit_stop=False, duplicate_prefix=False):
    value, gradient = node_value(world.tree), ZERO
    for event in world.actor_events:
        if omit_stop and event.action == "stop":
            continue
        # The entire affected branch is replaced. Its random action, successor
        # state, preference and descendants are all excluded from this baseline.
        center = node_value(world.tree, (event.address, F(3, 4))) if baseline else F()
        multiplier = event.complete_descendant_outputs if duplicate_prefix else 1
        gradient = vector_add(gradient, vector_scale(event.score, multiplier * (value - center)))
    return gradient


def dot(left, right):
    return sum(a * b for a, b in zip(left, right, strict=True))


def root_cluster_proper_risk(tree, target=(F(2, 5), F(3, 5))):
    """Unbiased proper risk across independent first-child empirical measures."""
    clusters = [terminal_measure(child) for child in tree.children]
    n = len(clusters)
    require(n >= 2, "Two independent root children are required")
    return (sum(dot(clusters[i], clusters[j]) for i in range(n) for j in range(n) if i != j) / (n * (n - 1))
            - F(2, n) * sum(dot(cluster, target) for cluster in clusters) + dot(target, target))


def incorrect_flat_leaf_risk(tree, target=(F(2, 5), F(3, 5))):
    labels = [leaf.terminal_label for leaf in terminals(tree)]
    n = len(labels)
    return (F(sum(labels[i] == labels[j] for i in range(n) for j in range(n) if i != j), n * (n - 1))
            - F(2, n) * sum(target[label] for label in labels) + dot(target, target))


def incorrect_positive_income_padding(node, depth=0):
    if not node.children:
        value = node.inverse
        for _ in range(2 - depth):
            value = transform(value, F(1, 16))
        return value
    mean = sum(incorrect_positive_income_padding(child, depth + 1) for child in node.children) / len(node.children)
    return transform(mean, node.income, node.beta)


def jensen_bias_bound(model):
    """Uniform rational bound including early terminal values in the envelope."""
    leaf_lower, leaf_upper = min(model.terminal_inverse), max(model.terminal_inverse)
    child_bounds, child_bias = [], []
    for state in ("low", "high"):
        income = model.income[state]
        child_bounds.extend((transform(leaf_lower, income), transform(leaf_upper, income)))
        curvature_half = income / (income * leaf_lower + 1) ** 3
        child_bias.append(curvature_half * (leaf_upper - leaf_lower)**2 / (4 * model.branching[1]))
    lower, upper = min([leaf_lower, *child_bounds]), max([leaf_upper, *child_bounds])
    income = model.income["root"]
    lipschitz = 1 / (income * lower + 1) ** 2
    curvature_half = income / (income * lower + 1) ** 3
    return lipschitz * max(child_bias) + curvature_half * (upper - lower)**2 / (4 * model.branching[0])
