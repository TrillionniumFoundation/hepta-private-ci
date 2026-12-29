#!/usr/bin/env python3
"""Exact finite checks for FACTOR_CUE_ROUTING.md; no floating-point algebra."""

import argparse
from collections import deque
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def zeros(rows, columns):
    return [[F(0) for _ in range(columns)] for _ in range(rows)]


def identity(size):
    return [[F(i == j) for j in range(size)] for i in range(size)]


def transpose(matrix):
    return [list(row) for row in zip(*matrix)]


def multiply(left, right):
    columns = transpose(right)
    return [[sum((x * y for x, y in zip(row, col)), F(0))
             for col in columns] for row in left]


def mv(matrix, vector):
    return [sum((x * y for x, y in zip(row, vector)), F(0))
            for row in matrix]


def add(left, right):
    return [[x + y for x, y in zip(a, b)] for a, b in zip(left, right)]


def outer(left, right):
    return [[x * y for y in right] for x in left]


def subvec(left, right):
    return [x - y for x, y in zip(left, right)]


def norm_inf(vector):
    return max(abs(x) for x in vector)


def induced_inf(matrix):
    return max(sum((abs(x) for x in row), F(0)) for row in matrix)


def rref(matrix):
    result = [list(map(F, row)) for row in matrix]
    pivot_columns = []
    pivot_row = 0
    for column in range(len(result[0])):
        pivot = next((row for row in range(pivot_row, len(result))
                      if result[row][column]), None)
        if pivot is None:
            continue
        result[pivot_row], result[pivot] = result[pivot], result[pivot_row]
        scale = result[pivot_row][column]
        result[pivot_row] = [value / scale for value in result[pivot_row]]
        for row in range(len(result)):
            if row == pivot_row:
                continue
            scale = result[row][column]
            result[row] = [a - scale * b for a, b in
                           zip(result[row], result[pivot_row])]
        pivot_columns.append(column)
        pivot_row += 1
        if pivot_row == len(result):
            break
    return result, pivot_columns


def rank(matrix):
    return len(rref(matrix)[1])


def solve(matrix, target, free_seed=F(0)):
    """Solve a consistent rational system; choose declared free coordinates."""
    width = len(matrix[0])
    reduced, pivots = rref([row + [value] for row, value in zip(matrix, target)])
    require(width not in pivots, "inconsistent exact interpolation system")
    free = [j for j in range(width) if j not in pivots]
    result = [F(0)] * width
    for j in free:
        result[j] = free_seed * (j + 1)
    for row, column in enumerate(pivots):
        result[column] = reduced[row][-1] - sum(
            (reduced[row][j] * result[j] for j in free), F(0))
    require(mv(matrix, result) == target, "exact system residual")
    return result


def inverse(matrix):
    size = len(matrix)
    require(rank(matrix) == size, "inverse requires full rank")
    return transpose([solve(matrix, col) for col in identity(size)])


def pair_vector(m, n, left, right):
    result = [F(0)] * (m + n)
    result[left] = result[m + right] = F(1)
    return result


def incidence(m, n, edges):
    return transpose([pair_vector(m, n, i, j) for i, j in edges])


def graph_adjacency(m, n, edges):
    adjacency = [[] for _ in range(m + n)]
    for index, (i, j) in enumerate(edges):
        adjacency[i].append((m + j, index))
        adjacency[m + j].append((i, index))
    return adjacency


def path_coefficients(m, n, edges, left, right):
    adjacency = graph_adjacency(m, n, edges)
    target = m + right
    previous = {left: None}
    queue = deque([left])
    while queue and target not in previous:
        current = queue.popleft()
        for neighbor, edge in adjacency[current]:
            if neighbor not in previous:
                previous[neighbor] = (current, edge)
                queue.append(neighbor)
    require(target in previous, "requested endpoints are disconnected")
    path = []
    current = target
    while current != left:
        current, edge = previous[current]
        path.append(edge)
    path.reverse()
    require(len(path) % 2 == 1, "bipartite cross-side path length")
    alpha = [F(0)] * len(edges)
    for index, edge in enumerate(path):
        alpha[edge] += F(1 if index % 2 == 0 else -1)
    require(sum(alpha, F(0)) == 1, "affine coefficient sum")
    require(mv(incidence(m, n, edges), alpha) ==
            pair_vector(m, n, left, right), "signed path cancellation")
    return alpha


def learn_router(cues, targets, variant=0, affine=False):
    """Only observed cues and labels enter this solver; U is not an input."""
    design = transpose(cues)
    if affine:
        design = [row + [F(1)] for row in design]
    rows = [solve(design, target, F((output + 1) * variant, 7))
            for output, target in enumerate(targets)]
    if affine:
        return [row[:-1] for row in rows], [row[-1] for row in rows]
    return rows, [F(0)] * len(rows)


