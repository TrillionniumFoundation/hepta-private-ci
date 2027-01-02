"""Nonnegative active-set row solves and the common hierarchical MM update."""
from .arithmetic import ONE, ZERO, require
from .model import Model
from .statistics import check_summary


def solve_row(coefficients, lower, anchor, budget):
    """Minimize -sum(a log(q)) with positive floors and nonnegative coefficients."""
    require(all(type(row) in (tuple, list) for row in (coefficients, lower, anchor)), "row input")
    require(2 <= len(coefficients) <= 32 and len(coefficients) == len(lower) == len(anchor),
            "solver row shape")
    a, ell, old = (tuple(budget.value(v) for v in row) for row in (coefficients, lower, anchor))
    require(all(v >= ZERO for v in a) and all(v > ZERO for v in ell), "solver signs")
    require(budget.total(ell) < ONE and budget.total(old) == ONE, "solver simplex")
    require(all(budget.compare(q, floor) >= 0 for q, floor in zip(old, ell)), "anchor feasibility")
    if budget.total(a) == ZERO:
        return old, None
    fixed = {i for i, value in enumerate(a) if value == ZERO}
    for _ in range(len(a) + 1):
        free = tuple(i for i in range(len(a)) if i not in fixed)
        require(free, "empty active set")
        remainder = budget.sub(ONE, budget.total(ell[i] for i in fixed))
        lagrange = budget.div(budget.total(a[i] for i in free), remainder)
        require(lagrange > ZERO, "nonpositive multiplier")
        proposal = tuple(ell[i] if i in fixed else budget.div(a[i], lagrange)
                         for i in range(len(a)))
        violated = {i for i in free if budget.compare(proposal[i], ell[i]) < 0}
        if violated:
            fixed.update(violated)
            continue
        require(budget.total(proposal) == ONE, "solver row residual")
        for i, value in enumerate(proposal):
            ratio = budget.div(a[i], value)
            require(budget.compare(ratio, lagrange) <= 0, "KKT dual residual")
            if value > ell[i]:
                require(ratio == lagrange, "KKT free residual")
        return proposal, lagrange
    raise AssertionError("finite active-set loop exceeded")


def row_problems(model, summary, c, kappa, budget):
    """Common frozen-parent proxy; unseen subtree rows have their old optimum."""
    check_summary(model, summary, budget)
    c, kappa = budget.value(c, input_value=True), budget.value(kappa, input_value=True)
    require(ZERO < c < ONE and kappa >= ZERO, "retention or proximal factor")
    active, component_mass = set(), [ZERO] * len(model.rows)
    child_counts = [dict() for _ in model.rows]
    for token, counts in summary.counts:
        path = model.tree.token_path(token)
        active.update(node for node, _ in path)
        for j, count in enumerate(counts):
            component_mass[j] = budget.add(component_mass[j], count)
            if count == ZERO:
                continue
            for node, edge in path:
                child = model.tree.children[node][edge]
                child_counts[j][child] = budget.add(child_counts[j].get(child, ZERO), count)
    for j, mass in enumerate(component_mass):
        if mass == ZERO:
            continue
        for node in sorted(active):
            old = model.rows[j][model.tree.slots[node]]
            coefficients, lower = [], []
            parent_mass = model.node_mass(j, node, budget)
            factor = budget.mul(budget.mul(kappa, mass), parent_mass)
            for child, q in zip(model.tree.children[node], old):
                coefficients.append(budget.add(child_counts[j].get(child, ZERO), budget.mul(factor, q)))
                retained = budget.mul(c, q)
                floor = model.tree.deltas[node]
                lower.append(retained if budget.compare(retained, floor) >= 0 else floor)
            yield j, node, tuple(coefficients), tuple(lower), old


def step(model, summary, c, kappa, budget):
    """One exact minimizer of the common proxy in the frozen retention domain."""
    rows = [list(component) for component in model.rows]
    solved, changed = 0, 0
    for j, node, a, ell, old in row_problems(model, summary, c, kappa, budget):
        row, _ = solve_row(a, ell, old, budget)
        rows[j][model.tree.slots[node]] = row
        solved += 1
        changed += row != old
    candidate = Model.build(model.tree, rows, budget)
    return candidate, {"row_solves": solved, "changed_rows": changed,
                       "parent": model.identity, "candidate": candidate.identity}


def inner_gap(model, summary, candidate, c, kappa, budget):
    """Sum of exact node proxy gaps for an actual saved candidate."""
    require(type(candidate) is Model and candidate.tree.identity == model.tree.identity
            and len(candidate.rows) == len(model.rows), "candidate structure")
    total, checked = ZERO, set()
    for j, node, a, ell, _ in row_problems(model, summary, c, kappa, budget):
        q = candidate.rows[j][model.tree.slots[node]]
        require(all(budget.compare(value, lower) >= 0 for value, lower in zip(q, ell)),
                "saved candidate retention")
        z = tuple(budget.div(-weight, value) for weight, value in zip(a, q))
        minimum = z[0]
        for value in z[1:]:
            if budget.compare(value, minimum) < 0:
                minimum = value
        linear_min = budget.add(budget.total(budget.mul(value, lower) for value, lower in zip(z, ell)),
                                budget.mul(budget.sub(ONE, budget.total(ell)), minimum))
        gap = budget.sub(-budget.total(a), linear_min)
        require(gap >= ZERO, "negative inner gap")
        total = budget.add(total, gap)
        checked.add((j, node))
    for j, component in enumerate(candidate.rows):
        for slot, row in enumerate(component):
            node = model.tree.internal[slot]
            if (j, node) not in checked:
                require(row == model.rows[j][slot], "unseen subtree row changed")
    return total


def decrease_bound(model, c, kappa, epsilon, budget):
    """The exact rational d(epsilon) in the finite-stop theorem."""
    c, kappa, epsilon = (budget.value(v, input_value=True) for v in (c, kappa, epsilon))
    require(ZERO < c < ONE and kappa >= ZERO and epsilon > ZERO, "bound arguments")
    floor = min(model.tree.deltas[n] for n in model.tree.internal)
    mu, s = ONE, ONE
    for depth in range(model.tree.depth):
        s = budget.mul(s, floor)
        if depth + 1 < model.tree.depth:
            mu = budget.mul(mu, floor)
    numerator = budget.mul(budget.sub(ONE, c), mu)
    tmax = budget.div(numerator, budget.add(c, numerator))
    curvature = budget.div(budget.mul(2, budget.add(ONE, kappa)), budget.mul(s, s))
    left, right = budget.mul(tmax, epsilon), budget.div(budget.mul(epsilon, epsilon), curvature)
    result = budget.div(left if budget.compare(left, right) < 0 else right, 2)
    return {"d": result, "s_min": s, "t_max": tmax, "curvature": curvature}
