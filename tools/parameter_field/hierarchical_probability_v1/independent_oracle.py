"""Independent dense oracle for tiny hierarchical probability trees.

This reference exhaustively enumerates local-simplex corner choices and expands
all leaf masses. It never calls a sparse tree DP or a production waterfill.
Intended solely for bounded functional comparison, not large-vocabulary use.
"""
from fractions import Fraction as F
from itertools import product

ZERO, ONE = F(0), F(1)


def leaves(root, children):
    if root not in children:
        return (root,)
    return tuple(v for child in children[root] for v in leaves(child, children))


def dense_component(root, children, rows):
    if root not in children:
        return {root: ONE}
    result = {}
    for child, probability in zip(children[root], rows[root]):
        for token, value in dense_component(child, children, rows).items():
            result[token] = probability * value
    return result


def all_vertices(root, children, floors, maximum=4096):
    if root not in children:
        return ({root: ONE},)
    descendants = [all_vertices(c, children, floors, maximum) for c in children[root]]
    count = len(children[root])
    if count < 2:
        raise ValueError("internal node needs at least two children")
    delta = floors[root]
    if not ZERO < delta < ONE / count:
        raise ValueError("floor")
    size = count
    for variants in descendants:
        size *= len(variants)
    if size > maximum:
        raise ValueError("dense oracle vertex budget")
    vertices = []
    for high in range(count):
        weights = [delta] * count
        weights[high] += ONE - count * delta
        for chosen in product(*descendants):
            distribution = {}
            for weight, child_distribution in zip(weights, chosen):
                for token, probability in child_distribution.items():
                    distribution[token] = weight * probability
            vertices.append(distribution)
    return tuple(vertices)


def dense_statistics(root, children, floors, component_rows, gates, labels, weights):
    tokens = leaves(root, children)
    matrices = [dense_component(root, children, rows) for rows in component_rows]
    counts = [{v: ZERO for v in tokens} for _ in matrices]
    gradient = [{v: ZERO for v in tokens} for _ in matrices]
    likelihoods = []
    for gate, label, weight in zip(gates, labels, weights):
        normalizer = sum(gate, ZERO)
        denominator = sum((p * row[label] for p, row in zip(gate, matrices)), ZERO)
        if normalizer <= ZERO or denominator <= ZERO:
            raise ValueError("positive likelihood and gate sum required")
        likelihoods.append(denominator / normalizer)
        for index, (p, row) in enumerate(zip(gate, matrices)):
            # Gradient is formed directly from likelihood, independent of C/P.
            gradient[index][label] -= weight * p / denominator
            counts[index][label] += weight * p * row[label] / denominator
    corners = all_vertices(root, children, floors)
    minimum = sum((min(sum((g[v] * point[v] for v in tokens), ZERO)
                           for point in corners) for g in gradient), ZERO)
    at_parent = sum((sum((g[v] * row[v] for v in tokens), ZERO)
                     for g, row in zip(gradient, matrices)), ZERO)
    total = sum(weights, ZERO)
    assert at_parent == -total
    assert sum((sum(row.values(), ZERO) for row in counts), ZERO) == total
    gap = at_parent - minimum
    assert gap >= ZERO
    return dict(leaf_probabilities=matrices, counts=counts, gradient=gradient,
                likelihoods=tuple(likelihoods), raw_total=total, raw_gap=gap,
                mean_gap=gap / total if total else None, vertices=len(corners))


def dense_node_coefficients(root, children, parent_rows, counts, kappa):
    parent = dense_component(root, children, parent_rows)
    total = sum(counts.values(), ZERO)
    coefficients = {}
    for node, offspring in children.items():
        coefficient = []
        for child in offspring:
            subtree = leaves(child, children)
            coefficient.append(sum((counts[v] for v in subtree), ZERO)
                               + kappa * total * sum((parent[v] for v in subtree), ZERO))
        coefficients[node] = tuple(coefficient)
    return coefficients


def enumerate_waterfill(coefficients, lower, parent):
    """Enumerate all active sets, including zero coefficients, with exact KKT."""
    m = len(coefficients)
    if not any(coefficients):
        return tuple(parent)
    solutions = set()
    for active in product((False, True), repeat=m):
        numerator = sum((a for a, bounded in zip(coefficients, active) if not bounded), ZERO)
        denominator = ONE - sum((ell for ell, bounded in zip(lower, active) if bounded), ZERO)
        if numerator <= ZERO or denominator <= ZERO:
            continue
        lagrange = numerator / denominator
        candidate = tuple(ell if bounded else a / lagrange
                          for a, ell, bounded in zip(coefficients, lower, active))
        if any(x < ell or x <= ZERO for x, ell in zip(candidate, lower)):
            continue
        if sum(candidate, ZERO) != ONE:
            continue
        if any(a / x > lagrange if x == ell else a / x != lagrange
               for a, x, ell in zip(coefficients, candidate, lower)):
            continue
        solutions.add(candidate)
    if len(solutions) != 1:
        raise AssertionError(("nonunique or missing oracle optimum", solutions))
    return next(iter(solutions))