def predict(router, bias, cue):
    return [a + b for a, b in zip(mv(router, cue), bias)]


def correct_pair(scores, m, left, right):
    groups = [(scores[:m], left), (scores[m:], right)]
    return all(all(group[expected] > value for j, value in enumerate(group)
                   if j != expected) for group, expected in groups)


def rational_orthogonal(size):
    result = identity(size)
    for pairs in [((0, 4), (1, 5), (2, 6), (3, 7)),
                  ((0, 1), (2, 3), (4, 5), (6, 7))]:
        layer = identity(size)
        for a, b in pairs:
            layer[a][a] = layer[b][b] = F(3, 5)
            layer[a][b], layer[b][a] = -F(4, 5), F(4, 5)
        result = multiply(layer, result)
    require(multiply(transpose(result), result) == identity(size),
            "rational orthogonality")
    return result


def connected_checks():
    m = n = 4
    edges = [(i, j) for i in range(m) for j in (i, (i + 1) % n)]
    b = incidence(m, n, edges)
    q = [F(1)] * m + [F(-1)] * n
    require(mv(transpose(b), q) == [F(0)] * len(edges), "q nullspace")
    require(rank(b) == m + n - 1, "connected incidence rank")
    triangular = identity(m + n)
    for i in range(m + n - 1):
        triangular[i][i + 1] = F(1, 3)
    transformations = [("rational_triangular", triangular),
                       ("rational_orthogonal", rational_orthogonal(m + n))]
    reports = []
    for name, u in transformations:
        require(multiply(u, inverse(u)) == identity(m + n), "invertible U")
        cues = multiply(u, b)
        require(rank(cues) == 7, "unknown transform preserves observed rank")
        routers = [learn_router(cues, b, variant) for variant in (0, 1)]
        routers.append(learn_router(cues, b, 1, affine=True))
        require(routers[0][0] != routers[1][0], "distinct linear extensions")
        max_path = 0
        for i in range(m):
            for j in range(n):
                target = pair_vector(m, n, i, j)
                alpha = path_coefficients(m, n, edges, i, j)
                length = sum(abs(x) for x in alpha)
                require(mv(cues, alpha) == mv(u, target), "cue path identity")
                max_path = max(max_path, int(length))
                if (i, j) not in edges:
                    require(length == 3, "eight-cycle unseen path length")
                for router, bias in routers:
                    actual = predict(router, bias, mv(u, target))
                    require(actual == target, "unseen exact target extension")
                    require(correct_pair(actual, m, i, j), "exact factor argmax")
        reports.append(dict(transform=name, observed_rank=rank(cues),
                            observed_edges=len(edges), pair_count=m * n,
                            linear_routers=2, affine_routers=1,
                            maximum_shortest_path=max_path))
    return edges, reports


def disconnected_checks():
    m = n = 4
    edges = [(i, j) for group in ((0, 1), (2, 3))
             for i in group for j in group]
    b = incidence(m, n, edges)
    q1 = list(map(F, (1, 1, 0, 0, -1, -1, 0, 0)))
    q2 = list(map(F, (0, 0, 1, 1, 0, 0, -1, -1)))
    require(rank(b) == 6, "two-component incidence rank")
    for q in (q1, q2):
        require(mv(transpose(b), q) == [F(0)] * len(edges), "component nullspace")
    first = identity(8)
    shift = [F(0)] * 8
    shift[1] = F(2)
    second = add(first, outer(shift, q1))
    require(multiply(first, b) == b and multiply(second, b) == b,
            "two extensions interpolate every observed edge")
    target = pair_vector(m, n, 0, 2)
    a, changed = mv(first, target), mv(second, target)
    require(a != changed and correct_pair(a, m, 0, 2), "cross-component nonuniqueness")
    require(changed[1] > changed[0], "explicit alternative changes left argmax")
    augmented = [row + [x] for row, x in zip(b, target)]
    require(rank(augmented) == 7, "cross-component pair outside observed span")
    projection = identity(8)
    for q in (q1, q2):
        squared_norm = sum((x * x for x in q), F(0))
        projection = add(projection, outer([-x / squared_norm for x in q], q))
    require(projection == transpose(projection), "symmetric projection")
    require(multiply(projection, projection) == projection, "idempotent projection")
    require(multiply(projection, b) == b and rank(projection) == 6,
            "projection interpolates with observed range")
    for i in range(m):
        for j in range(n):
            require(correct_pair(mv(projection, pair_vector(m, n, i, j)), m, i, j),
                    "minimum-norm projection argmax remains correct")
    require(mv(projection, target) != target, "correct argmax is not exact concat")
    return dict(observed_rank=6, components=2, observed_edges=len(edges),
                cross_pair=[0, 2], first_extension_output=a,
                second_extension_output=changed,
                minimum_norm_projection_output=mv(projection, target),
                minimum_norm_argmax_correct_pairs=16)


