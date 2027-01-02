"""Exact bounded LP proposer. c + A x >= 0; maximize final coordinate.
No IO/model/RNG. Limits and cycles are INCOMPLETE, never infeasibility.
"""
from fractions import Fraction
import hashlib
import time

class LimitStop(RuntimeError):
    pass

def need(ok, code):
    if not ok:
        raise ValueError(code)

class Arithmetic:
    def __init__(self, deadline, guard=lambda: None):
        need(type(deadline) is float, "MONOTONIC_DEADLINE")
        self.deadline, self.guard, self.counts = deadline, guard, {}

    def due(self):
        self.guard()
        if time.monotonic() >= self.deadline:
            raise LimitStop("WORK_DEADLINE")

    def mark(self, key, n=1):
        self.counts[key] = self.counts.get(key, 0) + n

    def q(self, v, initial=False):
        self.due()
        need(type(v) is Fraction, "RATIONAL_NOT_FLOAT_OR_BOOL")
        cap = 32768 if initial else 1 << 20
        if abs(v.numerator).bit_length() > cap or v.denominator.bit_length() > cap:
            raise LimitStop("RATIONAL_BIT_LIMIT")
        self.mark("rational_bounds_checked")
        return v

    def add(self, x, y):
        self.mark("additions"); return self.q(x+y)

    def mul(self, x, y):
        self.mark("multiplications"); return self.q(x*y)

    def div(self, x, y):
        need(y != 0, "NONZERO_DIVISOR")
        self.mark("divisions"); return self.q(x/y)

    def dot(self, x, y):
        need(len(x) == len(y), "DOT_DIMENSION")
        out = Fraction()
        for a, b in zip(x, y):
            out = self.add(out, self.mul(a, b))
        self.mark("dot_products")
        return out

    def solve(self, matrix, rhs):
        n = len(rhs)
        need(1 <= n <= 13 and len(matrix) == n and
             all(len(row) == n for row in matrix), "SMALL_SQUARE_SYSTEM")
        a = [[self.q(z) for z in row] + [self.q(v)] for row, v in zip(matrix, rhs)]
        self.mark("linear_systems_entered")
        for k in range(n):
            self.due()
            p = next((j for j in range(k, n) if a[j][k] != 0), None)
            need(p is not None, "INDEPENDENT_WORKING_ROWS_REQUIRED")
            a[k], a[p] = a[p], a[k]
            pivot = a[k][k]
            a[k] = [self.div(v, pivot) for v in a[k]]
            for i in range(n):
                if i == k or a[i][k] == 0:
                    continue
                f = a[i][k]
                a[i] = [self.add(v, -self.mul(f, z)) for v, z in zip(a[i], a[k])]
            self.mark("elimination_pivots")
        self.mark("linear_systems_returned")
        return tuple(row[-1] for row in a)

def validate(rows, anchor, ar):
    need(type(anchor) is tuple and 2 <= len(anchor) <= 13, "BOUNDED_DIMENSION")
    need(type(rows) is tuple and 1 <= len(rows) <= 409, "BOUNDED_ROWS")
    n, names = len(anchor), set()
    for x in anchor:
        ar.q(x, True)
    for row in rows:
        need(type(row) is dict and set(row) == {"name", "constant", "coefficients", "origin"},
             "ROW_SCHEMA")
        name = row["name"]
        need(type(name) is str and 0 < len(name) <= 160 and name not in names, "ROW_NAME")
        names.add(name)
        need(type(row["origin"]) is dict, "ROW_ORIGIN")
        ar.q(row["constant"], True)
        v = row["coefficients"]
        need(type(v) is tuple and len(v) == n, "ROW_DIMENSION")
        for x in v:
            ar.q(x, True)
    return n

def slacks(rows, point, ar):
    return tuple(ar.add(row["constant"], ar.dot(row["coefficients"], point)) for row in rows)

def state_key(working, point, ar):
    h = hashlib.sha256()
    h.update((",".join(map(str, working))+";").encode("ascii"))
    for x in point:
        ar.q(x)
        h.update((hex(x.numerator)+"/"+hex(x.denominator)+";").encode("ascii"))
    ar.mark("cycle_state_hashes")
    return h.hexdigest()

