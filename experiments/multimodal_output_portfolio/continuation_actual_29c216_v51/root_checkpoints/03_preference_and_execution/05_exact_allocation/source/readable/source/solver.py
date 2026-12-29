"""Finite 3^4 box faces x two budget faces; exact arithmetic, no iterations."""
from fractions import Fraction as F
from itertools import product
from rational import fraction, vector, require

PROBLEM_KEYS = {"g", "gram", "diagonal", "lower", "upper", "cost", "budget"}


def model(problem, ops):
    require(type(problem) is dict and set(problem) == PROBLEM_KEYS, "Exact quadratic problem")
    g, d, lo, hi, c = (vector(problem[k]) for k in ("g", "diagonal", "lower", "upper", "cost"))
    b = fraction(problem["budget"])
    require(type(problem["gram"]) is list and len(problem["gram"]) <= 8, "Finite Gram rows")
    gram = tuple(vector(row) for row in problem["gram"])
    require(all(x >= 0 for x in d) and all(x > 0 for x in c)
            and all(0 <= x <= y for x, y in zip(lo, hi)) and b >= 0,
            "PSD Gram plus diagonal; compact nonnegative box")
    matrix = tuple(tuple(ops.add(ops.dot(tuple(row[i] for row in gram),
        tuple(row[j] for row in gram)), d[i] if i == j else F()) for j in range(4)) for i in range(4))
    require(ops.dot(c, lo) <= b, "Nonempty budget feasible domain")
    return {"g": g, "M": matrix, "lower": lo, "upper": hi, "cost": c, "budget": b}


def objective(m, r, ops):
    mr = tuple(ops.dot(row, r) for row in m["M"])
    return ops.sub(ops.dot(m["g"], r), ops.mul(F(1, 2), ops.dot(r, mr)))


def unique_linear(matrix, rhs, ops):
    n = len(rhs)
    require(1 <= n <= 5 and len(matrix) == n and all(len(row) == n for row in matrix),
            "At most five exact KKT equations")
    a = [list(row) + [v] for row, v in zip(matrix, rhs)]
    pivots = []
    for col in range(n):
        pivot = next((i for i in range(col, n) if a[i][col] != 0), None)
        if pivot is None:
            return {"unique": False, "solution": None, "pivots": tuple(pivots), "reduced": tuple(tuple(r) for r in a)}
        a[col], a[pivot] = a[pivot], a[col]
        pivot_value = a[col][col]
        pivots.append((col, pivot, pivot_value))
        a[col] = [ops.div(x, pivot_value) for x in a[col]]
        for i in range(n):
            if i == col: continue
            factor = a[i][col]
            a[i] = [ops.sub(x, ops.mul(factor, y)) for x, y in zip(a[i], a[col])]
    return {"unique": True, "solution": tuple(a[i][-1] for i in range(n)),
            "pivots": tuple(pivots), "reduced": tuple(tuple(r) for r in a)}