def sharp_router(epsilon):
    h = [epsilon * x for x in (1, -1, -1, 1, -1, 0, 2, 0)]
    direction = [F(-1), F(1)] + [F(0)] * 6
    return add(identity(8), outer(direction, h))


def approximation_checks(edges):
    b = incidence(4, 4, edges)
    reports = []
    for epsilon in (F(1, 10), F(1, 6), F(1, 5)):
        router = sharp_router(epsilon)
        residuals = [subvec(mv(router, target), target) for target in transpose(b)]
        require(max(map(norm_inf, residuals)) == epsilon, "sharp observed residual")
        for i, j in edges:
            require(correct_pair(mv(router, pair_vector(4, 4, i, j)), 4, i, j),
                    "all observed argmax remain correct")
        for i in range(4):
            for j in range(4):
                target = pair_vector(4, 4, i, j)
                alpha = path_coefficients(4, 4, edges, i, j)
                actual_error = subvec(mv(router, target), target)
                propagated = mv(transpose(residuals), alpha)
                require(actual_error == propagated, "clean residual propagation")
                bound = sum((abs(x) for x in alpha), F(0)) * epsilon
                require(norm_inf(actual_error) <= bound, "path residual bound")
                if bound < F(1, 2):
                    require(correct_pair(mv(router, target), 4, i, j), "strict margin guarantee")
        selected = mv(router, pair_vector(4, 4, 0, 2))
        require(selected[0] == 1 - 3 * epsilon and selected[1] == 3 * epsilon,
                "sharp unseen score formula")
        if epsilon == F(1, 6):
            require(selected[0] == selected[1], "equality can tie")
        if epsilon == F(1, 5):
            require(selected[1] > selected[0], "observed correct is insufficient")
        reports.append(dict(observed_residual=epsilon, unseen_pair=[0, 2],
                            unseen_left_scores=selected[:4],
                            unique_correct=correct_pair(selected, 4, 0, 2)))
    return reports


def noisy_checks(edges):
    router = sharp_router(F(1, 100))
    bias = [F((j % 3) - 1, 500) for j in range(8)]
    noise = [[F(((e + 1) * (j + 2)) % 7 - 3, 1000)
              for j in range(8)] for e in range(len(edges))]
    clean = transpose(incidence(4, 4, edges))
    residuals = [subvec(predict(router, bias, [x + z for x, z in zip(cue, xi)]), cue)
                 for cue, xi in zip(clean, noise)]
    epsilon = max(map(norm_inf, residuals))
    sigma = max(map(norm_inf, noise))
    lipschitz = induced_inf(router)
    largest_actual = largest_bound = F(0)
    for i in range(4):
        for j in range(4):
            target = pair_vector(4, 4, i, j)
            xi = [F(((i + 1) * (j + 2) + k) % 5 - 2, 1000) for k in range(8)]
            alpha = path_coefficients(4, 4, edges, i, j)
            score = predict(router, bias, [x + z for x, z in zip(target, xi)])
            actual = subvec(score, target)
            weighted_residual = mv(transpose(residuals), alpha)
            noise_delta = subvec(xi, mv(transpose(noise), alpha))
            rhs = [a + b for a, b in zip(weighted_residual, mv(router, noise_delta))]
            require(actual == rhs, "noisy affine residual identity")
            beta = sum((abs(x) for x in alpha), F(0))
            bound = beta * epsilon + lipschitz * (norm_inf(xi) + beta * sigma)
            require(norm_inf(actual) <= bound, "noisy deterministic bound")
            require(bound < F(1, 2) and correct_pair(score, 4, i, j),
                    "noisy margin sufficient condition")
            largest_actual = max(largest_actual, norm_inf(actual))
            largest_bound = max(largest_bound, bound)
    return dict(observed_residual=epsilon, observed_noise_bound=sigma,
                router_induced_infinity_norm=lipschitz,
                maximum_actual_score_error=largest_actual,
                maximum_propagated_bound=largest_bound,
                checked_pairs=16)


def serializable(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [serializable(item) for item in value]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    edges, connected = connected_checks()
    report = dict(schema="hepta.factor-cue-exact-check.v1", status="passed",
                  arithmetic="fractions.Fraction; exact rational elimination",
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  connected=connected, disconnected=disconnected_checks(),
                  approximate=approximation_checks(edges), noisy=noisy_checks(edges),
                  frozen_cloud_experiment_modified=False,
                  claimed_independent_users=0)
    encoded = json.dumps(serializable(report), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.output.exists():
            require(args.output.read_text() == encoded, "refuse differing output overwrite")
        else:
            with args.output.open("x") as handle:
                handle.write(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
