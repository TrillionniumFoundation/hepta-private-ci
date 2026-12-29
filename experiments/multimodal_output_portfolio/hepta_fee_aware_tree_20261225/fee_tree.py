"""Immutable finite decision trees and target-free visible-feature traversal."""
from dataclasses import dataclass
import math
import numpy as np

ETA, PRICE, CAP = 4., .0005, 39
MAX_DEPTH, MIN_LEAF, FEATURES, ROUTES = 4, 16, 15, 7
KINDS = ('risk', 'mean_loss')
PATHS = ((), (1,), (2,), (1, 1), (1, 2), (2, 1), (2, 2))
NAMES = ('fee_aware_risk_tree', 'fee_aware_mean_loss_tree')
STATIC_WORK = np.array([3+16*len(path) for path in PATHS], dtype=np.int64)


@dataclass(frozen=True)
class Node:
    feature: int
    threshold: float
    left: int
    right: int
    route: int
    fit_count: int


@dataclass(frozen=True)
class Tree:
    kind: str
    nodes: tuple[Node, ...]
    fit_rows: int


def validate(tree):
    if (not isinstance(tree, Tree) or tree.kind not in KINDS
            or not isinstance(tree.nodes, tuple) or not 1 <= len(tree.nodes) <= 31
            or type(tree.fit_rows) is not int or tree.fit_rows < MIN_LEAF):
        raise ValueError('Invalid fixed tree profile')
    visited = set()

    def visit(index, depth):
        if type(index) is not int or not 0 <= index < len(tree.nodes) or index in visited:
            raise ValueError('Invalid, cyclic or shared child')
        visited.add(index)
        node = tree.nodes[index]
        if (not isinstance(node, Node) or depth > MAX_DEPTH
                or any(type(getattr(node, key)) is not int for key in
                       ('feature', 'left', 'right', 'route', 'fit_count'))
                or node.fit_count < MIN_LEAF or type(node.threshold) is not float
                or not math.isfinite(node.threshold)):
            raise ValueError('Invalid node type, extent or threshold')
        if node.feature == -1:
            if node.left != -1 or node.right != -1 or not 0 <= node.route < ROUTES or node.threshold != 0.:
                raise ValueError('Invalid terminal route')
        else:
            if not 0 <= node.feature < FEATURES or node.route != -1 or depth == MAX_DEPTH:
                raise ValueError('Invalid internal test')
            left, right = visit(node.left, depth+1), visit(node.right, depth+1)
            if node.fit_count != left+right:
                raise ValueError('Child training counts do not sum to the parent')
        return node.fit_count

    if visit(0, 0) != tree.fit_rows or len(visited) != len(tree.nodes):
        raise ValueError('Unreachable nodes or inconsistent root sample count')


def features(value):
    z = np.asarray(value)
    if (z.dtype != np.float64 or z.ndim != 2 or z.shape[1] != FEATURES
            or not len(z) or not np.isfinite(z).all()):
        raise ValueError('Expected nonempty finite F64 root features of width 15')
    return z


def choose(tree, value):
    validate(tree)
    z = features(value)
    count = len(z)
    routes, depth, leaves = (np.zeros(count, dtype=np.int64) for _ in range(3))
    visits = np.full((count, MAX_DEPTH), -1, dtype=np.int64)
    left_branch = np.zeros((count, MAX_DEPTH), dtype=np.bool_)
    for row in range(count):
        index = 0
        while tree.nodes[index].feature != -1:
            node = tree.nodes[index]
            level = depth[row]
            take_left = bool(z[row, node.feature] <= node.threshold)
            visits[row, level], left_branch[row, level] = index, take_left
            depth[row] += 1
            index = node.left if take_left else node.right
        routes[row], leaves[row] = tree.nodes[index].route, index
    return {'route_indices': routes, 'tree_depth': depth, 'visited_nodes': visits,
            'left_branch': left_branch, 'leaf_indices': leaves}


def constant(kind, route, fit_rows=MIN_LEAF):
    result = Tree(kind, (Node(-1, 0., -1, -1, route, fit_rows),), fit_rows)
    validate(result)
    return result