def maximize_last(rows, anchor, ar, emit, *, iteration_cap=128):
    """One invocation; no retry/line search/random perturbation.
    Feasible projected-objective directions and exact blocking ratios.
    """
    need(type(iteration_cap) is int and iteration_cap == 128, "FROZEN_ITERATION_CAP")
    n = validate(rows, anchor, ar)
    point, working, visited = anchor, [], set()
    objective = tuple(Fraction(int(j == n-1)) for j in range(n))
    excess = slacks(rows, point, ar)
    need(all(v >= 0 for v in excess), "FEASIBLE_FIXED_START")
    ar.mark("lp_invocations")
    emit("LP_START", {"point": point, "working": [], "rows": len(rows),
                      "dimension": n, "counts": dict(ar.counts)})
    for iteration in range(iteration_cap):
        ar.due()
        ar.mark("iterations_entered")
        key = state_key(working, point, ar)
        if key in visited:
            return {"status": "INCOMPLETE_CYCLE", "point": point,
                    "working": tuple(working), "iterations": iteration,
                    "dual": (), "counts": dict(ar.counts)}
        visited.add(key)
        need(len(working) <= n and len(set(working)) == len(working), "WORKING_SET")
        need(all(excess[i] == 0 for i in working), "EXACT_ACTIVE_WORKING_ROWS")
        normals = tuple(rows[i]["coefficients"] for i in working)
        if working:
            gram = tuple(tuple(ar.dot(u, v) for v in normals) for u in normals)
            rhs = tuple(ar.dot(u, objective) for u in normals)
            coefficients = ar.solve(gram, rhs)
            direction = tuple(ar.add(objective[j], -ar.dot(
                tuple(v[j] for v in normals), coefficients)) for j in range(n))
        else:
            coefficients, direction = (), objective
        need(all(ar.dot(v, direction) == 0 for v in normals), "DIRECTION_TANGENT")
        if all(v == 0 for v in direction):
            dual = tuple((i, -v) for i, v in zip(working, coefficients))
            negative = tuple(i for i, v in dual if v < 0)
            if not negative:
                emit("LP_KKT_PROPOSED", {"iteration": iteration, "point": point,
                     "dual": dual, "counts": dict(ar.counts)})
                return {"status": "OPTIMUM_PROPOSED", "point": point,
                        "working": tuple(working), "iterations": iteration+1,
                        "dual": dual, "counts": dict(ar.counts)}
            drop = min(negative)
            working.remove(drop)
            ar.mark("working_rows_dropped")
            emit("LP_DROP", {"iteration": iteration, "row_index": drop,
                 "working": tuple(working), "objective": point[-1],
                 "counts": dict(ar.counts)})
            continue
        norm2 = ar.dot(direction, direction)
        need(norm2 > 0 and direction[-1] == norm2, "STRICT_OBJECTIVE_DIRECTION")
        slopes = tuple(ar.dot(row["coefficients"], direction) for row in rows)
        candidates = [(ar.div(excess[i], -s), i) for i, s in enumerate(slopes) if s < 0]
        if not candidates:
            emit("LP_UNBOUNDED_RAY_PROPOSED", {"iteration": iteration, "point": point,
                 "direction": direction, "counts": dict(ar.counts)})
            return {"status": "UNBOUNDED_RAY_PROPOSED", "point": point,
                    "direction": direction, "working": tuple(working),
                    "iterations": iteration+1, "dual": (), "counts": dict(ar.counts)}
        step, blocker = min(candidates)
        need(step >= 0 and blocker not in working, "EXACT_NEW_BLOCKER")
        updated = tuple(ar.add(x, ar.mul(step, p)) for x, p in zip(point, direction))
        new_excess = slacks(rows, updated, ar)
        need(all(v >= 0 for v in new_excess) and new_excess[blocker] == 0,
             "PRIMAL_FEASIBILITY_AFTER_STEP")
        need(updated[-1] >= point[-1], "NONDECREASING_EXACT_OBJECTIVE")
        point, excess = updated, new_excess
        working.append(blocker); working.sort()
        ar.mark("steps_completed")
        ar.mark("zero_length_steps", int(step == 0))
        ar.mark("working_rows_added")
        emit("LP_STEP", {"iteration": iteration, "step": step, "blocker": blocker,
             "point": point, "working": tuple(working), "counts": dict(ar.counts)})
    return {"status": "INCOMPLETE_ITERATION_LIMIT", "point": point,
            "working": tuple(working), "iterations": iteration_cap,
            "dual": (), "counts": dict(ar.counts)}
