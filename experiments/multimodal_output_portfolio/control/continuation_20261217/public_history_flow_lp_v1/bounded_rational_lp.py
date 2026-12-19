"""Bounded exact rational LP candidate generation and separate feasibility checks.
Minimize lower*x subject to equal*x=b, greater*x>=d, x>=0.
No float optimizer, model, network, authority, or automatic retry.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import public_history_floor as original

MAX_VARIABLES, MAX_ROWS, MAX_NONZERO = 96, 160, 2048
MAX_BITS, MAX_TABLEAU_CELLS, MAX_PIVOTS = 2048, 32768, 256


@dataclass(frozen=True)
class Matrix:
    n: int
    equal: tuple
    greater: tuple
    lower: tuple
    upper: tuple


class Ops:
    def __init__(self, budget):
        original.need(type(budget) is original.Budget, "one original shared Budget")
        self.budget = budget

    def tick(self, amount=1):
        self.budget.tick(amount)

    def keep(self, value):
        original.need(type(value) is F, "exact Fraction, no bool or float")
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
            raise original.Exhausted("LP rational bit capacity")
        return value

    def add(self, a, b):
        self.tick()
        return self.keep(a + b)

    def mul(self, a, b):
        self.tick()
        return self.keep(a * b)

    def div(self, a, b):
        self.tick()
        original.need(b != 0, "nonzero exact divisor")
        return self.keep(a / b)

    def total(self, values):
        out = F(0)
        for value in values:
            out = self.add(out, value)
        return out

    def dense_dot(self, a, b):
        original.need(len(a) == len(b), "dot dimensions")
        out = F(0)
        for x, y in zip(a, b):
            self.tick()
            if x and y:
                out = self.add(out, self.mul(x, y))
        return out

    def sparse_dot(self, row, vector):
        return self.total(self.mul(value, vector[j]) for j, value in row)


def check_matrix(matrix, ops):
    original.need(type(matrix) is Matrix, "frozen matrix")
    original.need(type(matrix.n) is int and matrix.n > 0, "positive variable dimension")
    m = len(matrix.equal) + len(matrix.greater)
    if matrix.n > MAX_VARIABLES or not 0 < m <= MAX_ROWS:
        raise original.Exhausted("small LP row or variable capacity")
    original.need(type(matrix.equal) is tuple and type(matrix.greater) is tuple and
                  type(matrix.lower) is tuple and type(matrix.upper) is tuple and
                  len(matrix.lower) == len(matrix.upper) == matrix.n, "matrix containers")
    nonzero = 0
    for rows in (matrix.equal, matrix.greater):
        for row, rhs in rows:
            ops.tick()
            original.need(type(row) is tuple, "immutable sparse row")
            last = -1
            for j, value in row:
                ops.tick()
                original.need(type(j) is int and last < j < matrix.n and value != 0,
                              "sorted unique nonzero sparse coordinate")
                last = j
                ops.keep(value)
                nonzero += 1
            ops.keep(rhs)
    if nonzero > MAX_NONZERO:
        raise original.Exhausted("sparse nonzero capacity")
    for lo, hi in zip(matrix.lower, matrix.upper):
        ops.keep(lo)
        ops.keep(hi)
        original.need(lo <= hi, "directed objective coefficients")
    return {"variables": matrix.n, "rows": m, "nonzero": nonzero}


def verify_primal(matrix, vector, ops):
    """Recompute original sparse equations, not a tableau residual."""
    original.need(type(vector) is tuple and len(vector) == matrix.n, "primal dimension")
    for value in vector:
        ops.keep(value)
        original.need(value >= 0, "primal nonnegative")
    for row, rhs in matrix.equal:
        original.need(ops.sparse_dot(row, vector) == rhs, "exact primal equality")
    for row, rhs in matrix.greater:
        original.need(ops.sparse_dot(row, vector) >= rhs, "exact primal inequality")
    return (ops.dense_dot(matrix.lower, vector), ops.dense_dot(matrix.upper, vector))


def verify_dual(matrix, v, lam, ops, farkas=False):
    """Original A^T v+B^T lam<=c; for Farkas c=0 and value>0."""
    original.need(type(farkas) is bool and type(v) is tuple and type(lam) is tuple and
                  len(v) == len(matrix.equal) and len(lam) == len(matrix.greater),
                  "dual dimensions")
    for value in v + lam:
        ops.keep(value)
    original.need(all(value >= 0 for value in lam), "dual inequality signs")
    columns, value = [F(0)] * matrix.n, F(0)
    for rows, weights in ((matrix.equal, v), (matrix.greater, lam)):
        for (row, rhs), weight in zip(rows, weights):
            value = ops.add(value, ops.mul(rhs, weight))
            for j, coefficient in row:
                columns[j] = ops.add(columns[j], ops.mul(coefficient, weight))
    for lhs, cost in zip(columns, matrix.lower):
        original.need(lhs <= (F(0) if farkas else cost), "dual column inequality")
    if farkas:
        original.need(value > 0, "positive exact Farkas contradiction")
    return value


def _primal(state, n):
    answer = [F(0)] * n
    for j, value in zip(state["basis"], state["rhs"]):
        if j < n:
            answer[j] = value
    return tuple(answer)


def _dual(state, costs, signs, equality_count, ops):
    cb = [costs[j] for j in state["basis"]]
    y = tuple(ops.mul(F(sign), ops.total(ops.mul(cb[i], row[k])
              for i, row in enumerate(state["transform"])))
              for k, sign in enumerate(signs))
    return y[:equality_count], y[equality_count:]


def _pivot(state, column, leave, ops, counter, cap):
    if counter[0] >= cap:
        raise original.Exhausted("shared two-phase pivot capacity")
    coefficient = state["rows"][leave][column]
    original.need(coefficient != 0, "pivot exists")
    row = [ops.div(x, coefficient) for x in state["rows"][leave]]
    transform = [ops.div(x, coefficient) for x in state["transform"][leave]]
    rhs = ops.div(state["rhs"][leave], coefficient)
    new_rows, new_transform, new_rhs = [], [], []
    for i, old in enumerate(state["rows"]):
        ops.tick()
        if i == leave:
            new_rows.append(row)
            new_transform.append(transform)
            new_rhs.append(rhs)
            continue
        factor = old[column]
        new_rows.append([ops.add(x, -ops.mul(factor, y)) for x, y in zip(old, row)])
        new_transform.append([ops.add(x, -ops.mul(factor, y))
                              for x, y in zip(state["transform"][i], transform)])
        new_rhs.append(ops.add(state["rhs"][i], -ops.mul(factor, rhs)))
    basis = list(state["basis"])
    basis[leave] = column
    original.need(all(x >= 0 for x in new_rhs), "pivot retains nonnegative basis")
    ops.tick(0)
    state.update(rows=new_rows, transform=new_transform, rhs=new_rhs, basis=basis)
    counter[0] += 1


def _optimize(state, costs, entering_limit, ops, counter, cap):
    while True:
        ops.tick()
        cb = [costs[j] for j in state["basis"]]
        basis_set, entering = set(state["basis"]), None
        for j in range(entering_limit):
            if j in basis_set:
                continue
            rc = ops.add(costs[j], -ops.total(ops.mul(cb[i], row[j])
                         for i, row in enumerate(state["rows"])))
            if rc < 0:
                entering = j
                break  # Bland: smallest eligible variable index.
        if entering is None:
            return ops.dense_dot(cb, state["rhs"])
        ratios = [(ops.div(state["rhs"][i], row[entering]), state["basis"][i], i)
                  for i, row in enumerate(state["rows"]) if row[entering] > 0]
        original.need(ratios, "unsupported unbounded candidate; no infeasibility claim")
        leave = min(ratios)[2]  # Ratio, then smallest basic variable index.
        _pivot(state, entering, leave, ops, counter, cap)


def solve(matrix, ops, pivot_cap=MAX_PIVOTS):
    """Finite candidate generation; only independent checked records survive a stop."""
    original.need(type(pivot_cap) is int and 0 <= pivot_cap <= MAX_PIVOTS, "pivot cap")
    report = {"status": "unknown_resource", "primal": None, "dual": None,
              "farkas": None, "phase_i_value": None, "pivots": 0,
              "optimal_lower_problem": False}
    counter = [0]
    try:
        dimensions = check_matrix(matrix, ops)
        report["dimensions"] = dimensions
        eq, ge = len(matrix.equal), len(matrix.greater)
        m, extended = eq + ge, matrix.n + ge
        columns = extended + m
        cells = m * (columns + m + 1)
        if cells > MAX_TABLEAU_CELLS:
            raise original.Exhausted("dense candidate tableau cell capacity")
        ops.tick(cells)
        report["candidate_tableau_cells"] = cells
        rows, rhs, signs, transform = [], [], [], []
        for i, (sparse, bound) in enumerate(matrix.equal + matrix.greater):
            sign = 1 if bound >= 0 else -1
            row = [F(0)] * columns
            for j, value in sparse:
                row[j] = ops.mul(F(sign), value)
            if i >= eq:
                row[matrix.n + i - eq] = F(-sign)
            row[extended + i] = F(1)
            identity = [F(0)] * m
            identity[i] = F(1)
            rows.append(row)
            rhs.append(ops.mul(F(sign), bound))
            signs.append(sign)
            transform.append(identity)
        state = {"rows": rows, "rhs": rhs, "transform": transform,
                 "basis": list(range(extended, columns))}
        phase_one = [F(0)] * extended + [F(1)] * m
        value = _optimize(state, phase_one, columns, ops, counter, pivot_cap)
        report["phase_i_value"] = value
        original.need(value >= 0, "nonnegative artificial objective")
        if value:
            v, lam = _dual(state, phase_one, signs, eq, ops)
            bound = verify_dual(matrix, v, lam, ops, farkas=True)
            original.need(bound == value, "Farkas objective agrees")
            report.update(status="infeasible_exact", farkas={"v": v, "lambda": lam,
                                                            "value": bound})
            return report
        vector = _primal(state, matrix.n)
        bounds = verify_primal(matrix, vector, ops)
        report["primal"] = {"vector": vector, "objective": bounds}
        # Zero-valued artificial basics: pivot out, or drop a proven redundant row.
        i = 0
        while i < len(state["basis"]):
            ops.tick()
            if state["basis"][i] < extended:
                i += 1
                continue
            original.need(state["rhs"][i] == 0, "artificial basic is zero")
            entering = next((j for j in range(extended) if state["rows"][i][j]), None)
            if entering is not None:
                _pivot(state, entering, i, ops, counter, pivot_cap)
                i += 1
            else:
                for key in ("rows", "rhs", "transform", "basis"):
                    state[key].pop(i)
        costs = list(matrix.lower) + [F(0)] * (ge + m)
        value = _optimize(state, costs, extended, ops, counter, pivot_cap)
        vector = _primal(state, matrix.n)
        bounds = verify_primal(matrix, vector, ops)
        v, lam = _dual(state, costs, signs, eq, ops)
        bound = verify_dual(matrix, v, lam, ops)
        original.need(value == bounds[0] == bound, "exact primal-dual equality")
        report.update(status="optimal_lower_problem", optimal_lower_problem=True,
                      primal={"vector": vector, "objective": bounds},
                      dual={"v": v, "lambda": lam, "value": bound})
    except original.Exhausted as exc:
        report.update(status="unknown_resource", error=str(exc))
    finally:
        report["pivots"] = counter[0]
    return report


def rational_json(value):
    """Finite public representation; arbitrary raw strings are not inspected."""
    if type(value) is F:
        return original.pair(value)
    if type(value) in (tuple, list):
        return [rational_json(v) for v in value]
    if type(value) is dict:
        return {k: rational_json(v) for k, v in value.items()}
    original.need(value is None or type(value) in (str, int, bool), "report JSON domain")
    return value
