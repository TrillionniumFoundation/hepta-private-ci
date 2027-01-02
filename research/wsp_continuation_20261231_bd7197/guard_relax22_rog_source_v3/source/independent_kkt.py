"""Independent full dense KKT verifier. Does not import the solver.
KKT for c+A*x>=0 is Q*x+f-A.T*nu=0, nu>=0, nu_i*slack_i=0.
"""
from .rational import Q, N, INPUT_BITS, need, digest

def positive_definite(matrix, a):
    need(type(matrix) is tuple and len(matrix) == N
         and all(type(row) is tuple and len(row) == N for row in matrix), "CHECK_Q_SHAPE")
    identity = True
    for i in range(N):
        for j in range(N):
            a.check(matrix[i][j])
            need(matrix[i][j] == matrix[j][i], "CHECK_SYMMETRY")
            identity = identity and matrix[i][j] == Q(int(i == j))
            a.mark("spd_entry_comparisons_completed")
    if identity:
        a.mark("identity_spd_checks_completed", cap=129)
        return {"method": "EXACT_144_ENTRY_IDENTITY", "positive": True}
    a.mark("dense_LDL_attempted", cap=3)
    lower = [[Q(int(i == j)) for j in range(N)] for i in range(N)]
    diagonal = []
    for j in range(N):
        accumulated = Q()
        for k in range(j):
            accumulated = a.add(accumulated,
                                a.mul(a.mul(lower[j][k], lower[j][k]), diagonal[k]))
        pivot = a.sub(matrix[j][j], accumulated)
        need(pivot > 0, "EXACT_LDL_STRICTLY_POSITIVE_PIVOT")
        diagonal.append(pivot)
        for i in range(j + 1, N):
            accumulated = Q()
            for k in range(j):
                accumulated = a.add(accumulated,
                                    a.mul(a.mul(lower[i][k], lower[j][k]), diagonal[k]))
            lower[i][j] = a.div(a.sub(matrix[i][j], accumulated), pivot)
    a.mark("dense_LDL_completed")
    return {"method": "INDEPENDENT_EXACT_LDL", "positive": True,
            "positive_pivots": tuple(diagonal), "lower": tuple(map(tuple, lower))}

def verify(matrix, linear, rows, point, sparse_dual, a, emit, label, full_slacks=False):
    a.mark("independent_KKT_attempted", cap=3)
    emit("INDEPENDENT_KKT_INTENT", {"label": label, "rows": len(rows)})
    a.state(point); a.state(linear)
    need(type(rows) is tuple and len(rows) in (357,379), "ALL_FROZEN_RETAINED_ROWS_CHECKED")
    need(type(sparse_dual) is tuple and len(sparse_dual) <= N, "SPARSE_DUAL_SIZE")
    dual = [Q() for _ in rows]
    seen = set()
    for item in sparse_dual:
        need(type(item) is tuple and len(item) == 2, "DUAL_PAIR")
        index, multiplier = item
        need(type(index) is int and 0 <= index < len(rows) and index not in seen,
             "DUAL_EXACT_INT_UNIQUE_INDEX")
        seen.add(index)
        a.check(multiplier)
        need(multiplier >= 0, "DUAL_NONNEGATIVE")
        dual[index] = multiplier
    spd = positive_definite(matrix, a)
    slacks, names = [], set()
    for index, row in enumerate(rows):
        need(type(row) is dict and set(row) == {"name", "constant", "coefficients", "origin"},
             "CHECK_ROW_SCHEMA")
        need(type(row["name"]) is str and row["name"] not in names, "CHECK_UNIQUE_ROW")
        names.add(row["name"])
        a.check(row["constant"], INPUT_BITS)
        need(type(row["coefficients"]) is tuple and len(row["coefficients"]) == N,
             "CHECK_ROW_SHAPE")
        value = row["constant"]
        for j in range(N - 1, -1, -1):
            a.check(row["coefficients"][j], INPUT_BITS)
            value = a.add(value, a.mul(row["coefficients"][j], point[j]))
        a.mark("KKT_slacks_checked")
        need(value >= 0, "PRIMAL_FEASIBLE")
        need(a.mul(dual[index], value) == 0, "ALL_RETAINED_COMPLEMENTARITY")
        a.mark("KKT_complementarity_checked")
        slacks.append(value)
    for j in range(N):
        residual = linear[j]
        for k in range(N - 1, -1, -1):
            residual = a.add(residual, a.mul(matrix[j][k], point[k]))
        for i in range(len(rows) - 1, -1, -1):
            residual = a.sub(residual, a.mul(dual[i], rows[i]["coefficients"][j]))
        need(residual == 0, "ALL12_EXACT_STATIONARITY")
        a.mark("KKT_stationarity_checked")
    result = {"schema": "hepta.guard-relax22.independent-dense-kkt.v1",
              "label": label, "point": point, "sparse_dual": sparse_dual,
              "all_retained_primal_feasible": True, "all_retained_complementarity": True,
              "retained_count":len(rows),
              "all12_stationarity": True, "SPD": spd,
              "slacks_sha256": digest(tuple(slacks)),
              "active_rows": tuple(i for i, value in enumerate(slacks) if value == 0),
              "unique_minimum_of_supplied_QP": True,
              "original379_optimum_claimed": label == "ORIGINAL379",
              "only_supplied_domain_optimum_claimed":True,
              "consumer_or_quality_checked": False}
    if full_slacks:
        result["all_retained_slacks"] = tuple(slacks)
    emit("INDEPENDENT_KKT_RETURN", {"label": label, "point_sha256": digest(point),
                                   "slacks_sha256": result["slacks_sha256"],
                                   "all_retained_pass": True})
    a.mark("independent_KKT_completed")
    return result
