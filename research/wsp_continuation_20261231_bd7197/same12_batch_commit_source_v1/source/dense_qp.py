"""Deterministic bounded dense feasible active-set QP; no external optimizer.
Every row has c + A*x >= 0. Returned candidates require independent_dense_check.
"""
from .rational import Q, N, INPUT_BITS, WORK_BITS, LimitStop, need, bounded
from . import warm_working as W
from . import schur_projection as C

MAX_ITERATIONS = 64
MAX_QP_CALLS = 129
MAX_TOTAL_ITERATIONS = MAX_QP_CALLS * MAX_ITERATIONS

def shape_problem(matrix, linear, rows, point, a):
    need(type(matrix) is tuple and len(matrix) == N
         and all(type(row) is tuple and len(row) == N for row in matrix), "DENSE_Q_SHAPE")
    for i in range(N):
        for j in range(N):
            a.check(matrix[i][j])
            need(matrix[i][j] == matrix[j][i], "SYMMETRIC_Q")
    a.state(linear); a.state(point)
    need(type(rows) is tuple and 1 <= len(rows) <= 379, "COMPLETE_BOUNDED_ROWS")
    seen = set()
    for row in rows:
        need(type(row) is dict and set(row) == {"name", "constant", "coefficients", "origin"},
             "DOMAIN_ROW_SCHEMA")
        need(type(row["name"]) is str and row["name"] not in seen, "UNIQUE_ROW")
        seen.add(row["name"])
        a.check(row["constant"], INPUT_BITS)
        need(type(row["coefficients"]) is tuple and len(row["coefficients"]) == N,
             "ROW_WIDTH")
        for v in row["coefficients"]:
            a.check(v, INPUT_BITS)
    need(all(a.row(row, point, "qp_start") >= 0 for row in rows), "QP_START_FEASIBLE")

def linear_solve(matrix, rhs, a):
    """First-nonzero pivot exact elimination; size at most 24."""
    n = len(rhs)
    need(1 <= n <= 2*N and len(matrix) == n
         and all(len(row) == n for row in matrix), "KKT_SYSTEM_DIMENSION")
    a.mark("linear_system_calls_attempted", cap=MAX_TOTAL_ITERATIONS)
    work = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for row in work:
        for value in row:
            a.check(value)
    for col in range(n):
        a.due()
        pivot = next((r for r in range(col, n) if work[r][col] != 0), None)
        need(pivot is not None, "SINGULAR_WORKING_KKT_SYSTEM")
        if pivot != col:
            work[col], work[pivot] = work[pivot], work[col]
        for r in range(col + 1, n):
            if work[r][col] == 0:
                continue
            factor = a.div(work[r][col], work[col][col])
            work[r][col] = Q()
            for j in range(col + 1, n + 1):
                work[r][j] = a.sub(work[r][j], a.mul(factor, work[col][j]))
            a.mark("linear_eliminated_rows")
    solution = [Q() for _ in range(n)]
    for i in range(n - 1, -1, -1):
        tail = a.total(a.mul(work[i][j], solution[j]) for j in range(i + 1, n))
        solution[i] = a.div(a.sub(work[i][n], tail), work[i][i])
    a.mark("linear_system_calls_completed")
    return tuple(solution)

