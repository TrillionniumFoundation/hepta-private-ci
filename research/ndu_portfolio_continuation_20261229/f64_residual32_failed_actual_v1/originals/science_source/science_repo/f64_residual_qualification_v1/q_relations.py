"""Check exact algebra using retained coordinates; never re-evaluate transcendental series."""
from .q_decode import f64


def relations(parsed, c, upper_word, a):
    zero, one, two, four = a.q(0), a.q(1), a.q(2), a.q(4)
    delta, rho, lam, beta, bound, reward_bound, reward, point = [
        f64(w, a) for w in parsed["words"]]
    atoms = [(count, f64(word, a)) for count, word in parsed["atoms"]]
    total = sum(count for count, _ in atoms)
    a.check(1 <= total <= 1000000000, "COUNT_TOTAL")
    first, second = zero, zero
    for count, value in atoms:
        a.le(a.neg(bound), value, "CONTINUATION_LOWER")
        a.le(value, zero, "CONTINUATION_UPPER")
        weight = a.q(count, total)
        first = a.add(first, a.mul(weight, value))
        second = a.add(second, a.mul(weight, a.mul(value, value)))
    variance = a.sub(second, a.mul(first, first))
    a.eq(c["mean"], first, "INDEPENDENT_RAW_FIRST_MOMENT")
    a.eq(c["variance"], variance, "INDEPENDENT_RAW_SECOND_MOMENT")
    a.le(zero, variance, "VARIANCE_NONNEGATIVE")
    a.le(variance, a.div(a.mul(bound, bound), four), "POPOVICIU_DOMAIN")
    for low, high in (("risk_L", "risk_U"), ("h_L", "h_U"), ("rhs_L", "rhs_U"),
                      ("residual_L", "residual_U"), ("root_L", "root_U"),
                      ("error_L", "error_U")):
        a.le(c[low], c[high], "INTERVAL_ORDER:" + low)
    if a.cmp(beta, zero) == 0:
        a.check(c["sqrt_L"] is None and c["sqrt_U"] is None, "SKIPPED_SQRT_NULL")
        risk_l = risk_u = zero
    else:
        a.check(c["sqrt_L"] is not None and c["sqrt_U"] is not None, "SQRT_PRESENT")
        sl, su = c["sqrt_L"], c["sqrt_U"]
        z = a.add(one, a.div(variance, delta))
        a.le(one, sl, "SQRT_LOWER_POSITIVE")
        a.le(sl, su, "SQRT_ORDER")
        a.le(a.mul(sl, sl), z, "INDEPENDENT_SQUARE_LOWER")
        a.le(z, a.mul(su, su), "INDEPENDENT_SQUARE_UPPER")
        grid = a.q(1 << 96)
        a.check(a.mul(sl, grid).denominator == 1 and a.mul(su, grid).denominator == 1,
                "SQRT_GRID_COORDINATES")
        if a.cmp(sl, su) == 0:
            a.eq(a.mul(sl, sl), z, "SQRT_EXACT_ENDPOINT")
        else:
            a.eq(a.sub(su, sl), a.q(1, 1 << 96), "SQRT_ONE_GRID_CELL")
            a.check(a.cmp(a.mul(sl, sl), z) < 0 and a.cmp(z, a.mul(su, su)) < 0,
                    "SQRT_NONEXACT_INTERIOR")
        numerator = a.mul(beta, variance)
        risk_l, risk_u = a.div(numerator, a.add(su, one)), a.div(numerator, a.add(sl, one))
    a.eq(c["risk_L"], risk_l, "RISK_LOWER_IDENTITY")
    a.eq(c["risk_U"], risk_u, "RISK_UPPER_IDENTITY")
    base = a.add(first, a.mul(delta, reward))
    a.eq(c["rhs_L"], a.sub(base, risk_u), "RHS_LOWER_IDENTITY")
    a.eq(c["rhs_U"], a.sub(base, risk_l), "RHS_UPPER_IDENTITY")
    linear = a.mul(a.add(one, a.mul(delta, rho)), point)
    if a.cmp(lam, zero) == 0:
        a.check(c["log_L"] is None and c["log_U"] is None, "SKIPPED_LOG_NULL")
        h_l = h_u = linear
    else:
        a.check(c["log_L"] is not None and c["log_U"] is not None, "LOG_PRESENT")
        a.le(zero, c["log_L"], "LOG_NONNEGATIVE")
        a.le(c["log_L"], c["log_U"], "LOG_ORDER")
        x2 = a.mul(point, point)
        a.le(c["log_U"], a.div(x2, two), "COARSE_LOG_UPPER")
        a.le(a.sub(a.div(x2, two), a.div(a.mul(x2, x2), a.q(12))),
             c["log_L"], "COARSE_LOG_LOWER")
        scale = a.mul(delta, lam)
        h_l = a.add(linear, a.mul(scale, c["log_L"]))
        h_u = a.add(linear, a.mul(scale, c["log_U"]))
    a.eq(c["h_L"], h_l, "H_LOWER_IDENTITY")
    a.eq(c["h_U"], h_u, "H_UPPER_IDENTITY")
    a.eq(c["residual_L"], a.sub(h_l, c["rhs_U"]), "RESIDUAL_LOWER_IDENTITY")
    a.eq(c["residual_U"], a.sub(h_u, c["rhs_L"]), "RESIDUAL_UPPER_IDENTITY")
    dm, dp = a.add(one, a.mul(delta, a.sub(rho, lam))), a.add(one, a.mul(delta, a.add(rho, lam)))
    a.eq(c["Dminus"], dm, "DERIVATIVE_LOWER_IDENTITY")
    a.eq(c["Dplus"], dp, "DERIVATIVE_UPPER_IDENTITY")
    a.check(a.cmp(dm, one) > 0, "STRICT_DERIVATIVE_BOUND")
    lo, hi = c["residual_L"], c["residual_U"]
    magnitude = a.maximum(a.absolute(lo), a.absolute(hi))
    eu = a.minimum(bound, a.div(magnitude, dm))
    el = zero if a.cmp(lo, zero) <= 0 and a.cmp(hi, zero) >= 0 else a.div(
        a.minimum(a.absolute(lo), a.absolute(hi)), dp)
    a.eq(c["error_L"], el, "ERROR_LOWER_IDENTITY")
    a.eq(c["error_U"], eu, "ERROR_UPPER_IDENTITY")
    a.eq(c["root_L"], a.maximum(a.neg(bound), a.sub(point, eu)), "ROOT_CLIP_LOWER")
    a.eq(c["root_U"], a.minimum(zero, a.add(point, eu)), "ROOT_CLIP_UPPER")
    a.check(0 <= upper_word <= parsed["words"][4], "UPWARD_WORD_POSITIVE_RANGE")
    represented = f64(upper_word, a)
    a.le(eu, represented, "UPWARD_WORD_VALID")
    if upper_word:
        a.check(a.cmp(f64(upper_word - 1, a), eu) < 0, "UPWARD_WORD_MINIMAL")
    else:
        a.eq(eu, zero, "ZERO_UPWARD_WORD_EXACT")
    return {"delta": delta, "rho": rho, "lam": lam, "beta": beta, "bound": bound,
            "reward": reward, "point": point}
