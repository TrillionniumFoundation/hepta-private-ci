"""Hand-declared independent anchors; no transcendental evaluation or numerical root."""
def anchors(cid, c, p, word, work, a):
    zero = a.q(0)
    if cid in ("P01", "P02", "P03", "P04", "P05"):
        roots = {"P01": a.q(0), "P02": a.q(-1, 2), "P03": a.q(-11, 80),
                 "P04": a.q(-1, 1 << 1076), "P05": a.q(-1, 2000000000)}
        errors = {"P01": a.q(0), "P02": a.q(0), "P03": a.q(1, 80),
                  "P04": a.q(1, 1 << 1076), "P05": a.q(1, 2000000000)}
        root, error = roots[cid], errors[cid]
        a.eq(c["error_L"], error, "MANUAL_LINEAR_ERROR_LOWER")
        a.eq(c["error_U"], error, "MANUAL_LINEAR_ERROR_UPPER")
        a.le(c["root_L"], root, "MANUAL_LINEAR_ROOT_LOWER")
        a.le(root, c["root_U"], "MANUAL_LINEAR_ROOT_UPPER")
        if cid == "P03":
            a.eq(c["mean"], a.q(-11, 40), "P03_FIRST_MOMENT")
            a.eq(c["variance"], a.q(149, 1600), "P03_VARIANCE")
            a.eq(c["root_L"], a.q(-11, 80), "P03_ROOT_L")
            a.eq(c["root_U"], a.q(-9, 80), "P03_ROOT_U")
        if cid == "P04":
            a.eq(c["mean"], a.q(-1, 1 << 1075), "P04_MEAN")
            a.eq(c["variance"], a.q(1, 1 << 2150), "P04_VARIANCE")
            a.check(word == 1, "P04_SUBNORMAL_UPWARD_WORD")
        if cid in ("P01", "P02"):
            a.check(word == 0, "EXACT_ZERO_ERROR_WORD")
    elif cid == "P06":
        a.check(a.cmp(c["error_L"], zero) > 0, "P06_NONZERO_ERROR")
        left = a.add(a.mul(a.q(8), c["error_L"]), a.q(2))
        right = a.add(a.mul(a.q(8), c["error_U"]), a.q(2))
        a.le(a.mul(left, left), a.q(5), "P06_MANUAL_POLYNOMIAL_LOWER")
        a.le(a.q(5), a.mul(right, right), "P06_MANUAL_POLYNOMIAL_UPPER")
    elif cid in ("P07", "P08", "P09"):
        error = a.absolute(p["point"])
        a.le(c["error_L"], error, "MANUAL_ZERO_ROOT_ERROR_LOWER")
        a.le(error, c["error_U"], "MANUAL_ZERO_ROOT_ERROR_UPPER")
        a.eq(c["root_U"], zero, "MANUAL_ZERO_ROOT")
        if cid == "P07":
            a.eq(c["log_L"], a.sub(a.q(1, 1 << 49), a.q(1, 12 * (1 << 96))),
                 "P07_THRESHOLD_LOG_L")
            a.eq(c["log_U"], a.q(1, 1 << 49), "P07_THRESHOLD_LOG_U")
        if cid == "P08":
            a.eq(error, a.add(a.q(1, 1 << 24), a.q(1, 1 << 76)), "P08_EXACT_WORD")
        if cid == "P09":
            a.eq(c["error_U"], a.q(4), "P09_MAXIMUM_ERROR")
            a.eq(c["root_L"], a.q(-4), "P09_ROOT_LOWER")
            a.check(word == 0x4010000000000000, "P09_UPWARD_FOUR")
    else:
        a.check(cid == "P10", "ANCHOR_CASE_ID")
        a.eq(c["mean"], a.q(-1), "P10_MEAN")
        a.eq(c["variance"], a.q(1), "P10_VARIANCE")
        a.le(a.q(-83, 120), c["residual_L"], "P10_COARSE_RESIDUAL_LOWER")
        a.le(c["residual_U"], a.q(-5, 8), "P10_COARSE_RESIDUAL_UPPER")
        a.le(a.q(1, 4), c["error_L"], "P10_COARSE_ERROR_LOWER")
        a.le(c["error_U"], a.q(83, 180), "P10_COARSE_ERROR_UPPER")
    kinds = dict(work["by_kind"])
    a.check(kinds.get("integer_sqrt96", 0) == int(cid in ("P06", "P10")), "FIXED_SQRT_BRANCH")
    a.check(kinds.get("binade", 0) == int(cid in ("P08", "P09", "P10")), "FIXED_LOG_BRANCH")
    return {"anchor": "coarse_sign_scale_only" if cid == "P10" else "exact_or_polynomial_manual",
            "high_precision_transcendental_oracle": False, "native_output_claim": False}
