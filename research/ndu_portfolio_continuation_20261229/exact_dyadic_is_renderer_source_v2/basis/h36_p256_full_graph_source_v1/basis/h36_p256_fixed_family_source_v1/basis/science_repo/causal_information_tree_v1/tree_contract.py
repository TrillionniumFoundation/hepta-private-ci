"""Finite perfect-recall tree contract; no media, owner or model capabilities."""
from dataclasses import dataclass
from fractions import Fraction
from finite_census_interval_v2.interval_fixed import Interval, SCALE, RATE, intersect

MAX_NODES = 127
MAX_ACTIONS = 64
MAX_ACTIONS_PER_NODE = 4
MAX_BRANCHES = 8
MAX_HORIZON = 4
VALUE_BOX = Interval(-4 * SCALE, 0)
FEE_BOX = Interval(0, RATE.lo)

@dataclass(frozen=True)
class Branch:
    child: int
    numerator: int
    denominator: int

@dataclass(frozen=True)
class Action:
    name: str
    fee: Interval | None
    conditionally_known_fee: bool
    branches: tuple

@dataclass(frozen=True)
class Node:
    terminal: Interval | None
    actions: tuple

@dataclass(frozen=True)
class Problem:
    horizon: int
    nodes: tuple

def _tuple(value, low, high, label):
    if type(value) is not tuple or not low <= len(value) <= high:
        raise ValueError(label)

def _intersect_known(value, box, label):
    if type(value) is not Interval:
        raise ValueError(label)
    return intersect(value, box)

def validate(problem):
    """Normalize known domains and reject merges, cycles and unequal clocks."""
    if type(problem) is not Problem:
        raise ValueError("frozen finite Problem required")
    if type(problem.horizon) is not int or not 0 <= problem.horizon <= MAX_HORIZON:
        raise ValueError("bounded fixed horizon required")
    _tuple(problem.nodes, 1, MAX_NODES, "bounded immutable node tuple required")
    count = len(problem.nodes)
    parents = [0] * count
    normalized, action_count = [], 0
    for index, node in enumerate(problem.nodes):
        if type(node) is not Node:
            raise ValueError("frozen Node required")
        if node.terminal is not None:
            _tuple(node.actions, 0, 0, "terminal node cannot offer actions")
            terminal = _intersect_known(node.terminal, VALUE_BOX, "terminal interval required")
            normalized.append(Node(terminal, ()))
            continue
        _tuple(node.actions, 1, MAX_ACTIONS_PER_NODE, "nonempty bounded action tuple required")
        names, actions = set(), []
        for action in node.actions:
            if type(action) is not Action:
                raise ValueError("frozen Action required")
            name = action.name
            if (type(name) is not str or not name.isascii() or not 1 <= len(name) <= 48
                    or any(not (c.isalnum() or c in "_-") for c in name) or name in names):
                raise ValueError("distinct bounded action identifiers required")
            names.add(name)
            if action.conditionally_known_fee is not True or action.fee is None:
                raise ValueError("unknown or random fee needs an explicit outcome model")
            fee = _intersect_known(action.fee, FEE_BOX, "known fee interval required")
            _tuple(action.branches, 1, MAX_BRANCHES, "bounded immutable branch tuple required")
            total = Fraction(0)
            for branch in action.branches:
                if type(branch) is not Branch:
                    raise ValueError("frozen Branch required")
                if type(branch.child) is not int or not 1 <= branch.child < count:
                    raise ValueError("child index cannot be root or outside this tree")
                n, d = branch.numerator, branch.denominator
                if (type(n) is not int or type(d) is not int or n < 0 or d <= 0
                        or n > d or n.bit_length() > 64 or d.bit_length() > 64):
                    raise ValueError("bounded exact nonnegative probability required")
                total += Fraction(n, d)
                parents[branch.child] += 1
            if total != 1:
                raise ValueError("probabilities must sum to one exactly")
            actions.append(Action(name, fee, True, action.branches))
            action_count += 1
        normalized.append(Node(None, tuple(actions)))
    if action_count > MAX_ACTIONS:
        raise ValueError("total action bound exceeded")
    if any(parents[i] != 1 for i in range(1, count)):
        raise ValueError("each nonroot history must have exactly one incoming branch")
    levels, queue = [-1] * count, [0]
    levels[0] = 0
    for index in queue:
        node, depth = normalized[index], levels[index]
        if node.terminal is not None:
            if depth != problem.horizon:
                raise ValueError("terminal history has the wrong declared clock")
            continue
        if depth >= problem.horizon:
            raise ValueError("action at or after terminal horizon")
        for action in node.actions:
            for branch in action.branches:
                if levels[branch.child] != -1:
                    raise ValueError("cycle or shared history is not a perfect-recall tree")
                levels[branch.child] = depth + 1
                queue.append(branch.child)
    if len(queue) != count:
        raise ValueError("disconnected histories or cycles rejected")
    return Problem(problem.horizon, tuple(normalized)), tuple(levels)
