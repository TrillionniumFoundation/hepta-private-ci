"""A bounded history tree; early leaves are terminals, never free padded backups."""
from dataclasses import dataclass
from fractions import Fraction
from .types import (ResidualNode, ResidualAction, TerminalBox, MAX_NODES, MAX_ACTIONS,
    MAX_ACTIONS_PER_NODE, MAX_CHILDREN, MAX_DEPTH, bounded_fraction, UnknownInput)


@dataclass(frozen=True)
class Skeleton:
    nodes: tuple
    critics: tuple
    terminals: tuple
    postorder: tuple
    levels: tuple
    action_count: int


def skeleton(nodes, maximum_depth, attempt):
    if type(maximum_depth) is not int or not 0 <= maximum_depth <= MAX_DEPTH:
        raise ValueError("exact maximum depth in [0,4] required")
    if type(nodes) is not tuple or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError("nonempty bounded tuple of nodes required")
    n, actions = len(nodes), 0
    parents, critics, terminals = [0] * n, [], []
    for node in nodes:
        attempt.tick("node_validations")
        if type(node) is not ResidualNode or type(node.actions) is not tuple:
            raise TypeError("nominal node and tuple actions required")
        critic = bounded_fraction(node.critic, attempt, "frozen critic")
        if not -4 <= critic <= 0:
            raise ValueError("frozen critic must already lie in [-4,0]")
        critics.append(critic)
        if not node.actions:
            if node.terminal is None:
                raise UnknownInput("unknown terminal payoff bounds")
            if type(node.terminal) is not TerminalBox:
                raise TypeError("nominal terminal bounds required")
            lo = bounded_fraction(node.terminal.lower, attempt, "terminal lower")
            hi = bounded_fraction(node.terminal.upper, attempt, "terminal upper")
            if lo > hi:
                raise ValueError("ordered terminal bounds required")
            lo, hi = max(Fraction(-4), lo), min(Fraction(0), hi)
            if lo > hi:
                raise ValueError("terminal bounds miss [-4,0]")
            terminals.append((lo, hi))
            continue
        if node.terminal is not None or len(node.actions) > MAX_ACTIONS_PER_NODE:
            raise ValueError("internal node cannot be a terminal; at most four actions")
        terminals.append(None)
        names = set()
        for action in node.actions:
            attempt.tick("action_validations")
            actions += 1
            if actions > MAX_ACTIONS or type(action) is not ResidualAction:
                raise ValueError("at most 64 nominal actions required")
            if (type(action.name) is not str or not 1 <= len(action.name) <= 48
                    or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
                           for c in action.name) or action.name in names):
                raise ValueError("distinct bounded action names required within each node")
            names.add(action.name)
            if type(action.children) is not tuple or not 1 <= len(action.children) <= MAX_CHILDREN:
                raise ValueError("one to eight explicit child identities required")
            for child in action.children:
                attempt.tick("child_validations")
                if type(child) is not int or not 1 <= child < n:
                    raise ValueError("valid nonroot integer child required")
                parents[child] += 1
                if parents[child] != 1:
                    raise ValueError("shared or repeated child is not a history tree")
    for count in parents[1:]:
        attempt.tick("parent_checks")
        if count != 1:
            raise ValueError("each nonroot node needs exactly one incoming edge")
    queue, levels = [0], [-1] * n
    levels[0] = 0
    for index in queue:
        attempt.tick("traversal_nodes")
        node, depth = nodes[index], levels[index]
        if depth > maximum_depth or (node.actions and depth == maximum_depth):
            raise ValueError("history exceeds its fixed maximum depth")
        for action in node.actions:
            for child in action.children:
                attempt.tick("traversal_edges")
                if levels[child] != -1:
                    raise ValueError("cycle or repeated traversal")
                levels[child] = depth + 1
                queue.append(child)
    if len(queue) != n:
        raise ValueError("disconnected cycle or unreachable component")
    return Skeleton(nodes, tuple(critics), tuple(terminals), tuple(reversed(queue)),
                    tuple(levels), actions)


def policy_input(policy, data, attempt):
    if policy is not None and (type(policy) is not tuple or len(policy) != len(data.nodes)):
        raise ValueError("one complete policy tuple or automatic lower-greedy selection required")
    for index, node in enumerate(data.nodes):
        attempt.tick("policy_entries")
        if policy is None:
            continue
        choice = policy[index]
        if not node.actions:
            if choice is not None:
                raise ValueError("leaf policy entry must be None")
        elif type(choice) is not int or not 0 <= choice < len(node.actions):
            raise ValueError("valid explicit action at every internal node required")
    return policy
