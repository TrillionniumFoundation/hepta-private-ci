"""Independent exact-rational checks of outward network derivative arithmetic."""

from decimal import Decimal
from fractions import Fraction


def rational(value):
    return Fraction.from_float(value) if isinstance(value, float) else Fraction(Decimal(value))


def contained(interval, value):
    return rational(interval[0]) <= value <= rational(interval[1])


def infinity(matrix):
    return max(sum(abs(x) for x in row) for row in matrix)


def inverse(matrix):
    n = len(matrix)
    rows = [list(row) + [Fraction(int(i == j)) for j in range(n)] for i, row in enumerate(matrix)]
    for j in range(n):
        pivot = next(i for i in range(j, n) if rows[i][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [x / scale for x in rows[j]]
        for i in range(n):
            if i != j:
                scale = rows[i][j]
                rows[i] = [x - scale*y for x, y in zip(rows[i], rows[j])]
    return [row[n:] for row in rows]


def review(output):
    request, best = output["request"], output["best_enclosure"]
    checks = {}
    if best is None:
        return {"checks": {"no_unqualified_acceptance": not output["accepted"]},
                "all_passed": not output["accepted"], "linear_oracle_used": False}
    W = [[rational(float(x)) for x in row] for row in request["weights"]]
    G = [[rational(float(x)) for x in row] for row in best["jacobian_candidate"]]
    diagonal = [rational(float(x)) for x in best["diagonal_candidate"]]
    n = len(W)
    kappa = infinity(W)
    upper = rational(best["kappa_upper"])
    gap = rational(best["contraction_gap_lower"])
    delta = rational(best["fixed_point_error_upper"])
    eD = rational(best["diagonal_error_upper"])
    gnorm = rational(best["candidate_jacobian_norm_upper"])
    rnorm = rational(best["linear_residual_norm_upper"])
    gerror = rational(best["jacobian_error_upper"])
    checks["outward_contraction_and_gap"] = kappa <= upper < 1 and 0 < gap <= 1-upper
    checks["outward_candidate_norm"] = infinity(G) <= gnorm
    residual = []
    for i in range(n):
        center = rational(float(request["inputs"][i])) + rational(float(request["bias"][i]))
        center += sum(W[i][j]*rational(float(request["candidate"][j])) for j in range(n))
        domain = best["center_intervals"][i]
        checks[f"exact_center_propagation_{i}"] = rational(domain[0]) <= center-kappa*delta and center+kappa*delta <= rational(domain[1])
        low, high = map(rational, best["derivative_intervals"][i])
        checks[f"float_diagonal_error_{i}"] = max(abs(low-diagonal[i]), abs(high-diagonal[i])) <= eD
        endpoints = best["derivative_endpoint_results"][i]
        checks[f"unrounded_endpoint_identity_{i}"] = (rational(endpoints[0]["exact_decimal_center"]) == rational(domain[0])
            and rational(endpoints[-1]["exact_decimal_center"]) == rational(domain[1]))
        checks[f"monotone_derivative_union_{i}"] = (low == rational(endpoints[0]["center_derivative_interval"][0])
            and high == rational(endpoints[-1]["center_derivative_interval"][1]))
        row = []
        for j in range(n):
            value = G[i][j]-diagonal[i]*(int(i == j)+sum(W[i][k]*G[k][j] for k in range(n)))
            row.append(value)
            checks[f"exact_linear_residual_{i}_{j}"] = contained(best["linear_residual_intervals"][i][j], value)
        residual.append(row)
    checks["outward_linear_residual_norm"] = infinity(residual) <= rnorm
    checks["outward_error_formula"] = (rnorm+eD*(1+upper*gnorm))/gap <= gerror
    requested_pass = gerror <= rational(float(request["jacobian_tolerance"]))
    for name, transpose in (("jvp", False), ("vjp", True)):
        if name not in best:
            continue
        product = best[name]
        vector = [rational(float(x)) for x in request[name+"_vector"]]
        errors = []
        for i in range(n):
            exact = sum((G[j][i] if transpose else G[i][j])*vector[j] for j in range(n))
            error = rational(float(product["candidate"][i])) - exact
            errors.append(error)
            checks[f"exact_{name}_residual_{i}"] = contained(product["residual_intervals"][i], error)
        residual_norm = sum(abs(x) for x in errors) if transpose else max(abs(x) for x in errors)
        input_norm = sum(abs(x) for x in vector) if transpose else max(abs(x) for x in vector)
        rn, vn, bound = (rational(product[key]) for key in ("residual_norm_upper", "input_norm_upper", "error_upper"))
        checks[name+"_outward_norms"] = residual_norm <= rn and input_norm <= vn
        checks[name+"_outward_error_formula"] = rn+gerror*vn <= bound
        checks[name+"_correct_norm"] = product["norm"] == ("one" if transpose else "infinity")
        passed = bound <= rational(float(request[name+"_tolerance"]))
        checks[name+"_budget_decision"] = product["accepted"] == passed
        requested_pass = requested_pass and passed
    checks["complete_budget_decision"] = best["accepted"] == requested_pass
    checks["no_unqualified_acceptance"] = not output["accepted"] or (best["accepted"] and output["boundary_validation"]["accepted"])
    linear = all(all(rational(e["delta_interval"][1]) < 0 for e in row) for row in best["derivative_endpoint_results"])
    if linear:
        exact = inverse([[Fraction(int(i == j))-W[i][j] for j in range(n)] for i in range(n)])
        checks["exact_immediate_cycle_jacobian_oracle"] = infinity([[G[i][j]-exact[i][j] for j in range(n)] for i in range(n)]) <= gerror
        for name, transpose in (("jvp", False), ("vjp", True)):
            if name in best:
                vector = [rational(float(x)) for x in request[name+"_vector"]]
                differences = [rational(float(best[name]["candidate"][i])) - sum((exact[j][i] if transpose else exact[i][j])*vector[j] for j in range(n)) for i in range(n)]
                norm = sum(abs(x) for x in differences) if transpose else max(abs(x) for x in differences)
                checks["exact_immediate_cycle_"+name+"_oracle"] = norm <= rational(best[name]["error_upper"])
    return {"checks": checks, "all_passed": all(checks.values()), "linear_oracle_used": linear,
            "arithmetic": "Exact Fraction evaluation of binary64 inputs and Decimal endpoints; no high-precision approximation oracle"}
