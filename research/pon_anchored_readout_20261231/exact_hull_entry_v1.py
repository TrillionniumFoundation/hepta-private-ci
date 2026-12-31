"""Exact bounded convex-hull entry; Wolfe geometry, no model calls."""
from fractions import Fraction
import hashlib
import json
import math
import time

class BudgetExhausted(RuntimeError):
    pass

class Budget:
    def __init__(self, major, minor, seconds, bits):
        if (type(major) is not int or not 0 <= major <= 4096 or
            type(minor) is not int or not 0 <= minor <= 8192 or
            type(bits) is not int or not 16 <= bits <= 8192 or
            type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0 < seconds <= 60):
            raise ValueError("explicit finite arithmetic budgets required")
        self.limits = {"major": major, "minor": minor, "seconds": seconds,
                       "bits": bits, "history_entries": 256}
        self.started = time.monotonic()
        self.deadline = self.started + seconds
        self.major = self.minor = self.operations = 0
        self.history = []
    def check(self):
        if time.monotonic() >= self.deadline:
            raise BudgetExhausted("wall_budget")
    def q(self, value):
        self.check()
        self.operations += 1
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > self.limits["bits"]:
            raise BudgetExhausted("rational_bit_budget")
        return value
    def add(self, a, b):
        return self.q(a + b)
    def mul(self, a, b):
        return self.q(a * b)
    def div(self, a, b):
        return self.q(a / b)
    def dot(self, a, b):
        total = Fraction(0)
        for x, y in zip(a, b):
            total = self.add(total, self.mul(x, y))
        return total
    def event(self, **row):
        self.check()
        if len(self.history) >= self.limits["history_entries"]:
            raise BudgetExhausted("history_budget")
        self.history.append(row)

def _rows(rows, budget=None):
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 21:
        raise ValueError("require 1..21 explicit rows")
    if not isinstance(rows[0], (list, tuple)) or not 1 <= len(rows[0]) <= 54:
        raise ValueError("require 1..54 coordinates")
    dimension = len(rows[0])
    output = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != dimension:
            raise ValueError("ragged rows")
        converted = []
        for item in row:
            if type(item) is bool or type(item) not in (int, float, Fraction):
                raise ValueError("only finite int, float, or Fraction coordinates")
            if type(item) is float and not math.isfinite(item):
                raise ValueError("nonfinite coordinate")
            value = Fraction.from_float(item) if type(item) is float else Fraction(item)
            if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 8192:
                raise ValueError("coordinate exceeds input bit bound")
            converted.append(budget.q(value) if budget else value)
        output.append(tuple(converted))
    return tuple(output)

def _input_hash(rows):
    data = [[str(x) for x in row] for row in rows]
    return hashlib.sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()

def _linear_solve(matrix, rhs, budget):
    n = len(rhs)
    a = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for col in range(n):
        budget.check()
        pivot = next((r for r in range(col, n) if a[r][col]), None)
        if pivot is None:
            raise ArithmeticError("affine-independent support invariant failed")
        a[col], a[pivot] = a[pivot], a[col]
        divisor = a[col][col]
        a[col] = [budget.div(value, divisor) for value in a[col]]
        for r in range(n):
            if r == col or not a[r][col]:
                continue
            factor = a[r][col]
            a[r] = [budget.add(x, -budget.mul(factor, y)) for x, y in zip(a[r], a[col])]
    return [row[-1] for row in a]

def _affine_weights(gram, support, budget):
    matrix = [[gram[i][j] for j in support] + [Fraction(1)] for i in support]
    matrix.append([Fraction(1)] * len(support) + [Fraction(0)])
    rhs = [Fraction(0)] * len(support) + [Fraction(1)]
    return _linear_solve(matrix, rhs, budget)[:-1]

def _combination(rows, support, weights, budget):
    return tuple(budget.dot(weights, [rows[i][k] for i in support]) for k in range(len(rows[0])))

