"""Independent exhaustive-policy oracle; imports no candidate implementation."""

from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import gcd
import json
import re


DEFAULT_LIMITS = {
    "scan_radius": 32,
    "max_interior_states": 9,
    "max_channels": 3,
    "max_step": 4,
    "max_terminal_actions": 8,
    "max_policies": 25000,
    "input_bits": 32,
    "fraction_bits": 8192,
    "integer_bits": 16384,
    "counted_work_units": 100000000,
}


def ratio(x):
    return f"{x.numerator}/{x.denominator}"


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def demand(ok, message):
    if not ok:
        raise ValueError(message)


class Arithmetic:
    def __init__(self, limits):
        self.limits = limits
        self.work = 0
        self.max_fraction_bits = 0
        self.max_integer_bits = 0
        self.bareiss_updates = 0
        self.row_swaps = 0
        self.residual_equations = 0

    def tick(self):
        self.work += 1
        demand(self.work <= self.limits["counted_work_units"], "oracle work budget")

    def fraction(self, x):
        self.tick()
        x = Fraction(x)
        width = max(abs(x.numerator).bit_length(), x.denominator.bit_length())
        self.max_fraction_bits = max(self.max_fraction_bits, width)
        demand(width <= self.limits["fraction_bits"], "oracle fraction width")
        return x

    def integer(self, x):
        self.tick()
        width = abs(x).bit_length()
        self.max_integer_bits = max(self.max_integer_bits, width)
        demand(width <= self.limits["integer_bits"], "oracle integer width")
        return x

    def add(self, a, b):
        return self.fraction(a + b)

    def subtract(self, a, b):
        return self.fraction(a - b)

    def multiply(self, a, b):
        return self.fraction(a * b)

    def divide(self, a, b):
        demand(b != 0, "oracle zero divisor")
        return self.fraction(a / b)

    def total(self, values):
        out = Fraction(0)
        for value in values:
            out = self.add(out, value)
        return out


def parse_ratio(text, limits):
    demand(isinstance(text, str) and len(text) <= 80, "oracle ratio input")
    demand(re.fullmatch(r"-?(0|[1-9][0-9]*)/[1-9][0-9]*", text), "oracle ratio spelling")
    numerator, denominator = map(int, text.split("/"))
    width = max(abs(numerator).bit_length(), denominator.bit_length())
    demand(width <= limits["input_bits"], "oracle input width")
    out = Fraction(numerator, denominator)
    demand(ratio(out) == text, "oracle canonical ratio")
    return out


def parse_task(task, limits):
    demand(isinstance(task, dict), "oracle task object")
    demand(set(task) == {"prior", "odds_base", "steps", "costs", "utilities"}, "oracle task keys")
    prior = parse_ratio(task["prior"], limits)
    base = parse_ratio(task["odds_base"], limits)
    demand(0 <= prior <= 1 and base > 1, "oracle prior/base domain")
    steps = task["steps"]
    demand(isinstance(steps, list) and 1 <= len(steps) <= limits["max_channels"], "oracle channels")
    demand(all(type(d) is int and 1 <= d <= limits["max_step"] for d in steps), "oracle steps")
    demand(isinstance(task["costs"], list) and len(task["costs"]) == len(steps), "oracle costs")
    costs = tuple(parse_ratio(c, limits) for c in task["costs"])
    demand(all(c > 0 for c in costs), "oracle positive costs")
    raw = task["utilities"]
    demand(isinstance(raw, list) and 1 <= len(raw) <= limits["max_terminal_actions"], "oracle utilities")
    demand(all(isinstance(row, list) and len(row) == 2 for row in raw), "oracle utility row")
    utilities = tuple(tuple(parse_ratio(x, limits) for x in row) for row in raw)
    return prior, base, tuple(steps), costs, utilities


