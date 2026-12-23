"""Exact deterministic two-phase simplex for bounded rational standard form.

Minimise c*x subject to A*x=b and x>=0. This module has no file or model IO.
The result always names the mathematical status; a resource limit is not a proof.
"""
from dataclasses import dataclass
from fractions import Fraction as F


def need(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class Problem:
    matrix: tuple
    rhs: tuple
    objective: tuple

    def __post_init__(self):
        need(type(self.objective) is tuple and 1 <= len(self.objective) <= 768
             and all(type(v) is F for v in self.objective), "Exact objective vector")
        need(type(self.matrix) is tuple and type(self.rhs) is tuple
             and 1 <= len(self.matrix) == len(self.rhs) <= 512
             and all(type(v) is F for v in self.rhs), "Exact nonempty equality rows")
        need(all(type(row) is tuple and len(row) == len(self.objective)
                 and all(type(v) is F for v in row) for row in self.matrix),
             "Complete exact matrix; bool and float are not rational input")


@dataclass(frozen=True)
class Limits:
    max_rows: int = 96
    max_columns: int = 512
    max_pivots: int = 4096
    fraction_bits: int = 8192

    def __post_init__(self):
        need(all(type(v) is int for v in (self.max_rows, self.max_columns,
                                         self.max_pivots, self.fraction_bits)),
             "Integer resource limits")
        need(1 <= self.max_rows <= 512 and 1 <= self.max_columns <= 768
             and 0 <= self.max_pivots <= 100000 and 16 <= self.fraction_bits <= 65536,
             "Finite declared resource bounds")


class BudgetExceeded(Exception):
    pass


def bounded(value, limits):
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > limits.fraction_bits:
        raise BudgetExceeded("normalized_fraction_bits")
    return value


def dot(left, right):
    return sum((x * y for x, y in zip(left, right)), F(0))


class Tableau:
    def __init__(self, problem, limits):
        self.problem, self.limits = problem, limits
        self.original_m, self.n = len(problem.rhs), len(problem.objective)
        self.rows, self.rhs, self.transform = [], [], []
        self.basis, self.trace, self.removed_rows = [], [], []
        self.phase, self.pivots = "admission", 0

    def admit(self):
        m, n = self.original_m, self.n
        if m > self.limits.max_rows or n > self.limits.max_columns:
            raise BudgetExceeded("rows_or_columns")
        for row in self.problem.matrix:
            for v in row:
                bounded(v, self.limits)
        for v in self.problem.rhs + self.problem.objective:
            bounded(v, self.limits)
        for i, (row, rhs) in enumerate(zip(self.problem.matrix, self.problem.rhs)):
            sign = F(1) if rhs >= 0 else F(-1)
            self.rows.append([sign * v for v in row] + [F(int(i == j)) for j in range(m)])
            self.rhs.append(sign * rhs)
            self.transform.append([sign * F(int(i == j)) for j in range(m)])
            self.basis.append(n + i)
        self.phase = "phase_I"

    def dual(self, cost):
        return tuple(bounded(sum((cost[b] * row[j]
                                 for b, row in zip(self.basis, self.transform)), F(0)),
                             self.limits) for j in range(self.original_m))

    def objective_value(self, cost):
        return bounded(sum((cost[b] * v for b, v in zip(self.basis, self.rhs)), F(0)), self.limits)

    def point(self, width):
        values = [F(0) for _ in range(width)]
        for b, v in zip(self.basis, self.rhs):
            need(0 <= b < width and v >= 0, "Feasible current basis")
            values[b] = v
        return tuple(values)

    def pivot(self, row_index, column, reason):
        if self.pivots >= self.limits.max_pivots:
            raise BudgetExceeded("pivot_count")
        pivot = self.rows[row_index][column]
        need(pivot != 0, "Nonzero pivot")
        leaving, before_rhs = self.basis[row_index], self.rhs[row_index]
        # Build the complete new tableau off to the side. A bit-limit exception
        # leaves the old feasible tableau and complete prior trace untouched.
        new_pivot = [bounded(v / pivot, self.limits) for v in self.rows[row_index]]
        new_rhs = bounded(before_rhs / pivot, self.limits)
        new_transform = [bounded(v / pivot, self.limits) for v in self.transform[row_index]]
        rows, rhs, transform = [], [], []
        for i, old in enumerate(self.rows):
            if i == row_index:
                rows.append(new_pivot); rhs.append(new_rhs); transform.append(new_transform)
            else:
                multiplier = old[column]
                rows.append([bounded(a - multiplier * b, self.limits)
                             for a, b in zip(old, new_pivot)])
                rhs.append(bounded(self.rhs[i] - multiplier * new_rhs, self.limits))
                transform.append([bounded(a - multiplier * b, self.limits)
                                  for a, b in zip(self.transform[i], new_transform)])
        need(all(v >= 0 for v in rhs), "Every pivot retains exact feasibility")
        self.rows, self.rhs, self.transform = rows, rhs, transform
        self.basis[row_index] = column
        self.pivots += 1
        self.trace.append({"pivot_number": self.pivots, "phase": self.phase,
                           "entering": column, "leaving": leaving, "pivot": pivot,
                           "leaving_rhs_before": before_rhs, "entering_value": new_rhs,
                           "reason": reason, "basis_after": tuple(self.basis)})

    def optimize(self, cost):
        width = len(cost)
        while True:
            basis_set = set(self.basis)
            entering = None
            for j in range(width):
                if j in basis_set:
                    continue
                reduced = bounded(cost[j] - sum((cost[b] * row[j]
                                 for b, row in zip(self.basis, self.rows)), F(0)), self.limits)
                if reduced < 0:
                    entering = j
                    break
            if entering is None:
                return "optimal", None
            eligible = [(bounded(self.rhs[i] / row[entering], self.limits), self.basis[i], i)
                        for i, row in enumerate(self.rows) if row[entering] > 0]
            if not eligible:
                ray = [F(0) for _ in range(width)]
                ray[entering] = F(1)
                for b, row in zip(self.basis, self.rows):
                    ray[b] = -row[entering]
                need(all(v >= 0 for v in ray), "Nonnegative improving ray")
                return "unbounded", tuple(ray)
            # Bland: least variable index enters; among minimum exact ratios,
            # the least basic variable index leaves.
            row_index = min(eligible)[2]
            self.pivot(row_index, entering, "minimum_ratio_with_Bland_tie")

    def phase_one(self):
        cost = (F(0),) * self.n + (F(1),) * self.original_m
        status, _ = self.optimize(cost)
        need(status == "optimal", "Artificial-sum objective is bounded below by zero")
        value = self.objective_value(cost)
        need(value >= 0, "Nonnegative artificial sum")
        if value > 0:
            dual = self.dual(cost)
            return {"status": "infeasible", "farkas": tuple(-v for v in dual),
                    "phase_I_objective": value}
        self.phase = "remove_zero_artificials"
        i = 0
        while i < len(self.basis):
            if self.basis[i] < self.n:
                i += 1
                continue
            need(self.rhs[i] == 0, "Only zero artificial basic variables remain")
            present = set(self.basis)
            entering = next((j for j in range(self.n)
                             if j not in present and self.rows[i][j] != 0), None)
            if entering is not None:
                # A zero-RHS pivot of either sign changes no other basic value.
                self.pivot(i, entering, "zero_artificial_removed")
                i += 1
            else:
                need(all(v == 0 for v in self.rows[i][:self.n]), "Redundant original equality")
                dependency = tuple(self.transform[i])
                need(all(dot(dependency, tuple(row[j] for row in self.problem.matrix)) == 0
                         for j in range(self.n)) and dot(dependency, self.problem.rhs) == 0,
                     "Exact removed-row dependence in the original equations")
                self.removed_rows.append(dependency)
                del self.rows[i]; del self.rhs[i]; del self.transform[i]; del self.basis[i]
        self.rows = [row[:self.n] for row in self.rows]
        self.phase = "phase_II"
        return None

    def execute(self):
        self.admit()
        result = self.phase_one()
        if result is not None:
            return result
        status, ray = self.optimize(self.problem.objective)
        if status == "unbounded":
            return {"status": "unbounded", "primal": self.point(self.n), "ray": ray}
        return {"status": "optimal", "primal": self.point(self.n),
                "dual": self.dual(self.problem.objective),
                "objective": self.objective_value(self.problem.objective)}

    def snapshot(self):
        return {"phase": self.phase, "basis": tuple(self.basis), "rhs": tuple(self.rhs),
                "tableau": tuple(tuple(row) for row in self.rows),
                "row_transform": tuple(tuple(row) for row in self.transform),
                "completed_pivots": self.pivots, "pivot_trace": tuple(self.trace),
                "removed_row_dependencies": tuple(self.removed_rows)}


def solve(problem, limits=Limits()):
    need(type(problem) is Problem and type(limits) is Limits, "Explicit exact LP and immutable bounds")
    tableau = Tableau(problem, limits)
    try:
        result = tableau.execute()
    except BudgetExceeded as error:
        result = {"status": "resource_limit", "reason": str(error),
                  "mathematical_feasibility_or_optimality_claimed": False}
    result["execution"] = tableau.snapshot()
    result["arithmetic"] = "exact_reduced_fractions"
    result["intermediate_integer_bit_bound_claimed"] = False
    result["count16_integrality_or_neural_optimum_claimed"] = False
    return result
