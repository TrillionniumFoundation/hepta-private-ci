"""Eliminate the five positive action floors, preserving exact LP witnesses.

This accepts the frozen exporter's full variable/row layout. It verifies the
flow DAG and every floor/slack equation before making the algebraic reduction.
It does not authenticate a neural checkpoint or construct a model from media.
"""
from dataclasses import dataclass
from fractions import Fraction as F

from exact_simplex import Problem
from verify_standard import dot, need, primal, transpose, vector, verify

ACTIONS = ("text", "image", "audio", "video", "STOP")


@dataclass(frozen=True)
class Reduction:
    original: Problem
    reduced: Problem
    states: tuple
    original_variables: tuple
    original_rows: tuple
    kept_rows: tuple
    row_scales: tuple
    lifting_rows: tuple
    horizon_bound: int

    def lift_vector(self, values):
        vector(values, len(self.reduced.objective), True)
        return tuple(sum((coefficient * values[j] for j, coefficient in row), F(0))
                     for row in self.lifting_rows)

    def lift_dual(self, values, farkas=False):
        vector(values, len(self.reduced.rhs))
        result = [F(0) for _ in self.original.rhs]
        for row, scale, value in zip(self.kept_rows, self.row_scales, values):
            result[row] = scale * value
        product = transpose(self.reduced.matrix, values)
        nstates = len(self.states)
        for j in range(5 * nstates):
            if farkas:
                need(product[j] >= 0, "Nonnegative reduced Farkas product")
                floor_multiplier = -product[j]
            else:
                floor_multiplier = self.reduced.objective[j] - product[j]
                need(floor_multiplier >= 0, "Nonnegative reduced dual slack")
            result[nstates + j] = floor_multiplier
        return tuple(result)

    def probabilities(self, original_values):
        primal(self.original, original_values)
        rows, all_grid = [], True
        for i, state in enumerate(self.states):
            mass = original_values[5*i:5*i+5]
            visit = sum(mass, F(0))
            need(visit > 0, "Positive reachability under the original floor")
            probability = tuple(v / visit for v in mass)
            units = tuple(16 * v for v in probability)
            need(sum(probability, F(0)) == 1 and all(v >= F(1, 16) for v in probability),
                 "Exact original continuous floor policy")
            on_grid = all(v.denominator == 1 for v in units)
            all_grid = all_grid and on_grid
            rows.append({"state": state, "visit": visit, "probabilities": probability,
                         "count16": tuple(v.numerator for v in units) if on_grid else None})
        return {"rows": tuple(rows), "all_rows_on_count16_grid": all_grid,
                "rounding_or_count16_optimality_claimed": False}

    def lift_result(self, result):
        checked_reduced = verify(self.reduced, result)
        status = result["status"]
        if status == "resource_limit":
            return {"reduced_check": checked_reduced, "original_proof_available": False}
        if status == "optimal":
            lifted = {"status": status, "primal": self.lift_vector(result["primal"]),
                      "dual": self.lift_dual(result["dual"]), "objective": result["objective"]}
        elif status == "infeasible":
            lifted = {"status": status, "farkas": self.lift_dual(result["farkas"], farkas=True)}
        elif status == "unbounded":
            lifted = {"status": status, "primal": self.lift_vector(result["primal"]),
                      "ray": self.lift_vector(result["ray"])}
        else:
            raise ValueError("Unknown result status")
        checked_original = verify(self.original, lifted)
        need(status != "unbounded", "A finite acyclic occupation polytope cannot have an improving ray")
        return {"reduced_check": checked_reduced, "original_proof_available": True,
                "original_result": lifted, "original_check": checked_original,
                "policy": self.probabilities(lifted["primal"]) if status == "optimal" else None}