def solve(matrix, linear, rows, start, a, emit, label, *, warm_seed=None, projection_cache=None):
    """At most 64 iterations. Cap/cycle is INCOMPLETE, never INFEASIBLE."""
    a.mark("qp_calls_attempted", cap=MAX_QP_CALLS)
    emit("QP_INTENT", {"label": label, "start": start, "row_count": len(rows),
                       "maximum_iterations": MAX_ITERATIONS,
                       "working_set_start": [] if warm_seed is None else None})
    shape_problem(matrix, linear, rows, start, a)
    working = () if warm_seed is None else W.initial_working(
        warm_seed, matrix, rows, start, a, emit, label)
    point, visited = start, set()
    for iteration in range(MAX_ITERATIONS):
        a.due()
        a.mark("qp_iterations_attempted", cap=MAX_TOTAL_ITERATIONS)
        state_key = (point, working)
        if state_key in visited:
            emit("QP_STOP", {"label": label, "reason": "REPEATED_POINT_AND_WORKING_SET",
                             "iteration": iteration, "working": working, "point": point})
            raise LimitStop("QP_CYCLE")
        visited.add(state_key)
        gradient = tuple(a.add(a.dot(matrix[i], point), linear[i]) for i in range(N))
        k = len(working)
        need(k <= N, "INDEPENDENT_WORKING_SET_SIZE")
        if projection_cache is None:
            system = tuple(tuple(matrix[i]) +
                           tuple(-rows[j]["coefficients"][i] for j in working) for i in range(N))
            system += tuple(tuple(rows[j]["coefficients"]) + tuple(Q() for _ in working)
                            for j in working)
            rhs = tuple(-v for v in gradient) + tuple(Q() for _ in working)
            solution = linear_solve(system, rhs, a)
            direction, dual = solution[:N], solution[N:]
        else:
            need(type(projection_cache) is C.IdentityFactorCache, "TYPED_SCHUR_CACHE")
            direction, dual = projection_cache.direction(matrix, gradient, rows, working,
                                                        a, emit, label)
        a.state(direction)
        if all(v == 0 for v in direction):
            negative = [j for j, value in zip(working, dual) if value < 0]
            if not negative:
                sparse = tuple((j, value) for j, value in zip(working, dual) if value > 0)
                result = {"point": point, "dual": sparse, "iterations": iteration + 1,
                          "working": working, "status": "QP_CANDIDATE_RETURNED"}
                emit("QP_RETURN", {"label": label, **result,
                                   "independently_checked": False})
                a.mark("qp_iterations_completed")
                a.mark("qp_calls_returned")
                return result
            drop = min(negative)
            emit("QP_DROP", {"label": label, "iteration": iteration,
                             "row_index": drop, "working": working,
                             "negative_multiplier": dual[working.index(drop)]})
            working = tuple(j for j in working if j != drop)
        else:
            curvature = a.dot(direction, tuple(a.dot(row, direction) for row in matrix))
            slope = a.dot(gradient, direction)
            need(curvature > 0 and slope == -curvature, "SPD_DESCENT_IDENTITY")
            step, blocker = Q(1), None
            working_set = set(working)
            for j, row in enumerate(rows):
                if j in working_set:
                    need(a.dot(row["coefficients"], direction) == 0,
                         "WORKING_DIRECTION_TANGENT")
                    continue
                dp = a.dot(row["coefficients"], direction)
                if dp < 0:
                    slack = a.row(row, point, "qp_blocking")
                    need(slack >= 0, "CURRENT_FEASIBILITY")
                    ratio = a.div(slack, -dp)
                    if ratio < step or (ratio == step and ratio < 1
                                        and (blocker is None or j < blocker)):
                        step, blocker = ratio, j
            need(0 <= step <= 1, "FEASIBLE_LINE_STEP")
            point = a.state(tuple(a.add(x, a.mul(step, p)) for x, p in zip(point, direction)))
            need(all(a.row(row, point, "qp_step") >= 0 for row in rows),
                 "EXACT_POSTSTEP_FEASIBILITY")
            if step < 1:
                need(blocker is not None and blocker not in working, "BLOCKER_PRESENT")
                # A_blocker*p < 0 while every old A_W*p == 0 proves independence.
                working = tuple(sorted(working + (blocker,)))
                need(len(working) <= N, "BLOCKER_INDEPENDENCE_DIMENSION")
            emit("QP_STEP", {"label": label, "iteration": iteration, "step": step,
                             "blocker": blocker if step < 1 else None,
                             "point": point, "working": working,
                             "slope": slope, "curvature": curvature})
        a.mark("qp_iterations_completed")
    emit("QP_STOP", {"label": label, "reason": "ITERATION_LIMIT",
                     "completed_iterations": MAX_ITERATIONS, "point": point, "working": working})
    raise LimitStop("QP_64_ITERATION_LIMIT")