def bareiss_solve(matrix, rhs, arithmetic):
    """Clear each row's denominators, eliminate integers, check exact residuals."""
    n = len(rhs)
    if not n:
        return []
    whole = []
    for row, target in zip(matrix, rhs):
        denominator = 1
        for value in [*row, target]:
            denominator = arithmetic.integer(denominator // gcd(denominator, value.denominator) * value.denominator)
        whole.append([arithmetic.integer(v.numerator * (denominator // v.denominator)) for v in [*row, target]])
    previous = 1
    for column in range(n - 1):
        pivot_row = next((i for i in range(column, n) if whole[i][column]), None)
        demand(pivot_row is not None, "oracle singular policy")
        if pivot_row != column:
            whole[column], whole[pivot_row] = whole[pivot_row], whole[column]
            arithmetic.row_swaps += 1
        pivot = whole[column][column]
        for i in range(column + 1, n):
            eliminated = whole[i][column]
            for j in range(column + 1, n + 1):
                first = arithmetic.integer(whole[i][j] * pivot)
                second = arithmetic.integer(eliminated * whole[column][j])
                numerator = arithmetic.integer(first - second)
                value, remainder = divmod(numerator, previous)
                demand(remainder == 0, "oracle Bareiss nonexact division")
                whole[i][j] = arithmetic.integer(value)
                arithmetic.bareiss_updates += 1
            whole[i][column] = 0
        previous = pivot
    demand(whole[-1][-2] != 0, "oracle singular final pivot")
    solution = [Fraction(0)] * n
    for i in range(n - 1, -1, -1):
        tail = arithmetic.total(arithmetic.multiply(whole[i][j], solution[j]) for j in range(i + 1, n))
        solution[i] = arithmetic.divide(arithmetic.subtract(Fraction(whole[i][n]), tail), Fraction(whole[i][i]))
    for row, target in zip(matrix, rhs):
        found = arithmetic.total(arithmetic.multiply(a, x) for a, x in zip(row, solution))
        demand(found == target, "oracle exact policy residual")
        arithmetic.residual_equations += 1
    return solution


def run_reference(task, limits=None, on_policy=None):
    """Return independently enumerated complete optimal rows, with exact strings."""
    bound = dict(DEFAULT_LIMITS)
    if limits is not None:
        demand(isinstance(limits, dict) and set(limits) <= set(bound), "oracle limit names")
        bound.update(limits)
    demand(all(type(v) is int and v > 0 for v in bound.values()), "oracle positive limits")
    demand(all(v <= DEFAULT_LIMITS[k] for k, v in bound.items()), "oracle limits may only decrease")
    prior, base, steps, costs, utilities = parse_task(task, bound)
    arithmetic = Arithmetic(bound)
    posterior_cache, terminal_cache, probability_cache = {}, {}, {}
    zero, one = Fraction(0), Fraction(1)

    def posterior(index):
        if index not in posterior_cache:
            demand(type(index) is int and abs(index) <= bound["scan_radius"] + 2 * bound["max_step"], "oracle index extent")
            if prior in (zero, one):
                posterior_cache[index] = prior
            else:
                # Two hidden-state likelihood products, not the candidate odds helper.
                n = abs(index)
                left = arithmetic.integer(base.numerator ** n)
                right = arithmetic.integer(base.denominator ** n)
                if index < 0:
                    left, right = right, left
                numerator = arithmetic.multiply(prior, left)
                denominator = arithmetic.add(numerator, arithmetic.multiply(one - prior, right))
                posterior_cache[index] = arithmetic.divide(numerator, denominator)
        return posterior_cache[index]

    def terminal(index):
        if index not in terminal_cache:
            q = posterior(index)
            terminal_cache[index] = tuple(arithmetic.add(arithmetic.multiply(q, a), arithmetic.multiply(one - q, b)) for a, b in utilities)
        return terminal_cache[index]

    likelihood = []
    for step in steps:
        numerator = arithmetic.integer(base.numerator ** step)
        denominator = arithmetic.integer(base.denominator ** step)
        likelihood.append(arithmetic.fraction(Fraction(numerator, numerator + denominator)))

    def probability(index, channel):
        key = (index, channel)
        if key not in probability_cache:
            q, p = posterior(index), likelihood[channel]
            chance = arithmetic.add(arithmetic.multiply(q, p), arithmetic.multiply(one - q, one - p))
            plus = arithmetic.divide(arithmetic.multiply(q, p), chance)
            minus = arithmetic.divide(arithmetic.multiply(q, one - p), one - chance)
            demand(plus == posterior(index + steps[channel]), "oracle positive Bayes consistency")
            demand(minus == posterior(index - steps[channel]), "oracle negative Bayes consistency")
            probability_cache[key] = chance
        return probability_cache[key]

    radius = bound["scan_radius"]
    r0, r1 = max(u[0] for u in utilities), max(u[1] for u in utilities)
    cheapest = min(costs)
    a0 = next(u for u in utilities if u[0] == r0)
    a1 = next(u for u in utilities if u[1] == r1)
    if prior in (zero, one):
        interior = []
        tail = {"known_hidden_state": True, "left_gap_bound": "0/1", "right_gap_bound": "0/1"}
    else:
        left_bound = arithmetic.multiply(posterior(-radius), r0 - a1[0])
        right_bound = arithmetic.multiply(one - posterior(radius), r1 - a0[1])
        demand(left_bound <= cheapest and right_bound <= cheapest, "oracle unproved scan tails")
        interior = []
        for index in range(-radius, radius + 1):
            q = posterior(index)
            perfect = arithmetic.add(arithmetic.multiply(q, r0), arithmetic.multiply(one - q, r1))
            if arithmetic.subtract(perfect, max(terminal(index))) > cheapest:
                interior.append(index)
        tail = {"known_hidden_state": False, "left_gap_bound": ratio(left_bound), "right_gap_bound": ratio(right_bound)}
    demand(len(interior) <= bound["max_interior_states"], "oracle interior budget")
    demand(not interior or interior == list(range(interior[0], interior[-1] + 1)), "oracle contiguous envelope")
    size, channels = len(interior), len(steps)
    policies = (channels + 1) ** size
    demand(policies <= bound["max_policies"], "oracle exhaustive-policy budget")
    locations = {k: i for i, k in enumerate(interior)}
    optimal = [None] * size
    digest = sha256()
    linear_solves = 0
    for ordinal, policy in enumerate(product(range(channels + 1), repeat=size)):
        matrix = [[Fraction(i == j) for j in range(size)] for i in range(size)]
        rhs = [zero] * size
        for i, (index, action) in enumerate(zip(interior, policy)):
            if action == 0:
                rhs[i] = max(terminal(index))
                continue
            channel = action - 1
            chance = probability(index, channel)
            rhs[i] = -costs[channel]
            for destination, weight in ((index - steps[channel], one - chance), (index + steps[channel], chance)):
                if destination in locations:
                    j = locations[destination]
                    matrix[i][j] = arithmetic.subtract(matrix[i][j], weight)
                else:
                    rhs[i] = arithmetic.add(rhs[i], arithmetic.multiply(weight, max(terminal(destination))))
        solution = bareiss_solve(matrix, rhs, arithmetic)
        linear_solves += bool(size)
        record = {"ordinal": ordinal, "policy": policy, "A": [[ratio(x) for x in row] for row in matrix], "b": [ratio(x) for x in rhs], "x": [ratio(x) for x in solution]}
        digest.update((canonical(record) + "\n").encode("ascii"))
        if on_policy is not None:
            on_policy(json.loads(canonical(record)))
        for i, value in enumerate(solution):
            optimal[i] = value if optimal[i] is None else max(optimal[i], value)

    def value(index):
        return optimal[locations[index]] if index in locations else max(terminal(index))

    saved = sorted({0, *interior, *(k + sign * d for k in interior for d in steps for sign in (-1, 1))})
    saved_locations = {k: i for i, k in enumerate(saved)}
    rows = []
    for index in saved:
        weights = list(terminal(index))
        for channel, step in enumerate(steps):
            chance = probability(index, channel)
            continuation = arithmetic.add(arithmetic.multiply(one - chance, value(index - step)), arithmetic.multiply(chance, value(index + step)))
            weights.append(arithmetic.subtract(continuation, costs[channel]))
        demand(max(weights) == value(index), "oracle complete Bellman envelope")
        action = weights.index(max(weights))
        channel = action - len(utilities)
        children = [-1, -1]
        if channel >= 0:
            children = [saved_locations[index - steps[channel]], saved_locations[index + steps[channel]]]
        rows.append({"index": index, "belief": ratio(posterior(index)), "weights": [ratio(x) for x in weights], "value": ratio(value(index)), "action": action, "children": children})
    return {
        "schema": "hepta.integer-odds-independent-reference.v1",
        "status": "passed",
        "task": json.loads(canonical(task)),
        "limits": bound,
        "grid_convention": "original integer grid; no gcd normalization",
        "interior": interior,
        "saved_indices": saved,
        "initial_row": saved_locations[0],
        "rows": rows,
        "scan_tail_proof": {"radius": radius, "minimum_cost": ratio(cheapest), **tail},
        "policy_count": policies,
        "linear_solves": linear_solves,
        "all_policy_residuals_exact": True,
        "policy_stream_sha256": digest.hexdigest(),
        "policy_stream_format": "ASCII canonical JSON of ordinal/policy/A/b/x followed by LF, lexicographic product order",
        "stats": {"counted_work_units": arithmetic.work, "bareiss_updates": arithmetic.bareiss_updates, "row_swaps": arithmetic.row_swaps, "residual_equations": arithmetic.residual_equations, "max_fraction_bits": arithmetic.max_fraction_bits, "max_integer_bits": arithmetic.max_integer_bits},
    }
