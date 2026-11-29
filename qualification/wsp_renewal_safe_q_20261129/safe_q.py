"""Task-supervised Q147 halfspace compilation; no neural loss gradient or BP."""
from fractions import Fraction
import itertools
import numpy as np

MARGIN = 1e-8
MAX_ROWS = 200000
MAX_SWEEPS = 64
MAX_COORDINATES = 2000000


def charge(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def margin(scores, winner, rival, force=False):
    if force and (winner in (1, 2, 3) or rival in (1, 2, 3)):
        return MARGIN
    gap = float(scores[winner] - scores[rival])
    if gap > 0:
        return min(MARGIN, gap / 2)
    return 0.0 if winner < rival else MARGIN


def local_projection(scores, mask, target, work):
    """Minimum Q-output displacement for one fixed tie-aware winning target."""
    charge(work, "local_projection_attempts")
    fixed = [a for a in (0, 4, 5) if mask[a] and a != target]
    mutable = [a for a in (1, 2, 3) if mask[a] and a != target]
    parent = np.asarray(scores[1:4], dtype=float)
    if target in (0, 4, 5):
        if any(scores[target] - scores[a] < margin(scores, target, a, force=True) for a in fixed):
            charge(work, "fixed_rival_contradictions")
            return None
        point = parent.copy()
        for a in mutable:
            point[a - 1] = min(point[a - 1], scores[target] - margin(scores, target, a, force=True))
    else:
        floor = max(scores[a] + margin(scores, target, a, force=True) for a in fixed)
        breakpoints = [scores[a] + margin(scores, target, a, force=True) for a in mutable]
        candidates = []
        for flags in itertools.product((False, True), repeat=len(mutable)):
            active = [v for v, on in zip(breakpoints, flags) if on]
            height = max(floor, (parent[target - 1] + sum(active)) / (1 + len(active)))
            point = parent.copy()
            point[target - 1] = height
            for a in mutable:
                point[a - 1] = min(point[a - 1], height - margin(scores, target, a, force=True))
            candidates.append((float(np.sum((point - parent) ** 2)), height, point))
            charge(work, "local_active_sets")
        point = min(candidates, key=lambda row: (row[0], row[1]))[2]
    return point - parent


def old_context(checked, actions, work, budget):
    """Exact old-policy values/advantages and a maximum positive single path."""
    n, order, initial, masks, terminal, edges, _, _ = checked
    values = [Fraction(0) for _ in range(n)]
    q = [row.copy() for row in terminal]
    for node in reversed(order):
        budget(); charge(work, "exact_old_value_nodes")
        for offset, outgoing in enumerate(edges[node]):
            if masks[node][offset + 1]:
                q[node][offset + 1] = sum(
                    (p * (values[after] - fee) for p, after, fee in outgoing), Fraction(0))
                charge(work, "exact_old_q_edges", len(outgoing))
        values[node] = q[node][actions[node]]
    advantage = [[value - values[i] for value in row] for i, row in enumerate(q)]
    charge(work, "exact_advantage_terms", n * 6)
    budget()
    if any(advantage[i][actions[i]] != 0 for i in range(n)):
        raise ArithmeticError("old selected advantage must be algebraically zero")
    weights = [Fraction(0) for _ in range(n)]
    previous = [None for _ in range(n)]
    weights[initial] = Fraction(1)
    for node in order:
        budget()
        action = actions[node]
        if weights[node] > 0 and action in (1, 2, 3):
            for edge_index, (p, after, _) in enumerate(edges[node][action - 1]):
                charge(work, "exact_old_path_edges")
                candidate = weights[node] * p
                predecessor = (node, edge_index)
                if candidate > 0 and (candidate > weights[after] or
                        (candidate == weights[after] and predecessor < previous[after])):
                    weights[after], previous[after] = candidate, predecessor
    return dict(values=values, advantage=advantage, path_weights=weights,
                previous=previous, initial=initial)


def path_nodes(context, target):
    nodes, node = [], target
    while node != context["initial"]:
        predecessor = context["previous"][node]
        if predecessor is None:
            raise ValueError("target lacks a positive incumbent path")
        node = predecessor[0]
        nodes.append(node)
    return list(reversed(nodes))


def select_target(worlds, work, budget):
    selected = None
    for world, item in enumerate(worlds):
        context = item["context"]
        for node, weight in enumerate(context["path_weights"]):
            if weight <= 0:
                continue
            budget()
            h = item["H"][node]
            for target in np.flatnonzero(item["masks"][node]):
                target = int(target)
                advantage = context["advantage"][node][target]
                if advantage <= 0:
                    continue
                response = local_projection(item["scores"][node], item["masks"][node], target, work)
                if response is None:
                    continue
                norm = float(np.linalg.norm(response) / np.linalg.norm(h))
                gain_bound = weight * advantage
                key = (norm, -gain_bound, item["world_index"], node, target)
                if selected is None or key < selected["key"]:
                    selected = dict(key=key, world=world, node=node, target=target,
                        path_gain_bound=gain_bound,
                        local_delta=response[:, None] * h[None, :] / float(h @ h))
    return selected

def constraints(worlds, selected, work, budget):
    """All-node safety, one old positive path, and one advantageous winner."""
    rows, rhs, identities, seen = [], [], [], set()

    def add(world, node, winner, rival, force=False):
        key = (world, node, winner, rival)
        if key in seen:
            charge(work, "duplicate_constraints")
            return
        seen.add(key)
        item = worlds[world]
        h, scores = item["H"][node], item["scores"][node]
        row = np.zeros((3, 49))
        if winner in (1, 2, 3):
            row[winner - 1] += h
        if rival in (1, 2, 3):
            row[rival - 1] -= h
        bound = margin(scores, winner, rival, force) - float(scores[winner] - scores[rival])
        if not np.any(row):
            charge(work, "zero_row_constraints")
            if bound > 0:
                raise ValueError("ZERO_ROW_CONTRADICTION: " + repr(key))
            return
        if len(rows) >= MAX_ROWS:
            raise ValueError("fixed constraint count exceeded")
        rows.append(row.reshape(-1)); rhs.append(bound); identities.append(key)
        charge(work, "affine_constraints")

    for world, item in enumerate(worlds):
        for node, legal in enumerate(item["masks"]):
            budget()
            winner = int(item["actions"][node])
            for rival in np.flatnonzero(legal):
                if item["context"]["advantage"][node][int(rival)] < 0:
                    add(world, node, winner, int(rival))
    world, node, target = selected["world"], selected["node"], selected["target"]
    item = worlds[world]
    path = path_nodes(item["context"], node)
    for prior in path:
        winner = int(item["actions"][prior])
        for rival in np.flatnonzero(item["masks"][prior]):
            if rival != winner:
                add(world, prior, winner, int(rival))
    for rival in np.flatnonzero(item["masks"][node]):
        if rival != target:
            add(world, node, target, int(rival), force=True)
    if not rows:
        raise ValueError("no variable target constraint")
    return np.asarray(rows), np.asarray(rhs), identities, path


def solve_dual(matrix, rhs, work, budget):
    """Cyclic dual coordinate ascent; every returned multiplier is nonnegative."""
    matrix, rhs = np.asarray(matrix, float), np.asarray(rhs, float)
    m, n = matrix.shape
    if not 0 < m <= MAX_ROWS or not 0 < n <= 147 or rhs.shape != (m,):
        raise ValueError("bounded QP dimensions")
    if not np.isfinite(matrix).all() or not np.isfinite(rhs).all():
        raise ValueError("finite QP required")
    charge(work, "constraint_norm_rows", m)
    squares = np.sum(matrix * matrix, axis=1)
    if np.any(squares <= 0):
        raise ValueError("zero rows must be resolved before solving")
    multipliers, delta = np.zeros(m), np.zeros(n)
    visits, trace, converged = 0, [], False
    for sweep in range(MAX_SWEEPS):
        budget()
        for index, row in enumerate(matrix):
            if visits >= MAX_COORDINATES:
                break
            if visits % 128 == 0:
                budget()
            charge(work, "dual_coordinate_visits"); visits += 1
            value = max(0.0, multipliers[index] +
                        (rhs[index] - float(row @ delta)) / squares[index])
            change = value - multipliers[index]
            if change:
                delta += change * row
                multipliers[index] = value
                charge(work, "nonzero_dual_updates")
        delta = matrix.T @ multipliers
        residual = rhs - matrix @ delta
        budget()
        charge(work, "full_primal_dual_sweeps")
        primal = float(delta @ delta) / 2
        dual = float(rhs @ multipliers) - primal
        violation = float(max(0.0, residual.max()))
        gap = primal - dual
        trace.append(dict(sweep=sweep + 1, coordinate_visits=visits,
                          maximum_violation=violation, primal=primal, dual=dual, gap=gap))
        if not np.isfinite(delta).all() or not np.isfinite(multipliers).all():
            raise ArithmeticError("nonfinite dual iterate")
        if violation <= 1e-10 and abs(gap) <= 1e-9 * (1 + primal):
            converged = True
            break
        if visits >= MAX_COORDINATES:
            break
    return delta, multipliers, dict(converged=converged, trace=trace,
        optimality_scope="numerical recorded affine QP, not globally optimal neural policy")


def exact_dual(matrix, rhs, multipliers, parent_q, work, budget):
    """A lower bound for the recorded dyadic halfspaces, independent of convergence."""
    if np.any(multipliers < 0) or not np.isfinite(multipliers).all():
        raise ValueError("nonnegative finite dual vector required")
    vector = [Fraction(0) for _ in range(matrix.shape[1])]
    linear = Fraction(0)
    for index in np.flatnonzero(multipliers):
        budget(); charge(work, "exact_dual_support_rows")
        scale = Fraction(float(multipliers[index]))
        linear += scale * Fraction(float(rhs[index]))
        for col in np.flatnonzero(matrix[index]):
            vector[int(col)] += scale * Fraction(float(matrix[index, col]))
            charge(work, "exact_dual_products")
    lower = linear - sum((v * v for v in vector), Fraction(0)) / 2
    q_squared = sum((Fraction(float(v)) ** 2 for v in np.asarray(parent_q).flat), Fraction(0))
    return dict(lower_bound=lower, original_ball_objective_bound=q_squared / 8,
                recorded_constraint_ball_excluded=8 * lower > q_squared)