def minimum_norm_entry(rows, *, max_major=64, max_minor=512, max_seconds=5.0, max_bits=8192):
    """Return an exact projected direction, zero combination, or budget unknown."""
    b = Budget(max_major, max_minor, max_seconds, max_bits)
    result = {"schema": "readout.exact-hull-entry.v1", "status": "budget_exhausted",
              "model_calls": 0, "training_protocol_modified": False}
    try:
        c = _rows(rows, b)
        result.update(input_sha256=_input_hash(c), rows=len(c), dimension=len(c[0]))
        gram = [[b.dot(x, y) for y in c] for x in c]
        initial = min(range(len(c)), key=lambda i: (gram[i][i], i))
        support, weights, point = [initial], [Fraction(1)], c[initial]
        visited = set()
        while True:
            norm = b.dot(point, point)
            key = tuple(sorted(support))
            if key in visited:
                raise ArithmeticError("a strict-descent support repeated")
            visited.add(key)
            if not all(b.dot(c[i], point) == norm for i in support):
                raise ArithmeticError("current point is not an affine minimum")
            products = [b.dot(row, point) for row in c]
            b.event(kind="corral", support=list(support), norm_squared=str(norm))
            entering = min(range(len(c)), key=lambda i: (products[i], i))
            if products[entering] >= norm:
                full = [Fraction(0)] * len(c)
                for i, weight in zip(support, weights):
                    full[i] = weight
                result.update(status="zero_in_hull" if norm == 0 else "positive_direction",
                              point_exact=[str(x) for x in point],
                              weights_exact=[str(x) for x in full],
                              norm_squared_exact=str(norm), group_products_exact=[str(x) for x in products])
                break
            if b.major >= b.limits["major"]:
                raise BudgetExhausted("major_cycle_budget")
            b.major += 1
            if entering in support:
                raise ArithmeticError("a violating vertex is already in the corral")
            major_start = norm
            support.append(entering)
            weights.append(Fraction(0))
            while True:
                if b.minor >= b.limits["minor"]:
                    raise BudgetExhausted("minor_cycle_budget")
                b.minor += 1
                target = _affine_weights(gram, support, b)
                if sum(target) != 1:
                    raise ArithmeticError("affine weights do not sum to one")
                if all(a >= 0 for a in target):
                    keep = [k for k, a in enumerate(target) if a > 0]
                    support = [support[k] for k in keep]
                    weights = [target[k] for k in keep]
                    point = _combination(c, support, weights, b)
                    if b.dot(point, point) >= major_start:
                        raise ArithmeticError("major cycle failed strict descent")
                    break
                ratios = [b.div(w, b.add(w, -a)) for w, a in zip(weights, target) if a < 0]
                theta = min(ratios)
                if not 0 < theta < 1:
                    raise ArithmeticError("minor segment step is not interior")
                previous = b.dot(point, point)
                moved = [b.add(w, b.mul(theta, b.add(a, -w))) for w, a in zip(weights, target)]
                if min(moved) < 0 or sum(moved) != 1:
                    raise ArithmeticError("minor weights left the simplex")
                keep = [k for k, w in enumerate(moved) if w > 0]
                removed = [support[k] for k, w in enumerate(moved) if w == 0]
                if not removed:
                    raise ArithmeticError("minor step did not reach a face")
                support = [support[k] for k in keep]
                weights = [moved[k] for k in keep]
                point = _combination(c, support, weights, b)
                norm_after = b.dot(point, point)
                if norm_after >= previous:
                    raise ArithmeticError("minor cycle failed strict descent")
                b.event(kind="face", removed=removed, support=list(support),
                        theta=str(theta), norm_squared=str(norm_after))
    except BudgetExhausted as error:
        result.update(status="budget_exhausted", reason=str(error))
    result.update(budgets=b.limits, major_cycles=b.major, affine_solves=b.minor,
                  checked_fraction_operations=b.operations, elapsed_seconds=time.monotonic() - b.started,
                  history=b.history)
    return result

def verify_entry_result(rows, result):
    """Check a completed result from convex weights and exact dot products."""
    c = _rows(rows)
    if result.get("schema") != "readout.exact-hull-entry.v1" or result.get("input_sha256") != _input_hash(c):
        raise ValueError("result/input binding differs")
    status = result.get("status")
    if status not in ("positive_direction", "zero_in_hull"):
        raise ValueError("no completed geometric conclusion")
    weights = tuple(Fraction(x) for x in result["weights_exact"])
    point = tuple(Fraction(x) for x in result["point_exact"])
    if len(weights) != len(c) or len(point) != len(c[0]) or min(weights) < 0 or sum(weights) != 1:
        raise ValueError("invalid convex weights")
    reconstructed = tuple(sum(weights[i] * c[i][k] for i in range(len(c))) for k in range(len(c[0])))
    if reconstructed != point:
        raise ValueError("point differs from convex combination")
    norm = sum(x * x for x in point)
    products = tuple(sum(x * y for x, y in zip(row, point)) for row in c)
    if any(x < norm for x in products) or Fraction(result["norm_squared_exact"]) != norm:
        raise ValueError("projection inequality failed")
    if tuple(Fraction(x) for x in result["group_products_exact"]) != products:
        raise ValueError("recorded group products differ")
    if (status == "positive_direction") != (norm > 0):
        raise ValueError("conclusion differs from exact norm")
    return {"verified": True, "status": status, "norm_squared": str(norm),
            "minimum_group_product": str(min(products))}

def binary64_direction(rows, result):
    """Make one power-of-two normalized conversion and recheck stored coordinates."""
    verified = verify_entry_result(rows, result)
    if verified["status"] != "positive_direction":
        return {"status": "no_positive_direction_to_convert", "attempts": 0}
    c = _rows(rows)
    point = tuple(Fraction(x) for x in result["point_exact"])
    maximum = max(abs(x) for x in point)
    exponent = maximum.numerator.bit_length() - maximum.denominator.bit_length()
    def power(e):
        return Fraction(1 << e) if e >= 0 else Fraction(1, 1 << (-e))
    if maximum < power(exponent):
        exponent -= 1
    scale = power(-exponent - 1)
    converted = tuple(float(x * scale) for x in point)
    actual = tuple(Fraction.from_float(x) for x in converted)
    products = tuple(sum(x * y for x, y in zip(row, actual)) for row in c)
    return {"status": "positive_binary64_direction" if all(x > 0 for x in products) else "conversion_lost_margin",
            "attempts": 1, "power_of_two_scale_exponent": -exponent - 1,
            "coordinates_hex": [x.hex() for x in converted],
            "group_products_exact": [str(x) for x in products],
            "minimum_group_product_exact": str(min(products))}
