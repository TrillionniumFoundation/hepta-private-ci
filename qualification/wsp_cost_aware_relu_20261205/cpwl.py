"""Bounded exact CPWL algebra and direct signed ReLU compilation.

This module performs no input reads, model calls, optimization on import,
random draws, or writes. All scientific choices are in the sealed caller.
"""
from __future__ import annotations

from bisect import bisect_right
from fractions import Fraction as Q
from itertools import combinations
import time

ZERO, ONE, TWO = Q(0), Q(1), Q(2)


class Inconclusive(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Budget:
    def __init__(self, limits):
        self.limits = limits
        self.start_cpu = time.process_time()
        self.start_wall = time.monotonic()
        self.generated_segments = 0
        self.candidate_intervals = 0
        self.intersections = 0
        self.curves = 0
        self.maximum_segments = 0
        self.maximum_rational_bits = 0
        self.checks = 0

    def check(self):
        self.checks += 1
        if time.process_time() - self.start_cpu > self.limits['scientific_cpu_seconds']:
            raise Inconclusive('scientific CPU budget')
        if time.monotonic() - self.start_wall > self.limits['scientific_wall_seconds']:
            raise Inconclusive('scientific wall budget')

    def rational(self, value):
        require(isinstance(value, Q), 'rational arithmetic required')
        bits = max(value.numerator.bit_length(), value.denominator.bit_length())
        self.maximum_rational_bits = max(bits, self.maximum_rational_bits)
        if bits > self.limits['rational_bits']:
            raise Inconclusive('rational bit budget')
        return value

    def interval(self):
        self.check()
        self.candidate_intervals += 1
        if self.candidate_intervals > self.limits['candidate_intervals']:
            raise Inconclusive('candidate interval budget')

    def curve(self, segments):
        self.check()
        self.curves += 1
        self.generated_segments += segments
        self.maximum_segments = max(segments, self.maximum_segments)
        if segments > self.limits['curve_segments']:
            raise Inconclusive('per-curve segment budget')
        if self.generated_segments > self.limits['generated_segments']:
            raise Inconclusive('cumulative generated segment budget')

    def report(self):
        return {k: getattr(self, k) for k in (
            'generated_segments', 'candidate_intervals', 'intersections',
            'curves', 'maximum_segments', 'maximum_rational_bits', 'checks')}


class Curve:
    """A continuous affine partition of [0,2] with constant -1 tail."""
    def __init__(self, rows, budget):
        require(bool(rows), 'empty curve')
        canonical = []
        previous = ZERO
        for left, right, intercept, slope in rows:
            budget.check()
            for value in (left, right, intercept, slope):
                budget.rational(value)
            require(left == previous and left < right <= TWO, 'curve partition gap/overlap')
            require(-ONE <= slope <= ZERO, 'curve violates monotone Lipschitz contract')
            require(-ONE <= intercept + slope * left <= ONE, 'left value outside unit range')
            require(-ONE <= intercept + slope * right <= ONE, 'right value outside unit range')
            if canonical:
                prior = canonical[-1]
                require(prior[2] + prior[3] * left == intercept + slope * left,
                        'curve discontinuity')
                if prior[2:] == (intercept, slope):
                    canonical[-1] = prior[0], right, intercept, slope
                else:
                    canonical.append((left, right, intercept, slope))
            else:
                canonical.append((left, right, intercept, slope))
            previous = right
        require(previous == TWO, 'curve does not cover complete compact domain')
        require(canonical[-1][2] + TWO * canonical[-1][3] == -ONE,
                'curve does not match saturated tail')
        budget.curve(len(canonical))
        self.rows = tuple(canonical)
        self.starts = tuple(row[0] for row in canonical)
        self.knots = tuple([ZERO] + [row[1] for row in canonical])

    def affine(self, cost):
        require(isinstance(cost, Q) and cost >= 0, 'nonnegative rational cost required')
        if cost >= TWO:
            return -ONE, ZERO
        row = self.rows[bisect_right(self.starts, cost) - 1]
        return row[2], row[3]

    def value(self, cost):
        intercept, slope = self.affine(cost)
        return intercept + slope * cost

    def report(self):
        return [[str(v) for v in row] for row in self.rows]


def terminal(endpoint, action, side, budget):
    lo, hi = endpoint
    require(ZERO <= lo <= hi <= ONE, 'endpoint probability box')
    require(side in ('lower', 'upper'), 'unknown side')
    if action == 0:
        return Curve([(ZERO, ONE, ZERO, -ONE), (ONE, TWO, -ONE, ZERO)], budget)
    require(action in (4, 5), 'terminal action domain')
    correct = (ONE - hi if side == 'lower' else ONE - lo) if action == 4 else (
        lo if side == 'lower' else hi)
    return Curve([(ZERO, TWO, budget.rational(TWO * correct - ONE), -correct)], budget)


def shifted(curve, fee, budget):
    require(isinstance(fee, Q) and ZERO <= fee <= ONE, 'individual fee domain')
    knots = {ZERO, TWO}
    knots.update(k - fee for k in curve.knots if ZERO < k - fee < TWO)
    ordered = sorted(knots)
    rows = []
    for left, right in zip(ordered, ordered[1:]):
        budget.interval()
        intercept, slope = curve.affine((left + right) / TWO + fee)
        rows.append((left, right, budget.rational(intercept + slope * fee), slope))
    return Curve(rows, budget)


def ordered_cells(curves, budget):
    """Every returned cell has fixed pairwise ordering of the affine inputs."""
    require(bool(curves), 'no input curves')
    knots = sorted({point for curve in curves for point in curve.knots})
    for left, right in zip(knots, knots[1:]):
        budget.check()
        middle = (left + right) / TWO
        lines = tuple(curve.affine(middle) for curve in curves)
        refined = {left, right}
        for i, j in combinations(range(len(lines)), 2):
            ai, mi = lines[i]
            aj, mj = lines[j]
            if mi != mj:
                crossing = budget.rational((aj - ai) / (mi - mj))
                if left < crossing < right:
                    refined.add(crossing)
                    budget.intersections += 1
        splits = sorted(refined)
        for a, b in zip(splits, splits[1:]):
            budget.interval()
            yield a, b, lines


def greedy(bounds, values, maximize):
    require(len(bounds) == len(values) and 1 <= len(bounds) <= 3,
            'branch dimension outside source contract')
    require(all(ZERO <= lo <= hi <= ONE for lo, hi in bounds), 'invalid mass box')
    weights = [lo for lo, _ in bounds]
    remaining = ONE - sum(weights, ZERO)
    require(remaining >= ZERO and sum((hi for _, hi in bounds), ZERO) >= ONE,
            'empty probability box-simplex')
    order = sorted(range(len(bounds)), key=lambda j: ((-values[j] if maximize else values[j]), j))
    for j in order:
        take = min(remaining, bounds[j][1] - weights[j])
        weights[j] += take
        remaining -= take
    require(remaining == ZERO and sum(weights, ZERO) == ONE, 'incomplete simplex allocation')
    require(all(lo <= w <= hi for w, (lo, hi) in zip(weights, bounds)), 'simplex witness outside box')
    return tuple(weights), tuple(order)


def expectation(curves, bounds, maximize, budget):
    require(len(curves) == len(bounds), 'curve/box arity')
    rows = []
    for left, right, lines in ordered_cells(curves, budget):
        mid = (left + right) / TWO
        values = tuple(a + m * mid for a, m in lines)
        weights, order = greedy(bounds, values, maximize)
        # All pairwise ordering crossings were inserted. Check each adjacent
        # relation at both endpoints as an affine identity certificate.
        for j, k in zip(order, order[1:]):
            for cost in (left, right):
                vj, vk = lines[j][0] + lines[j][1] * cost, lines[k][0] + lines[k][1] * cost
                require(vj >= vk if maximize else vj <= vk, 'missed branch-order crossing')
        intercept = budget.rational(sum((w * line[0] for w, line in zip(weights, lines)), ZERO))
        slope = budget.rational(sum((w * line[1] for w, line in zip(weights, lines)), ZERO))
        rows.append((left, right, intercept, slope))
    return Curve(rows, budget)


def maximum(curves, budget):
    rows = []
    for left, right, lines in ordered_cells(curves, budget):
        mid = (left + right) / TWO
        best = max(range(len(lines)), key=lambda j: (lines[j][0] + lines[j][1] * mid, -j))
        intercept, slope = lines[best]
        for cost in (left, right):
            require(all(intercept + slope * cost >= a + m * cost for a, m in lines),
                    'missed action-value crossing')
        rows.append((left, right, intercept, slope))
    return Curve(rows, budget)


def hinges(curve, budget):
    """Return exact signed (threshold, output-weight) pairs."""
    result = []
    for j, row in enumerate(curve.rows):
        next_slope = curve.rows[j + 1][3] if j + 1 < len(curve.rows) else ZERO
        weight = budget.rational(next_slope - row[3])
        if weight:
            result.append((row[1], weight))
    # Verify coefficients on every entire open interval. At endpoints both
    # sides are continuous, and all thresholds are <=2 so the tail is -1.
    for left, right, intercept, slope in curve.rows:
        active = [(k, w) for k, w in result if k >= right]
        actual_intercept = -ONE + sum((w * k for k, w in active), ZERO)
        actual_slope = -sum((w for _, w in active), ZERO)
        require((actual_intercept, actual_slope) == (intercept, slope), 'ReLU affine identity')
    require(all(ZERO < k <= TWO and w for k, w in result), 'hinge domain')
    return result


def width(lower, upper, budget):
    maximum_width = ZERO
    attaining = ZERO
    for cost in sorted(set(lower.knots) | set(upper.knots)):
        budget.check()
        gap = budget.rational(upper.value(cost) - lower.value(cost))
        require(gap >= ZERO, 'lower curve exceeds upper curve')
        if gap > maximum_width:
            maximum_width, attaining = gap, cost
    return maximum_width, attaining


def policy_partition(action_curves, budget):
    actions = sorted(action_curves)
    curves = [action_curves[a] for a in actions]
    cells = []
    boundary = {ZERO, TWO}
    for left, right, lines in ordered_cells(curves, budget):
        middle = (left + right) / TWO
        j = max(range(len(actions)), key=lambda i: (lines[i][0] + lines[i][1] * middle, -actions[i]))
        action = actions[j]
        if cells and cells[-1][2] == action and cells[-1][1] == left:
            cells[-1] = cells[-1][0], right, action
        else:
            cells.append((left, right, action))
        boundary.update((left, right))
    # The exact tie action at every constructed boundary is retained, even
    # if the open-interval action labels on both sides coincide.
    points = []
    for cost in sorted(boundary):
        action = max(actions, key=lambda a: (action_curves[a].value(cost), -a))
        points.append((cost, action))
    return {'open_cells': [[str(a), str(b), action] for a, b, action in cells],
            'boundary_actions': [[str(c), action] for c, action in points],
            'tail_from_cost': '2', 'tail_action': min(actions)}
