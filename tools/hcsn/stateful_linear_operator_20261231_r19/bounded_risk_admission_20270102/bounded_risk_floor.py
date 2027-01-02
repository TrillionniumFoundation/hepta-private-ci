"""Minimum shared overflow risk under bounded drift control.

For fixed resets/waits, independent cell noise and nonnegative resource
weights, the risk minimum over adapted coupled controls is attained by the
componentwise upper action. Compute an outward enclosure using complete
renewal laws, without time stepping or sampling.
"""

from decimal import Decimal
from functools import reduce
from math import gcd

from outward_decimal import Outward, encode, rational


FIELDS = {"cells", "duration", "resource_weights", "resource_initial", "resource_budget"}
CELL_FIELDS = {"beta", "diffusion", "reset", "refractory", "kind", "coordinate"}


def bounded_risk_floor(problem, upper_actions, *, precision=100, max_slots=257,
                       max_work=1_000_000):
    """Return the minimum overflow-risk enclosure; no cost-optimality claim."""
    if type(problem) is not dict or set(problem) != FIELDS:
        raise ValueError("exact bounded-risk problem fields required")
    cells, weights = problem["cells"], problem["resource_weights"]
    if type(cells) is not list or not 1 <= len(cells) <= 128:
        raise ValueError("one to 128 cells required")
    if type(weights) is not list or len(weights) != len(cells) or any(
            type(w) is not int or not 0 <= w <= 1_000_000 for w in weights):
        raise ValueError("one bounded nonnegative integer weight per cell required")
    if type(upper_actions) is not list or len(upper_actions) != len(cells):
        raise ValueError("one upper action per cell required")
    upper = [rational(u) for u in upper_actions]
    if any(u < 0 for u in upper):
        raise ValueError("upper actions must be nonnegative")
    duration = rational(problem["duration"])
    if duration < 0:
        raise ValueError("duration must be nonnegative")
    for name in ("resource_initial", "resource_budget"):
        if type(problem[name]) is not int or not 0 <= problem[name] <= 2**31-1:
            raise ValueError("bounded nonnegative integer resource quantities required")
    if type(max_slots) is not int or not 1 <= max_slots <= 1025:
        raise ValueError("resource slot budget must be in [1, 1025]")
    if type(max_work) is not int or not 1 <= max_work <= 10_000_000:
        raise ValueError("convolution work budget must be in [1, 10000000]")
    prepared = []
    for cell, action in zip(cells, upper):
        if type(cell) is not dict or set(cell) != CELL_FIELDS:
            raise ValueError("complete fixed physical cell fields required")
        beta, diffusion, reset, wait, coordinate = [rational(cell[k]) for k in
            ("beta", "diffusion", "reset", "refractory", "coordinate")]
        if diffusion <= 0 or reset <= 0 or wait <= 0:
            raise ValueError("diffusion, reset and refractory duration must be positive")
        if cell["kind"] == "active" and coordinate > 0:
            distance, available = coordinate, duration
        elif cell["kind"] == "refractory" and 0 <= coordinate < wait:
            distance, available = reset, max(0, duration-wait+coordinate)
        else:
            raise ValueError("active x>0 or refractory age in [0,h) required")
        ratio = available / wait
        support = 0 if available == 0 else -(-ratio.numerator // ratio.denominator)
        if support > 8:
            raise ValueError("complete count support exceeds eight future hits")
        prepared.append((beta-action, diffusion, distance, reset, wait, available, support))
    arithmetic = Outward(precision)
    used, budget = problem["resource_initial"], problem["resource_budget"]
    factor = reduce(gcd, weights, 0) or 1
    maximum = sum(w*row[-1] for w, row in zip(weights, prepared))
    structural = "overflow" if used > budget else ("safe" if used+maximum <= budget else None)
    cap = 0 if structural else (budget-used)//factor+1
    if cap+1 > max_slots:
        raise ValueError("complete saturated resource coordinate exceeds slot budget")
    counts, distribution, work = [], {0: arithmetic.one}, 0
    if structural is None:
        for weight, row in zip(weights, prepared):
            beta, diffusion, distance, reset, wait, available, support = row
            tails = [arithmetic.one]
            for n in range(1, support+1):
                tails.append(arithmetic.passage(beta, diffusion,
                    distance+(n-1)*reset, available-(n-1)*wait))
            tails.append(arithmetic.zero)
            probabilities = [arithmetic.probability(arithmetic.sub(a, b))
                             for a, b in zip(tails[:-1], tails[1:])]
            mass = arithmetic.zero
            for p in probabilities:
                mass = arithmetic.add(mass, p)
            if not mass[0] <= 1 <= mass[1]:
                raise ArithmeticError("complete count mass does not enclose one")
            counts.append([encode(p) for p in probabilities])
            updated = {}
            for total, mass in distribution.items():
                for count, probability in enumerate(probabilities):
                    work += 1
                    if work > max_work:
                        raise ValueError("complete convolution exceeded work budget")
                    slot = min(cap, total+(weight//factor)*count)
                    product = arithmetic.mul(mass, probability)
                    updated[slot] = arithmetic.add(updated.get(slot, arithmetic.zero), product)
            distribution = updated
        risk = arithmetic.probability(distribution.get(cap, arithmetic.zero))
    else:
        risk = arithmetic.one if structural == "overflow" else arithmetic.zero
    return dict(risk_minimum=encode(risk), structural=structural,
        attained_by="constant_componentwise_upper_action_while_active",
        upper_actions_exact=[str(u) for u in upper], complete_support=[row[-1] for row in prepared],
        count_probabilities=counts, resource_gcd=factor, resource_slots=cap+1,
        counters=dict(physical_cells=len(cells), passage_enclosures=arithmetic.passage_calls,
            series_terms=arithmetic.series_terms, convolution_products=work,
            time_steps=0, sampled_paths=0, dual_reoptimizations=0, owner_writes=0),
        precision=precision, numerical_contract="outward_decimal_interval")


def classify_budget(result, epsilon):
    """Three-way decision; an unresolved boundary never becomes a pass."""
    target = rational(epsilon)
    if not 0 <= target <= 1:
        raise ValueError("epsilon must be in [0,1]")
    lo, hi = [rational(Decimal(x)) for x in result["risk_minimum"]]
    if not 0 <= lo <= hi <= 1:
        raise ValueError("invalid risk-minimum interval")
    if hi <= target:
        return "feasible"
    if lo > target:
        return "infeasible"
    return "numerically_unresolved"
