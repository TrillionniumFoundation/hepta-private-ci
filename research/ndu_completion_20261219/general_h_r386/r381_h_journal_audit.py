"""SOURCE_ONLY exact replay of saved candidate arithmetic, not an H evaluator."""
from fractions import Fraction


class AuditFailure(Exception):
    pass


def check(report, row, condition, label):
    if report["predicates_entered"] >= 50000:
        raise AuditFailure("fixed qualifier predicate cap")
    report["predicates_entered"] += 1
    item = dict(index=report["predicates_entered"], name=label, passed=bool(condition))
    row["checks"].append(item)
    if not condition:
        raise AuditFailure(label)
    report["predicates_passed"] += 1


def down(x, scale):
    return Fraction((x.numerator * scale) // x.denominator, scale)


def up(x, scale):
    return Fraction(-((-x.numerator * scale) // x.denominator), scale)


def _point(case, point, index, journal, report, row):
    spec = case["spec"]
    a, b = spec.a, spec.b
    m, M = a-abs(b), a+abs(b)
    scale = 1 << journal["plan"]["working_bits"]
    label = case["id"] + ".point." + str(index) + "."
    x = point["x"]
    low, high = point["value"]
    check(report, row, point["index"] == index and point["status"] == "ENCLOSED",
          label + "identity_status")
    check(report, row, spec.domain_low <= x <= spec.domain_high,
          label + "domain")
    check(report, row, low <= high and point["width"] == high-low and
          high-low <= (4+8192*abs(b))/scale, label + "width")
    check(report, row, (low*scale).denominator == (high*scale).denominator == 1,
          label + "dyadic")
    if x == 0:
        check(report, row, (low, high) == (0, 0), label + "exact_zero")
        return
    l2 = point["log_two_interval"]
    exp = point["exp_negative_interval"]
    log_low = point["log1p_lower_endpoint_interval"]
    log_high = point["log1p_upper_endpoint_interval"]
    lc = point["log_cosh_interval"]
    for name, pair in (("log2", l2), ("exp", exp), ("log_low", log_low),
                       ("log_high", log_high), ("log_cosh", lc)):
        check(report, row, pair[0] <= pair[1] and
              all(type(v) is Fraction and (v*scale).denominator == 1 for v in pair),
              label + name + "_ordered_dyadic")
    check(report, row, l2 == journal["log2_certificate"]["interval"],
          label + "log2_shared_identity")
    check(report, row, 0 <= exp[0] <= exp[1] <= 1 and
          0 <= log_low[0] <= log_low[1] <= 1 and
          0 <= log_high[0] <= log_high[1] <= 1, label + "primitive_ranges")
    expected_lc = (max(Fraction(0), down(abs(x), scale)+log_low[0]-l2[1]),
                   min(up(abs(x), scale), up(abs(x), scale)+log_high[1]-l2[0]))
    check(report, row, lc == expected_lc, label + "logcosh_reconstruction")
    scaled = (down(min(b*lc[0], b*lc[1]), scale),
              up(max(b*lc[0], b*lc[1]), scale))
    raw = (down(a*x, scale)+scaled[0], up(a*x, scale)+scaled[1])
    expected = (max(raw[0], down(min(m*x, M*x), scale)),
                min(raw[1], up(max(m*x, M*x), scale)))
    check(report, row, (low, high) == expected, label + "signed_H_reconstruction")


def _plan(case, journal, report, row):
    if "plan" not in journal:
        return
    plan, spec = journal["plan"], case["spec"]
    label = case["id"] + ".plan."
    if case["mode"] == "POINT":
        bits, maximum = case["precision"], 0
        point_count = 1
    else:
        m = spec.a-abs(spec.b)
        q = case["precision"]
        width_constant = 4+8192*abs(spec.b)
        noise = width_constant/m+2
        candidates = [p for p in range(48, 161)
                      if noise/Fraction(1 << p) <= Fraction(1, 1 << (q+2))]
        exponent = 0
        while (1 << exponent) < max(1, spec.domain_high-spec.domain_low):
            exponent += 1
        maximum = q+exponent+1
        check(report, row, plan["maximum_steps"] == maximum and
              plan["tolerance"] == Fraction(1, 1 << q) and
              plan["point_width_constant"] == width_constant and
              plan["inverse_noise_constant"] == noise, label + "inverse_parameters")
        if not candidates:
            check(report, row, case["id"] == "R06" and
                  plan["last_working_bits"] == 160 and
                  plan["precision_attempts"] == 113 and plan["work_bound"] is None,
                  label + "precision_refusal_prefix")
            check(report, row, plan["precision_attempts"] == case["exact_precision_trials"],
                  label + "recipe_precision_trials")
            return
        bits = candidates[0]
        point_count = maximum+2
        check(report, row, plan["working_bits"] == bits and
              plan["last_working_bits"] == bits and
              plan["precision_attempts"] == bits-47 and
              plan["rounding_noise_bound"] == noise/Fraction(1 << bits),
              label + "first_sufficient_precision")
    degree, terms = bits+(bits & 1), (bits+9)//2
    per_point = 26*degree+30*terms+256
    expected = dict(exp_degree=degree, log_terms=terms,
                    log2_first_call_bound=5*bits+16, per_point_grid_bound=per_point,
                    maximum_point_calls=point_count, maximum_steps=maximum,
                    grid_bound=5*bits+16+point_count*per_point+64+32*maximum)
    check(report, row, plan["work_bound"] == expected, label + "work_bound")
    for recipe_key, actual in (("exact_working_bits", bits),
                               ("exact_maximum_steps", maximum),
                               ("exact_grid_plan", expected["grid_bound"])):
        if recipe_key in case:
            check(report, row, case[recipe_key] == actual, label + recipe_key)


def _steps(case, journal, report, row):
    spec = case["spec"]
    m, M = spec.a-abs(spec.b), spec.a+abs(spec.b)
    rhs_low, rhs_high = case["arguments"]
    bracket = (spec.domain_low, spec.domain_high)
    scale = 1 << journal["plan"]["working_bits"]
    for index, step in enumerate(journal["steps"]):
        label = case["id"] + ".step." + str(index) + "."
        middle = sum(bracket, Fraction(0))/2
        check(report, row, step["index"] == index and step["status"] == "ENCLOSED" and
              step["before"] == bracket and step["middle"] == middle,
              label + "before_midpoint")
        point = journal["points"][step["h_point_index"]]
        check(report, row, point["role"] == "MIDPOINT" and point["x"] == middle and
              step["h_interval"] == point["value"], label + "point_join")
        h_low, h_high = point["value"]
        d_low, d_high = rhs_low-h_high, rhs_high-h_low
        proposed = (middle+d_low/(m if d_low < 0 else M),
                    middle+d_high/(M if d_high < 0 else m))
        rounded = (down(proposed[0], scale), up(proposed[1], scale))
        check(report, row, step["residuals"] == (d_low, d_high) and
              step["proposal"] == proposed and step["rounded_proposal"] == rounded,
              label + "residual_signed_rounding")
        low, high = max(bracket[0], rounded[0]), min(bracket[1], rounded[1])
        if h_high < rhs_low:
            branch, low = "ROOT_RIGHT", max(low, middle)
        elif h_low > rhs_high:
            branch, high = "ROOT_LEFT", min(high, middle)
        else:
            branch = "OVERLAP"
        after = (low, high)
        check(report, row, bracket[0] <= low <= high <= bracket[1] and
              step["branch"] == branch and step["after"] == after and
              step["width"] == high-low, label + "branch_intersection")
        if branch == "OVERLAP":
            bound = (rhs_high-rhs_low)/m + (4+8192*abs(spec.b))/(m*scale) + Fraction(2, scale)
        else:
            bound = (bracket[1]-bracket[0])/2
        check(report, row, high-low <= bound, label + "branch_width")
        bracket = after
    if journal["result"] is not None:
        check(report, row, journal["result"]["bracket"] == bracket,
              case["id"] + ".final_step_join")


def audit_journal(case, row, report):
    j, spec = row["candidate_journal"], case["spec"]
    normal = case["expected"] == "ENCLOSED"
    label = case["id"] + "."
    check(report, row, j["calls_entered"] == 1 and j["calls_returned"] == int(normal),
          label + "candidate_entry_return")
    check(report, row, j["status"] == ("ENCLOSED" if normal else "FAILED"),
          label + "candidate_status")
    expected_spec = dict(target=spec.target, a=spec.a, b=spec.b,
                         domain=(spec.domain_low, spec.domain_high))
    check(report, row, j["declared_spec"] == expected_spec and
          j["arguments"] == case["arguments"] and
          type(j["precision"]) is type(case["precision"]) and
          j["precision"] == case["precision"], label + "input_identity")
    check(report, row, j["final_retention_error"] is None, label + "retention_completed")
    check(report, row, j["h_calls_entered"] == j["h_calls_returned"] == len(j["points"]),
          label + "H_entry_return")
    check(report, row, j["steps_completed"] == len(j["steps"]),
          label + "step_prefix")
    if "exact_h_calls" in case:
        check(report, row, len(j["points"]) == case["exact_h_calls"], label + "fixed_H_count")
    if normal:
        check(report, row, j["first_error"] is None and j["result"] is not None,
              label + "normal_result")
    else:
        error = j["first_error"]
        check(report, row, j["result"] is None and error is not None and
              error["type"] == "IntervalFailure" and error["message"] == case["error"],
              label + "exact_refusal")
        check(report, row, j["parameters_admitted"] ==
              (case["id"] not in ("R01", "R02", "R03")), label + "refusal_stage")
    if j["parameters_admitted"]:
        check(report, row, j["slopes"] == (spec.a-abs(spec.b), spec.a+abs(spec.b)),
              label + "admitted_slopes")
    _plan(case, j, report, row)
    for index, point in enumerate(j["points"]):
        _point(case, point, index, j, report, row)
    work = j["work"]
    for field in ("old_public_h_calls", "old_inverse_calls", "sqrt_calls",
                  "isqrt_calls", "model_calls", "provider_calls"):
        check(report, row, work[field] == 0, label + field)
    if work["grid"] is not None:
        check(report, row, work["grid"]["working_bits"] == j["plan"]["working_bits"] and
              work["grid"]["operations"] <= j["plan"]["work_bound"]["grid_bound"] <= 1000000,
              label + "actual_grid_cap")
        check(report, row, 0 <= work["grid"]["operations"] and
              work["grid"]["operation_limit"] == 1000000 and
              work["grid"]["integer_bits_limit"] == 16384 and
              work["grid"]["maximum_integer_bits"] <= 16384 and
              len(j["points"]) <= j["plan"]["work_bound"]["maximum_point_calls"] and
              len(j["steps"]) <= j["plan"]["work_bound"]["maximum_steps"],
              label + "grid_and_call_limits")
        check(report, row, work["primitive_initialization_target"] ==
              "SOURCE_COEFFICIENT_REAL_LIFT" and work["evaluated_target"] == spec.target,
              label + "carrier_not_target")
    if case["id"] == "R05":
        check(report, row, not j["domain_certified"] and
              len(j["points"]) == case["required_completed_domain_points"] == 2 and
              j["domain_low_h"] == j["points"][0]["value"] and
              j["domain_high_h"] == j["points"][1]["value"] and not j["steps"],
              label + "domain_refusal_prefix")
    if not normal:
        return
    result = j["result"]
    check(report, row, result["status"] == "ENCLOSED" and
          result["target"] == spec.target and result["coefficients"] == (spec.a, spec.b) and
          result["domain"] == (spec.domain_low, spec.domain_high),
          label + "returned_target_domain")
    if case["mode"] == "POINT":
        check(report, row, result["interval"] == j["points"][0]["value"] and
              result["x"] == case["arguments"][0] and
              result["width"] == result["interval"][1]-result["interval"][0],
              label + "returned_point")
        return
    low, high = result["bracket"]
    m, M = spec.a-abs(spec.b), spec.a+abs(spec.b)
    r, s = case["arguments"]
    tol = Fraction(1, 1 << case["precision"])
    check(report, row, result["rhs"] == (r, s) and result["slopes"] == (m, M) and
          result["additive_tolerance"] == tol and result["rhs_width_over_m"] == (s-r)/m and
          result["width_goal"] == (s-r)/m+tol and
          result["width"] == high-low <= (s-r)/m+tol and
          spec.domain_low <= low <= high <= spec.domain_high and j["domain_certified"],
          label + "returned_inverse_width")
    if "exact_bracket" in case:
        check(report, row, (low, high) == case["exact_bracket"], label + "exact_inverse")
    if j["points"]:
        check(report, row, j["points"][0]["role"] == "DOMAIN_LOW" and
              j["points"][1]["role"] == "DOMAIN_HIGH" and
              j["domain_low_h"][1] <= r <= s <= j["domain_high_h"][0],
              label + "strict_domain_gate")
        _steps(case, j, report, row)
