"""Independent exact algebra checks of one saved rational/quadratic result.
No import of the solver, no new radical evaluation, no NDU root solve.
"""
from fractions import Fraction as Q


def plus(x, y):
    return x[0] + y[0], x[1] + y[1]


def minus(x, y):
    return x[0] - y[0], x[1] - y[1]


def times(x, y, h):
    return x[0] * y[0] + h * x[1] * y[1], x[0] * y[1] + x[1] * y[0]


def scale(a, x):
    return a * x[0], a * x[1]


def sign(x, h):
    a, b = x
    if h == 0 or b == 0:
        return (a > 0) - (a < 0)
    if a == 0:
        return (b > 0) - (b < 0)
    if a > 0 and b > 0:
        return 1
    if a < 0 and b < 0:
        return -1
    d = a * a - b * b * h
    if d == 0:
        return 0
    return ((a > 0) - (a < 0)) * ((d > 0) - (d < 0))


def field(record):
    return Q(record["constant"]), Q(record["root_coefficient"])


def verify(case, row):
    """Return every predicate and failure; do not use a candidate PASS field."""
    predicates = []
    def check(label, truth):
        predicates.append({"label": label, "pass": bool(truth)})
    p = list(map(Q, case["p"]))
    y = list(map(Q, case["y"]))
    beta, delta = Q(case["beta"]), Q(case["delta"])
    n, zero = len(p), (Q(0), Q(0))
    h = Q(row["radical_squared"])
    check("input_p_identity", list(map(Q, row["p"])) == p)
    check("input_y_identity", list(map(Q, row["y"])) == y)
    check("input_beta_delta_identity", Q(row["beta"]) == beta and Q(row["delta"]) == delta)
    check("bits_identity", row["bits"] == case.get("bits", 112))
    check("no_root_bisections", row["root_bisections"] == 0)
    check("no_model_calls", row["model_calls"] == 0)
    check("q_length", len(row["q"]) == n)
    q = [field(x) for x in row["q"]]
    value = field(row["value"])
    active = set(row["active_indices"])
    check("active_unique_in_range", len(active) == len(row["active_indices"]) and all(0 <= i < n for i in active))
    check("nonnegative_radical", h >= 0)
    radical_lo, radical_hi = map(Q, row["radical_interval"])
    check("root_interval", 0 <= radical_lo <= radical_hi and radical_lo * radical_lo <= h <= radical_hi * radical_hi)
    total = zero
    for i, qi in enumerate(q):
        total = plus(total, qi)
        check("q_nonnegative_" + str(i), sign(qi, h) >= 0)
        check("q_active_" + str(i), (sign(qi, h) > 0) == (i in active))
        lo, hi = map(Q, row["q"][i]["interval"])
        check("q_interval_" + str(i), lo <= hi and sign(minus(qi, (lo, Q(0))), h) >= 0 and sign(minus((hi, Q(0)), qi), h) >= 0)
        if p[i] == 0:
            check("zero_mass_zero_q_" + str(i), sign(qi, h) == 0)
    check("normalization", sign(minus(total, (Q(1), Q(0))), h) == 0)
    vlo, vhi = map(Q, row["value"]["interval"])
    check("value_interval", vlo <= vhi and sign(minus(value, (vlo, Q(0))), h) >= 0 and sign(minus((vhi, Q(0)), value), h) >= 0)
    mu = sum((pi * yi for pi, yi in zip(p, y)), Q(0))
    variance = sum((pi * (yi - mu) ** 2 for pi, yi in zip(p, y)), Q(0))
    check("mean_variance", Q(row["mean"]) == mu and Q(row["variance"]) == variance)
    free = all(pi == 0 or beta * (yi - mu) <= 0 or beta * beta * (yi - mu) ** 2 <= 1 + variance / delta for pi, yi in zip(p, y))
    check("original_equality_flag", row["original_free_probability_nonnegative"] is free and row["equal_to_original_by_theorem"] is free)
    if beta == 0:
        check("zero_beta_branch", row["branch"] == "zero-beta" and row["isqrt_calls"] == 0)
        check("zero_beta_value", sign(minus(value, (mu, Q(0))), h) == 0)
        check("zero_beta_q", all(sign(minus(qi, (pi, Q(0))), h) == 0 for pi, qi in zip(p, q)))
        check("zero_beta_no_threshold", row["threshold"] is None and not row["norm_strictly_interior"])
    else:
        check("positive_beta_branch", row["branch"] == "positive-beta" and row["isqrt_calls"] == 1)
        check("positive_scale", 0 < h <= beta * beta)
        tau = field(row["threshold"])
        tlo, thi = map(Q, row["threshold"]["interval"])
        check("threshold_interval", tlo <= thi and sign(minus(tau, (tlo, Q(0))), h) >= 0 and sign(minus((thi, Q(0)), tau), h) >= 0)
        chi = (Q(-1), Q(0))
        objective = (beta * delta, -delta)
        cap = []
        for i, (pi, yi, qi) in enumerate(zip(p, y, q)):
            objective = plus(objective, scale(yi, qi))
            if pi == 0:
                cap.append((yi, Q(0)))
                continue
            chi = plus(chi, scale(1 / pi, times(qi, qi, h)))
            w_over_s = times(scale(1 / pi, qi), (Q(0), 1 / h), h)
            stationarity = plus(minus((yi, Q(0)), tau), w_over_s)
            check("kkt_dual_feasible_" + str(i), sign(stationarity, h) >= 0)
            check("kkt_complementarity_" + str(i), sign(times(qi, stationarity, h), h) == 0)
            below = sign(minus(tau, (yi, Q(0))), h) > 0
            check("strict_prefix_" + str(i), below == (i in active))
            cap.append((yi, Q(0)) if below else tau)
        check("chi_identity", sign(minus(chi, (Q(row["chi_squared"]), Q(0))), h) == 0)
        check("chi_sphere_relation", Q(row["chi_squared"]) == delta * (beta * beta - h))
        check("strict_norm_slack", Q(row["norm_slack"]) == delta * h > 0 and row["norm_strictly_interior"])
        check("objective_identity", sign(minus(value, objective), h) == 0)
        cap_mean = zero
        cap_second = zero
        for pi, xi in zip(p, cap):
            cap_mean = plus(cap_mean, scale(pi, xi))
            cap_second = plus(cap_second, scale(pi, times(xi, xi, h)))
        cap_variance = minus(cap_second, times(cap_mean, cap_mean, h))
        A = minus(tau, cap_mean)
        root_psi = scale(beta, A)
        check("cap_risk_root_nonnegative", sign(root_psi, h) > 0)
        check("cap_risk_root_square", sign(minus(times(root_psi, root_psi, h), plus((Q(1), Q(0)), scale(1 / delta, cap_variance))), h) == 0)
        cap_value = minus(cap_mean, scale(beta * delta, minus(root_psi, (Q(1), Q(0)))))
        check("cap_original_equals_extension", sign(minus(cap_value, value), h) == 0)
        unchanged = all(pi == 0 or sign(minus(xi, (yi, Q(0))), h) == 0 for pi, xi, yi in zip(p, cap, y))
        check("original_equality_cap", unchanged is free)
    expectation = case["expect"]
    check("expected_active", row["active_indices"] == expectation["active"])
    check("expected_equality", free is expectation["equal_original"])
    if "q" in expectation:
        check("expected_q", len(expectation["q"]) == n and all(sign(minus(qi, (Q(ei), Q(0))), h) == 0 for qi, ei in zip(q, expectation["q"])))
    if "value" in expectation:
        check("expected_value", sign(minus(value, (Q(expectation["value"]), Q(0))), h) == 0)
    if "value_quad" in expectation:
        target = expectation["value_quad"]
        check("expected_value_radical", h == Q(target["radical_squared"]))
        check("expected_value_quad", sign(minus(value, field(target)), h) == 0)
    return {"predicates": predicates, "checks": len(predicates),
            "failures": [x["label"] for x in predicates if not x["pass"]]}
