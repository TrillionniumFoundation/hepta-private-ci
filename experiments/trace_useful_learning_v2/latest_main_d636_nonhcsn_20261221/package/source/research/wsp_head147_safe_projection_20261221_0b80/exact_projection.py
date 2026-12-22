"""Independent rational checks and a tiny exhaustive quadratic-program oracle."""
from fractions import Fraction
from itertools import combinations
import math
import re


class Arithmetic:
    def __init__(self, bits=4096, operations=2000000):
        self.bits, self.maximum_operations = bits, operations
        self.operations, self.maximum_bits = 0, 0

    def check(self, value):
        size = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if size > self.bits:
            raise ArithmeticError('rational bit bound')
        self.maximum_bits = max(self.maximum_bits, size)
        return value

    def tick(self):
        self.operations += 1
        if self.operations > self.maximum_operations:
            raise ArithmeticError('exact operation bound')

    def parse(self, value):
        if isinstance(value, Fraction):
            return self.check(value)
        if type(value) is int:
            return self.check(Fraction(value))
        if type(value) is not str or len(value) > 2500:
            raise ValueError('rational encoding')
        if re.fullmatch(r'-?[0-9]+(?:/[1-9][0-9]*)?', value) is None:
            raise ValueError('rational syntax')
        return self.check(Fraction(value))

    def word(self, text):
        if type(text) is not str or len(text) > 64:
            raise ValueError('float word encoding')
        value = float.fromhex(text)
        if not math.isfinite(value) or value.hex() != text:
            raise ValueError('noncanonical finite float word')
        return self.check(Fraction.from_float(value))

    def add(self, a, b):
        self.tick()
        if max(abs(a.numerator).bit_length() + b.denominator.bit_length(),
               abs(b.numerator).bit_length() + a.denominator.bit_length()) + 1 > 2*self.bits+2:
            raise ArithmeticError('addition preoperation bound')
        return self.check(a + b)

    def mul(self, a, b):
        self.tick()
        if max(abs(a.numerator).bit_length() + abs(b.numerator).bit_length(),
               a.denominator.bit_length() + b.denominator.bit_length()) > 2*self.bits:
            raise ArithmeticError('multiplication preoperation bound')
        return self.check(a*b)

    def div(self, a, b):
        if not b:
            raise ZeroDivisionError('zero pivot')
        return self.mul(a, self.check(1/b))

    def dot(self, a, b):
        if len(a) != len(b):
            raise ValueError('dot shape')
        total = Fraction(0)
        for x, y in zip(a, b):
            total = self.add(total, self.mul(x, y))
        return total


def problem_values(problem, arithmetic):
    d = [arithmetic.parse(v) for v in problem['reference']]
    matrix = [[arithmetic.parse(v) for v in row] for row in problem['matrix']]
    bounds = [arithmetic.parse(v) for v in problem['bounds']]
    if not 1 <= len(d) <= 147 or len(matrix) != len(bounds):
        raise ValueError('problem shape')
    if any(len(row) != len(d) for row in matrix):
        raise ValueError('row shape')
    return d, matrix, bounds