def reduce_floor_problem(problem, variables, row_names):
    need(type(problem) is Problem and type(variables) is tuple and type(row_names) is tuple
         and all(type(v) is str for v in variables + row_names)
         and len(variables) == len(problem.objective) and len(row_names) == len(problem.rhs)
         and len(set(variables)) == len(variables) and len(set(row_names)) == len(row_names),
         "Complete immutable original row and column namespaces")
    states = tuple(name[5:] for name in row_names if name.startswith("flow:"))
    n = len(states)
    need(1 <= n <= 72 and states == tuple(sorted(states)) and len(set(states)) == n
         and all(state and ":" not in state for state in states), "Canonical complete state ordering")
    action_names = tuple(state + ":" + action for state in states for action in ACTIONS)
    floor_names = tuple("floor:" + name for name in action_names)
    globals_ = row_names[6*n:]
    allowed_globals = ("failure_upper",) + tuple("modal_lower:" + a for a in ACTIONS[:4])
    need(globals_ == tuple(name for name in allowed_globals if name in globals_),
         "Only the five original optional global constraints in their canonical order")
    need(row_names == tuple("flow:" + s for s in states) + floor_names + globals_,
         "All flow rows, all five floor rows per state, then globals")
    expected_variables = (tuple("x:" + name for name in action_names)
                          + tuple("slack:" + name for name in floor_names + globals_))
    need(variables == expected_variables, "Original exporter column order and complete explicit slacks")
    need(all(v >= 0 for v in problem.objective[:5*n])
         and all(v == 0 for v in problem.objective[5*n:]),
         "Nonnegative terminal-moment objective, zero slack objectives")
    width = len(variables)
    for i in range(5*n):
        expected = [F(0) for _ in range(width)]
        for j in range(5*(i//5), 5*(i//5)+5):
            expected[j] = F(int(j == i)) - F(1, 16)
        expected[5*n+i] = F(-1)
        need(problem.matrix[n+i] == tuple(expected) and problem.rhs[n+i] == 0,
             "Exact complete original floor equation and nonnegative slack")

    # Read the actual equality coefficients, not claimed graph metadata.
    edges = [set() for _ in states]
    incoming = [0 for _ in states]
    for target in range(n):
        row = problem.matrix[target]
        need(all(v == 0 for v in row[5*n:]) and problem.rhs[target] >= 0,
             "Flow rows use only occupation variables and nonnegative roots")
        for source in range(n):
            values = row[5*source:5*source+5]
            if source == target:
                need(values == (F(1),) * 5, "Unit own-state occupation and no self-transition")
            else:
                need(all(v <= 0 for v in values) and values[4] == 0,
                     "Nonnegative transition masses; STOP is terminal")
                if any(v < 0 for v in values):
                    edges[source].add(target)
    need(sum(problem.rhs[:n], F(0)) == 1, "Complete unit root mass")
    for source in range(n):
        for action in range(5):
            total = -sum((problem.matrix[target][5*source+action]
                          for target in range(n) if target != source), F(0))
            need(0 <= total <= 1, "Each action has at most unit nonterminal mass")
        for target in edges[source]:
            incoming[target] += 1
    todo = sorted(i for i in range(n) if incoming[i] == 0)
    order = []
    while todo:
        node = todo.pop(0)
        order.append(node)
        for child in sorted(edges[node]):
            incoming[child] -= 1
            if incoming[child] == 0:
                todo.append(child)
                todo.sort()
    need(len(order) == n, "Finite acyclic physical flow graph")
    reachable = {i for i in range(n) if problem.rhs[i] > 0}
    depth = [1 if i in reachable else 0 for i in range(n)]
    for node in order:
        if node in reachable:
            for child in edges[node]:
                reachable.add(child)
                depth[child] = max(depth[child], depth[node] + 1)
    need(len(reachable) == n, "All declared public states reachable with the positive floor")

    for i, name in enumerate(globals_):
        row = problem.matrix[6*n+i]
        sign = F(1) if name == "failure_upper" else F(-1)
        slack = 10*n+i
        need(all(F(0) <= v <= F(1) for v in row[:5*n])
             and all(v == (sign if j == slack else F(0))
                     for j, v in enumerate(row[5*n:], 5*n))
             and F(0) <= problem.rhs[6*n+i] <= F(1),
             "Original complete terminal expectation constraint and unique signed slack")

    new_width = 5*n+len(globals_)
    lifts = []
    for i in range(5*n):
        lifts.append(tuple((j, F(int(i == j)) + F(1, 11))
                           for j in range(5*(i//5), 5*(i//5)+5)))
    lifts += [((i, F(1)),) for i in range(5*n)]
    lifts += [((5*n+i, F(1)),) for i in range(len(globals_))]
    kept = tuple(range(n)) + tuple(range(6*n, len(row_names)))
    scales = (F(11),) * n + (F(1),) * len(globals_)

    def transformed(old, scale=F(1)):
        result = [F(0) for _ in range(new_width)]
        for value, lifting in zip(old, lifts):
            if value != 0:
                for j, coefficient in lifting:
                    result[j] += scale * value * coefficient
        return tuple(result)

    # Floor equations vanish identically under (x, floor_slack, global_slack)
    # = (Tz, z, u), while the discarded RHS is exactly zero.
    need(all(all(v == 0 for v in transformed(problem.matrix[n+i])) for i in range(5*n)),
         "Every eliminated floor equation is identically satisfied")
    reduced = Problem(tuple(transformed(problem.matrix[row], scale)
                            for row, scale in zip(kept, scales)),
                      tuple(scale * problem.rhs[row] for row, scale in zip(kept, scales)),
                      transformed(problem.objective))
    return Reduction(problem, reduced, states, variables, row_names, kept, scales,
                     tuple(lifts), max(depth))
