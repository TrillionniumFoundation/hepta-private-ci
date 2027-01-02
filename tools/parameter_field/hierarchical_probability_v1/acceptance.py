"""Directed dyadic proxy bounds and finite-precision acceptance decisions."""
from .arithmetic import ONE, ZERO, require
from .solver import row_problems, decrease_bound
from .statistics import check_summary


def directed(value, precision, upward, budget):
    require(type(precision) is int and 1 <= precision <= 128, "bound precision")
    scaled = budget.mul(value, 1 << precision)
    numerator = (-(-scaled.numerator // scaled.denominator) if upward
                 else scaled.numerator // scaled.denominator)
    return budget.div(numerator, 1 << precision)


def inner_gap_upper(model, summary, candidate, c, kappa, precision, budget):
    """Upper bound without accumulating coprime denominators across nodes."""
    require(type(precision) is int and 1 <= precision <= 128, "bound precision")
    require(candidate.tree.identity == model.tree.identity and len(candidate.rows) == len(model.rows),
            "candidate structure")
    total, checked = ZERO, set()
    for j, node, a, ell, _ in row_problems(model, summary, c, kappa, budget):
        q = candidate.rows[j][model.tree.slots[node]]
        require(all(budget.compare(value, lower) >= 0 for value, lower in zip(q, ell)),
                "saved candidate retention")
        lower_z, upper_z = [], []
        for weight, value in zip(a, q):
            z = budget.div(-weight, value)
            lower_z.append(directed(z, precision, False, budget))
            upper_z.append(directed(z, precision, True, budget))
        dot_upper = ZERO
        for z, value, lower in zip(upper_z, q, ell):
            term = budget.mul(z, budget.sub(value, lower))
            dot_upper = directed(budget.add(dot_upper, term), precision, True, budget)
        minimum = min(lower_z)
        remainder = budget.sub(ONE, budget.total(ell))
        bound = directed(budget.sub(dot_upper, budget.mul(remainder, minimum)), precision, True, budget)
        total = budget.add(total, max(ZERO, bound))
        checked.add((j, node))
    for j, component in enumerate(candidate.rows):
        for slot, row in enumerate(component):
            if (j, model.tree.internal[slot]) not in checked:
                require(row == model.rows[j][slot], "unseen subtree row changed")
    return total


def log_inverse_upper(value, budget):
    """log(1/value) <= .7*ceil(log2(1/value)), by exp(.7)>2."""
    value = budget.value(value)
    require(ZERO < value <= ONE, "log bound domain")
    power, scaled = 0, value
    while scaled < ONE:
        scaled = budget.mul(scaled, 2)
        power += 1
    return budget.div(budget.mul(7, power), 10)


def assess(model, summary, candidate, gap_lower, gap_upper, count_error,
           c, kappa, epsilon, precision, budget):
    """Conditional on trustworthy current-parent count/gap enclosures."""
    check_summary(model, summary, budget)
    c, kappa = budget.value(c, input_value=True), budget.value(kappa, input_value=True)
    require(ZERO < c < ONE and kappa >= ZERO and type(precision) is int and 1 <= precision <= 128,
            "acceptance profile")
    lower, upper, error, eps = (budget.value(v) for v in (gap_lower, gap_upper, count_error, epsilon))
    require(ZERO <= lower <= upper and error >= ZERO and eps > ZERO, "acceptance bounds")
    weight = summary.weight
    require(weight > ZERO, "positive weight required")
    target = budget.mul(weight, eps)
    if budget.compare(upper, target) <= 0:
        return {"status": "epsilon_optimal", "parent": model.identity,
                "mean_gap_upper": budget.div(upper, weight), "candidate_adopted": False}
    half_epsilon = budget.div(eps, 2)
    decrease = decrease_bound(model, c, kappa, half_epsilon, budget)
    tau = budget.mul(log_inverse_upper(decrease["s_min"], budget),
                     budget.mul(budget.add(ONE, kappa), error))
    eta = inner_gap_upper(model, summary, candidate, c, kappa, precision, budget)
    allowance = budget.div(budget.mul(weight, decrease["d"]), 2)
    accepted = (budget.compare(lower, budget.mul(weight, half_epsilon)) >= 0
                and budget.compare(budget.add(eta, tau), allowance) <= 0)
    return {"status": "accepted_update" if accepted else "inconclusive",
            "parent": model.identity, "candidate": candidate.identity,
            "raw_inner_gap_upper": eta, "raw_count_error_charge_upper": tau,
            "raw_error_allowance": allowance, "candidate_adopted": accepted,
            "mean_loss_decrease_lower": budget.div(decrease["d"], 2) if accepted else ZERO}
