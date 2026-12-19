"""Independent 80-digit evaluation only: no optimizer and no candidate edits."""
import math
import mpmath as mp


def exact(value):
    numerator, denominator = float(value).as_integer_ratio()
    return mp.mpf(numerator) / denominator


def evaluate(case, theta_record, v_record):
    result = {"precision_decimal_digits": 80, "optimization_performed": False, "mpmath_version": mp.__version__,
              "reference_gradient_absolute_error_bound": None, "outward_rounded_interval": False,
              "valid": False, "error": None}
    if theta_record is None or v_record is None:
        result["error"] = "missing final vector"; return result
    theta_values, v_values = theta_record["values"], v_record["values"]
    if not all(math.isfinite(float(x)) for x in theta_values + v_values):
        result["error"] = "nonfinite final vector"; return result
    try:
        with mp.workdps(80):
            x = [[exact(value) for value in row] for row in case["X"]]
            y, p = [exact(value) for value in case["y"]], [exact(value) for value in case["p"]]
            theta, v = [exact(value) for value in theta_values], [exact(value) for value in v_values]
            eta, lam, n, d = exact(case["eta"]), exact(case["lambda"]), case["n"], case["d"]
            if len(theta) != d or len(v) != n:
                raise ValueError("final vector shape")
            residual = [mp.fsum(row[j] * theta[j] for j in range(d)) - y[i] for i, row in enumerate(x)]
            induced = [mp.expm1(eta * value) / eta for value in residual]
            primal = mp.fsum((mp.expm1(eta * r) - eta * r) / eta**2 for r in residual) / n
            primal += lam * mp.fsum((theta[j] - p[j])**2 for j in range(d)) / 2
            gradient = [mp.fsum(x[i][j] * induced[i] for i in range(n)) / n + lam * (theta[j] - p[j]) for j in range(d)]
            gradient_norm = mp.sqrt(mp.fsum(value**2 for value in gradient))
            feasible, strict = all(1 + eta * value >= 0 for value in v), all(1 + eta * value > 0 for value in v)
            result.update(primal_objective=mp.nstr(primal, 85), gradient_l2=mp.nstr(gradient_norm, 85),
                          primal_gradient=[mp.nstr(value, 85) for value in gradient],
                          dual_feasible=bool(feasible), dual_strictly_feasible=bool(strict),
                          residual_check=bool(gradient_norm <= mp.mpf("2e-7")))
            if not feasible:
                result["error"] = "dual infeasible"; return result
            r0 = [mp.fsum(row[j] * p[j] for j in range(d)) - y[i] for i, row in enumerate(x)]
            conjugate = [(1 / eta**2 if 1 + eta * value == 0 else
                          ((1 + eta * value) * mp.log1p(eta * value) - eta * value) / eta**2) for value in v]
            xtv = [mp.fsum(x[i][j] * v[i] for i in range(n)) for j in range(d)]
            dual = mp.fsum(v[i] * r0[i] - conjugate[i] for i in range(n)) / n
            dual -= mp.fsum(value**2 for value in xtv) / (2 * lam * n**2)
            gap = primal - dual
            finite = all(mp.isfinite(value) for value in [primal, dual, gap, gradient_norm] + gradient)
            result.update(dual_objective=mp.nstr(dual, 85), primal_minus_dual_gap=mp.nstr(gap, 85),
                          gap_nonnegative=bool(gap >= 0), finite=bool(finite),
                          conditional_distance_from_gradient=mp.nstr(gradient_norm / lam, 85),
                          conditional_distance_from_gap=mp.nstr(mp.sqrt(2 * gap / lam), 85) if gap >= 0 else None)
            result["valid"] = bool(finite and feasible and gradient_norm <= mp.mpf("2e-7") and gap >= 0)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result
