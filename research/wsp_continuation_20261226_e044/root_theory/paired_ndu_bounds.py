"""Finite-family paired NDU bounds from complete conditional distributions.

This standalone arithmetic kernel does not read checkpoints or test outcomes.
Policies, contrasts, laws, grid, and sample size must be fixed independently
of the held-out worlds. Intervals condition on their training/selection.
"""
from fractions import Fraction as F
from math import isqrt

TAIL = F(1, 20)
RISK = F(1, 4)
COST = F(1, 100)
REWARD_LOW, REWARD_HIGH = F(-3), F(1)
CALL_LOW, CALL_HIGH = F(1), F(7)


def checked(row):
    payoff, calls = row['payoff'], F(row['calls'])
    assert payoff and sum(payoff.values(), F(0)) == 1
    assert all(isinstance(r, F) and REWARD_LOW <= r <= REWARD_HIGH
               and isinstance(p, F) and p >= 0 for r, p in payoff.items())
    assert CALL_LOW <= calls <= CALL_HIGH
    return payoff, calls


def grid_check(grid):
    grid = tuple(map(F, grid))
    assert len(grid) >= 2 and grid[0] == -REWARD_HIGH
    assert grid[-1] == -REWARD_LOW
    assert all(a < b for a, b in zip(grid, grid[1:]))
    return grid


def score(row, eta):
    """F_eta conditional on one world, including the deterministic eta term."""
    payoff, calls = checked(row)
    return sum((p * (r - RISK / TAIL * max(-r - eta, F(0)))
                for r, p in payoff.items()), F(0)) - COST * calls - RISK * eta


def score_range(eta):
    assert -REWARD_HIGH <= eta <= -REWARD_LOW
    def g(r):
        return r - RISK / TAIL * max(-r - eta, F(0))
    lo = g(REWARD_LOW) - COST * CALL_HIGH - RISK * eta
    hi = g(REWARD_HIGH) - COST * CALL_LOW - RISK * eta
    return lo, hi


def exact_mixture(rows, weights=None):
    assert rows
    weights = [F(1, len(rows))] * len(rows) if weights is None else list(map(F, weights))
    assert len(weights) == len(rows) and all(p >= 0 for p in weights)
    assert sum(weights, F(0)) == 1
    payoff, calls = {}, F(0)
    for row, weight in zip(rows, weights):
        pmf, n = checked(row)
        calls += weight * n
        for r, p in pmf.items():
            payoff[r] = payoff.get(r, F(0)) + weight * p
    return {'payoff': payoff, 'calls': calls}


def objective(row):
    payoff, _ = checked(row)
    return max(score(row, -r) for r, p in payoff.items() if p)


def grid_error(grid):
    grid = grid_check(grid)
    return RISK * (1 - TAIL) * max(b - a for a, b in zip(grid, grid[1:]))


def log_upper(value):
    """Exact witness k with exp(k) >= positive Taylor partial sum >= value."""
    value = F(value)
    assert value >= 1
    k = 0
    while True:
        term = partial = F(1)
        for order in range(1, 97):
            term *= F(k, order)
            partial += term
        if partial >= value:
            return k, partial
        k += 1


def sqrt_upper(value, bits=80):
    value = F(value)
    assert value >= 0 and 1 <= bits <= 256
    scale = 1 << bits
    ceiling = (value.numerator * scale * scale + value.denominator - 1) // value.denominator
    answer = isqrt(ceiling)
    if answer * answer < ceiling:
        answer += 1
    result = F(answer, scale)
    assert result * result >= value
    return result


def sample_moments(values):
    assert len(values) >= 2
    n = len(values)
    mean = sum(values, F(0)) / n
    variance = sum(((v - mean) ** 2 for v in values), F(0)) / (n - 1)
    assert variance >= 0
    return mean, variance


def interval_matrix(left, right, grid, family_coordinates, delta=F(1, 20)):
    """Simultaneous two-sided empirical Bernstein cells, no zero shortcut.

    family_coordinates includes ALL grid pairs, contrasts, and laws declared
    for the joint statement, including coordinates omitted from this call.
    Theorem 4 of Maurer--Pontil uses ln(2/delta) for ONE side. Allocating
    delta/(2*M) per side gives ln(4*M/delta) here.
    """
    grid = grid_check(grid)
    assert len(left) == len(right) and len(left) >= 2
    assert isinstance(family_coordinates, int) and family_coordinates >= len(grid) ** 2
    delta = F(delta)
    assert 0 < delta < 1
    n = len(left)
    k, partial = log_upper(F(4 * family_coordinates) / delta)
    left_scores = [[score(row, eta) for eta in grid] for row in left]
    right_scores = [[score(row, eta) for eta in grid] for row in right]
    bounds = []
    for i, eta in enumerate(grid):
        line = []
        alo, ahi = score_range(eta)
        for j, xi in enumerate(grid):
            blo, bhi = score_range(xi)
            values = [a[i] - b[j] for a, b in zip(left_scores, right_scores)]
            known_lo, known_hi = alo - bhi, ahi - blo
            assert all(known_lo <= x <= known_hi for x in values)
            mean, variance = sample_moments(values)
            width = known_hi - known_lo
            radius = sqrt_upper(2 * variance * k / n) + F(7, 3) * width * k / (n - 1)
            line.append({'lo': max(known_lo, mean - radius),
                         'hi': min(known_hi, mean + radius),
                         'mean': mean, 'variance': variance,
                         'range_width': width, 'radius': radius})
        bounds.append(line)
    return bounds, {'worlds': n, 'family_coordinates': family_coordinates,
                    'family_error': delta, 'log_upper_integer': k,
                    'exp_partial_lower': partial,
                    'required_exp_threshold': F(4 * family_coordinates) / delta}


def separate_max_difference(bounds):
    """Use known D_ij = A_i - B_j separability of the true matrix.

    BOTH min_j max_i D_ij and max_i min_j D_ij equal max A - max B.
    Monotonicity gives the tighter elementary envelopes below. This is
    not a minimax equality assertion for arbitrary lower/upper matrices.
    """
    assert bounds and all(len(row) == len(bounds[0]) for row in bounds)
    assert all(cell['lo'] <= cell['hi'] for row in bounds for cell in row)
    cols = range(len(bounds[0]))
    lower = min(max(row[j]['lo'] for row in bounds) for j in cols)
    upper = max(min(cell['hi'] for cell in row) for row in bounds)
    assert lower <= upper
    return lower, upper


def paired_bound(left, right, grid, family_coordinates, delta=F(1, 20)):
    bounds, evidence = interval_matrix(left, right, grid, family_coordinates, delta)
    lower, upper = separate_max_difference(bounds)
    error = grid_error(grid)
    # Each maximum exceeds its grid maximum by an amount in [0,e].
    # Their DIFFERENCE therefore requires +/- e, not +/- 2e.
    return {'lo': lower - error, 'hi': upper + error,
            'grid_error_each_maximum': error, 'evidence': evidence,
            'scope': 'conditional on fixed training; simultaneous for declared finite family',
            'same_observed_outcomes_imply_population_identity': False}


def first_switch_lipschitz_constant():
    """Only with a valid all-policy common-prefix coupling proof."""
    return (1 + RISK / TAIL) * (REWARD_HIGH - REWARD_LOW) + COST * (CALL_HIGH - CALL_LOW)