def attempt(m, face, active_budget, ops, row):
    lo, hi, c, b = m["lower"], m["upper"], m["cost"], m["budget"]
    free = tuple(i for i, state in enumerate(face) if state == "F")
    fixed = tuple(i for i in range(4) if i not in free)
    row.update(free=free, fixed=fixed)
    if any(lo[i] == hi[i] and face[i] != "L" for i in range(4)):
        row["status"] = "duplicate_or_empty_fixed_coordinate_face"; return row
    r = [lo[i] if face[i] == "L" else hi[i] if face[i] == "U" else F() for i in range(4)]
    lam = F()
    if free:
        matrix = [tuple(m["M"][i][j] for j in free) for i in free]
        rhs = [ops.sub(m["g"][i], ops.dot(tuple(m["M"][i][j] for j in fixed),
                                          tuple(r[j] for j in fixed))) for i in free]
        if active_budget:
            matrix = [tuple(line) + (c[i],) for line, i in zip(matrix, free)]
            matrix.append(tuple(c[i] for i in free) + (F(),))
            rhs.append(ops.sub(b, ops.dot(tuple(c[j] for j in fixed), tuple(r[j] for j in fixed))))
        row["linear_request"] = {"matrix": tuple(matrix), "rhs": tuple(rhs)}
        solved = unique_linear(matrix, rhs, ops); row["linear_return"] = solved
        if not solved["unique"]:
            row["status"] = "singular_face_skipped_by_minimal_optimal_face_theorem"; return row
        for i, value in zip(free, solved["solution"]): r[i] = value
        if active_budget: lam = solved["solution"][-1]
    row["allocation"] = tuple(r)
    if any(not lo[i] < r[i] < hi[i] for i in free):
        row["status"] = "not_relative_interior_of_this_box_face"; return row
    spent = ops.dot(c, r); row["spent"] = spent
    if (active_budget and spent != b) or (not active_budget and not spent < b):
        row["status"] = "wrong_budget_face"; return row
    gradient = tuple(ops.sub(m["g"][i], ops.dot(m["M"][i], r)) for i in range(4))
    if not free and active_budget:
        lower_thresholds = [F()]; upper_thresholds = []
        for i in range(4):
            if lo[i] == hi[i]: continue
            ratio = ops.div(gradient[i], c[i])
            (lower_thresholds if face[i] == "L" else upper_thresholds).append(ratio)
        lam = max(lower_thresholds)
        row["vertex_lambda_interval"] = {"lower": lam,
            "upper": min(upper_thresholds) if upper_thresholds else None}
        if upper_thresholds and lam > min(upper_thresholds):
            row["status"] = "empty_nonnegative_vertex_dual_interval"; return row
    if lam < 0:
        row["status"] = "negative_budget_multiplier"; return row
    mu = [F()] * 4; nu = [F()] * 4
    residual = tuple(ops.sub(gradient[i], ops.mul(lam, c[i])) for i in range(4))
    row.update(gradient=gradient, reduced_gradient=residual, **{"lambda": lam})
    for i in range(4):
        if lo[i] == hi[i]:
            if residual[i] >= 0: nu[i] = residual[i]
            else: mu[i] = ops.sub(F(), residual[i])
        elif face[i] == "F":
            if residual[i] != 0:
                row["status"] = "nonzero_free_stationarity"; return row
        elif face[i] == "L":
            if residual[i] > 0:
                row["status"] = "wrong_lower_normal_sign"; return row
            mu[i] = ops.sub(F(), residual[i])
        else:
            if residual[i] < 0:
                row["status"] = "wrong_upper_normal_sign"; return row
            nu[i] = residual[i]
    row.update(status="candidate_with_exact_KKT_witness", mu=tuple(mu), nu=tuple(nu),
               value=objective(m, tuple(r), ops))
    return row


def solve(problem, ops, guard, progress):
    m = model(problem, ops); winner = None
    progress.update(completed_faces=[], current_face=None, planned_faces=162)
    for face in product(("L", "F", "U"), repeat=4):
        for active_budget in (False, True):
            guard(); start = ops.count
            row = {"face": face, "budget_active": active_budget, "status": "entered"}
            progress["current_face"] = row
            attempt(m, face, active_budget, ops, row)
            row["arithmetic_operations"] = ops.count - start
            progress["completed_faces"].append(row); progress["current_face"] = None
            if row["status"] == "candidate_with_exact_KKT_witness":
                if winner is None or row["value"] > winner["value"] or (
                        row["value"] == winner["value"] and row["allocation"] > winner["allocation"]):
                    winner = row
    require(len(progress["completed_faces"]) == 162 and winner is not None,
            "Complete finite enumeration must find a supported optimum")
    return {"allocation": winner["allocation"], "lambda": winner["lambda"],
            "mu": winner["mu"], "nu": winner["nu"], "value": winner["value"],
            "selected_face": winner["face"], "selected_budget_active": winner["budget_active"],
            "face_attempts": 162, "arithmetic_operations": ops.count,
            "tie_rule": "largest allocation tuple in mode order among enumerated exact optima",
            "faces": tuple(progress["completed_faces"]), "solver_is_not_independent_verification": True}