def qualify(problem, proposal, arithmetic):
    """Check the supplied words exactly, without rerunning the proposal solver."""
    d, matrix, bounds = problem_values(problem, arithmetic)
    x = [arithmetic.word(v) for v in proposal['point']]
    indices = proposal['active_indices']
    multipliers = [arithmetic.word(v) for v in proposal['multipliers']]
    if len(x) != len(d) or len(indices) != len(multipliers):
        raise ValueError('proposal shape')
    if len(indices) != len(set(indices)) or any(type(i) is not int or not 0 <= i < len(matrix) for i in indices):
        raise ValueError('support indices')
    slack = [arithmetic.add(arithmetic.dot(row, x), -b) for row, b in zip(matrix, bounds)]
    stationarity = [arithmetic.add(xi, -di) for xi, di in zip(x, d)]
    at_lambda = [Fraction(0)] * len(d)
    dual_linear, complementary = Fraction(0), Fraction(0)
    for i, lam in zip(indices, multipliers):
        for j, value in enumerate(matrix[i]):
            at_lambda[j] = arithmetic.add(at_lambda[j], arithmetic.mul(value, lam))
        rhs = arithmetic.add(bounds[i], -arithmetic.dot(matrix[i], d))
        dual_linear = arithmetic.add(dual_linear, arithmetic.mul(lam, rhs))
        complementary = arithmetic.add(complementary, arithmetic.mul(lam, slack[i]))
    residual = [arithmetic.add(s, -v) for s, v in zip(stationarity, at_lambda)]
    half = Fraction(1, 2)
    primal = arithmetic.mul(half, arithmetic.dot(stationarity, stationarity))
    dual = arithmetic.add(dual_linear, -arithmetic.mul(half, arithmetic.dot(at_lambda, at_lambda)))
    gap = arithmetic.add(primal, -dual)
    residual_cost = arithmetic.mul(half, arithmetic.dot(residual, residual))
    if gap != arithmetic.add(residual_cost, complementary):
        raise AssertionError('exact gap identity')
    feasible = all(v >= 0 for v in slack)
    dual_nonnegative = all(v >= 0 for v in multipliers)
    if feasible and dual_nonnegative and gap < 0:
        raise AssertionError('weak duality')
    return dict(exact_linear_feasible=feasible, dual_nonnegative=dual_nonnegative,
                violated_indices=[i for i, v in enumerate(slack) if v < 0],
                minimum_slack=str(min(slack, default=Fraction(0))),
                objective=str(primal), dual_lower_bound=str(dual) if dual_nonnegative else None,
                gap=str(gap), stationarity_cost=str(residual_cost), complementarity=str(complementary),
                gap_identity=True, zero_feasible=all(v <= 0 for v in bounds),
                radius_reference_norm_squared=str(arithmetic.dot(d, d)),
                actual_point_norm_squared=str(arithmetic.dot(x, x)),
                all_rows_checked=len(slack), exact_operations=arithmetic.operations,
                maximum_fraction_bits=arithmetic.maximum_bits)


def linear_solve(matrix, rhs, arithmetic):
    """Rational Gauss-Jordan with first nonzero pivot; None means singular."""
    n = len(rhs)
    rows = [list(row) + [v] for row, v in zip(matrix, rhs)]
    for j in range(n):
        candidates = [k for k in range(j, n) if rows[k][j]]
        if not candidates:
            return None
        k = candidates[0]
        rows[j], rows[k] = rows[k], rows[j]
        pivot = rows[j][j]
        rows[j] = [arithmetic.div(v, pivot) for v in rows[j]]
        for i in range(n):
            if i == j or not rows[i][j]:
                continue
            scale = rows[i][j]
            rows[i] = [arithmetic.add(x, -arithmetic.mul(scale, y)) for x, y in zip(rows[i], rows[j])]
    return [row[-1] for row in rows]


def exhaustive_oracle(problem, arithmetic):
    """All independent active subsets, dimension <=4 and <=10 constraints."""
    d, matrix, bounds = problem_values(problem, arithmetic)
    if len(d) > 4 or len(matrix) > 10:
        raise ValueError('tiny independent oracle bound')
    optimal, objective = None, None
    counts = dict(subsets=0, singular=0, negative_dual=0, infeasible=0, kkt=0)
    for size in range(min(len(d), len(matrix)) + 1):
        for indices in combinations(range(len(matrix)), size):
            counts['subsets'] += 1
            rows = [matrix[i] for i in indices]
            gram = [[arithmetic.dot(a, b) for b in rows] for a in rows]
            rhs = [arithmetic.add(bounds[i], -arithmetic.dot(matrix[i], d)) for i in indices]
            lam = linear_solve(gram, rhs, arithmetic)
            if lam is None:
                counts['singular'] += 1
                continue
            if any(v < 0 for v in lam):
                counts['negative_dual'] += 1
                continue
            point = [arithmetic.add(d[j], arithmetic.dot([row[j] for row in rows], lam)) for j in range(len(d))]
            if any(arithmetic.dot(row, point) < b for row, b in zip(matrix, bounds)):
                counts['infeasible'] += 1
                continue
            displacement = [arithmetic.add(x, -v) for x, v in zip(point, d)]
            value = arithmetic.mul(Fraction(1, 2), arithmetic.dot(displacement, displacement))
            if optimal is not None and (point != optimal or value != objective):
                raise AssertionError('strict convex uniqueness across exact KKT witnesses')
            optimal, objective = point, value
            counts['kkt'] += 1
    if optimal is None:
        raise ArithmeticError('no exact KKT witness found')
    return dict(point=[str(v) for v in optimal], objective=str(objective), counts=counts,
                operations=arithmetic.operations, maximum_fraction_bits=arithmetic.maximum_bits)
