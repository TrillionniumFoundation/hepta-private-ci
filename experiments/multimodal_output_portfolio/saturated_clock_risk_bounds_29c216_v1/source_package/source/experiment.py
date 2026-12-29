"""Six fixed new saturation relationships; source-only until root starts once."""
from fractions import Fraction as F
from vendor import allocator
from risk_bounds import risk


def dot(a, b):
    return sum((x * y for x, y in zip(a, b)), F(0))


def fixed_matrix():
    positive = {"a": (F(1, 2), F(1, 3)), "d": (F(1), F(1)),
                "k": (F(1), F(1)), "u": (F(1), F(1)),
                "v": (F(1, 4), F(1, 2)), "B": F(1), "A": F(1, 8), "K": F(0)}
    zero_a = dict(positive, A=F(0), v=(F(1), F(1)))
    zero_v = dict(positive, v=(F(0), F(0)))
    counter = {"a": (F(1023, 4096),), "d": (F(1, 4),),
               "k": (F(1),), "u": (F(1),), "v": (F(1),),
               "B": F(1), "A": F(1, 4), "K": F(1, 65536)}
    idle = dict(positive, a=(F(-1, 4), F(-1, 8)), K=F(1, 100))
    return {"cases": (
        {"id": "R01", "kind": "zero_scale", "problem": zero_a, "nodes": None},
        {"id": "R02", "kind": "zero_energy", "problem": zero_v, "nodes": None},
        {"id": "R03", "kind": "positive_chi", "problem": positive, "nodes": 33},
        {"id": "R04", "kind": "nonconcave_counterexample", "problem": counter, "nodes": 65,
         "extra_feasible_witness": (F(1, 16),)},
        {"id": "R05", "kind": "idle", "problem": idle, "nodes": 33},
        {"id": "R06", "kind": "coarse_startup_and_guard", "nodes": None,
         "proved_coarse_counterexample_bounds": (F(3, 65536), F(1, 8)),
         "K": (F(1, 65536), F(1, 16), F(1, 8)),
         "underflow_s": F(1, 1 << 386), "underflow_A": F(1, 4)}),
        "expected": {"semantic_cases": 6, "qp_calls": 133,
                     "risk_requests": 266, "risk_returns": 265, "risk_expected_rejections": 1,
                     "sqrt_max": 261, "exp_max": 520, "startup_calls": 8,
                     "total_named_requests_max": 1195},
        "degenerate_cases_skip_redundant_grids": True,
        "grid_not_refined_after_results": True,
        "R06_unresolved_is_about_the_fixed_coarse_bounds_not_actual_optimum": True}


def _energy_bound(p):
    active = [i for i, u in enumerate(p["u"]) if u > 0]
    return (F(0) if not active else
            min(dot(p["v"], p["u"]), p["B"] * max(p["v"][i] / p["k"][i] for i in active)))


def _risk(p, s, trace):
    value = trace.call("risk", lambda: risk(s, p["A"], trace), {"energy": s, "scale": p["A"]})
    return value, dict(trace.last_return)


def _qp(p, marginal, trace):
    original = allocator.Problem(marginal, p["d"], p["k"], p["u"], p["B"], F(0))
    # The original solve performs its unchanged 256-bit gate and complete KKT.
    request = {"class": "allocator.Problem", "fields": vars(original)}
    value = trace.call("qp", lambda: allocator.solve(original), request)
    return value, dict(trace.last_return)


def _quadratic(p, r):
    return dot(p["a"], r) - sum((d * x * x / 2 for d, x in zip(p["d"], r)), F(0))


def startup(bounds, fee):
    lo, hi = bounds
    if any(type(x) is not F for x in (lo, hi, fee)):
        raise TypeError("Exact startup input")
    if lo < 0 or hi < lo or fee < 0:
        return {"valid": False, "bounds": bounds, "fee": fee, "decision": "invalid_bounds"}
    decision = "certified_idle" if hi <= fee else "certified_positive_candidate" if lo > fee else "unresolved"
    return {"valid": True, "bounds": bounds, "fee": fee, "decision": decision,
            "net_bounds": (max(F(0), lo - fee), max(F(0), hi - fee)), "tie_rule": "idle"}


def _startup(bounds, fee, trace):
    return trace.call("startup", lambda: startup(bounds, fee), {"bounds": bounds, "fee": fee})


def _dual_value(p, marginal, mu):
    # This is a separable analytic dual check, not a second QP search.
    xs = tuple(min(u, max(F(0), (a - mu * k) / d))
               for a, d, k, u in zip(marginal, p["d"], p["k"], p["u"]))
    val = mu * p["B"] + sum(((a - mu * k) * x - d * x * x / 2
                            for a, d, k, x in zip(marginal, p["d"], p["k"], xs)), F(0))
    return {"coordinates": xs, "upper": val}


def degenerate_case(spec, trace):
    p = spec["problem"]
    qp, qp_pin = _qp(p, p["a"], trace)
    r = qp["continuous_rates"]
    energy = dot(p["v"], r)
    rg, rg_pin = _risk(p, energy, trace)
    score = qp["continuous_gross_value"]
    bounds = (score + rg["g"].lo, score + rg["g"].hi)
    return {"id": spec["id"], "kind": spec["kind"], "problem": p,
            "qp": qp, "qp_return": qp_pin, "risk": rg, "risk_return": rg_pin,
            "candidate_rates": r, "domain_upper": _energy_bound(p),
            "proved_global_bounds": bounds, "gap": bounds[1] - bounds[0],
            "redundant_grid_solves_skipped_by_analytic_identity": True,
            "startup": _startup(bounds, p["K"], trace)}


def grid_case(spec, trace):
    p, count = spec["problem"], spec["nodes"]
    if count not in (33, 65):
        raise ValueError("Only the frozen 33/65-node grids")
    domain = _energy_bound(p)
    if not 0 < domain <= 1024:
        raise ValueError("Positive fixed exp-compatible grid domain")
    grid = tuple(domain * F(j, count - 1) for j in range(count))
    rows = []
    lower, best_rates, best_index = F(0), tuple(F(0) for _ in p["a"]), None
    for j, q in enumerate(grid):
        at_q, at_q_pin = _risk(p, q, trace)
        marginal = tuple(a + at_q["gp"].hi * v for a, v in zip(p["a"], p["v"]))
        qp, qp_pin = _qp(p, marginal, trace)
        r = qp["continuous_rates"]
        energy = dot(p["v"], r)
        at_r, at_r_pin = _risk(p, energy, trace)
        quadratic = _quadratic(p, r)
        true_bounds = (quadratic + at_r["g"].lo, quadratic + at_r["g"].hi)
        dual = _dual_value(p, marginal, qp["resource_shadow_price"])
        c_upper = at_q["g"].hi - q * at_q["gp"].lo
        row = {"index": j, "anchor": q, "grid_risk": at_q, "grid_risk_return": at_q_pin,
               "marginal": marginal, "qp": qp, "qp_return": qp_pin,
               "candidate_energy": energy, "candidate_risk": at_r, "candidate_risk_return": at_r_pin,
               "candidate_quadratic": quadratic, "true_candidate_bounds": true_bounds,
               "dual": dual, "c_upper": c_upper, "node_upper": c_upper + dual["upper"]}
        rows.append(row)
        if true_bounds[0] > lower:
            lower, best_rates, best_index = true_bounds[0], r, j
    witness = None
    if "extra_feasible_witness" in spec:
        r = spec["extra_feasible_witness"]
        at_r, pin = _risk(p, dot(p["v"], r), trace)
        quadratic = _quadratic(p, r)
        values = (quadratic + at_r["g"].lo, quadratic + at_r["g"].hi)
        witness = {"rates": r, "used": dot(p["k"], r), "risk": at_r,
                   "risk_return": pin, "true_bounds": values}
        if values[0] > lower:
            lower, best_rates, best_index = values[0], r, "predeclared_witness"
    m = F(4, 3) * p["A"]
    delta = domain / (2 * (count - 1))
    remainder = m * delta * delta / 2
    node_max = max(row["node_upper"] for row in rows)
    cells = tuple(rows[j]["c_upper"] + rows[j + 1]["dual"]["upper"] for j in range(count - 1))
    # g<=0; removing box/budget and maximizing the diagonal quadratic gives
    # another valid upper bound.  This does not call or replace the old QP.
    quadratic_upper = sum((max(F(0), a) ** 2 / (2 * d) for a, d in zip(p["a"], p["d"])), F(0))
    upper = min(node_max + remainder, max(cells), quadratic_upper)
    chi = 1 - m * sum((v * v / d for v, d in zip(p["v"], p["d"])), F(0))
    bounds = (lower, upper)
    return {"id": spec["id"], "kind": spec["kind"], "problem": p, "domain_upper": domain,
            "grid": grid, "rows": tuple(rows), "extra_witness": witness,
            "radius": delta, "M": m, "chi": chi,
            "node_max": node_max, "grid_remainder": remainder,
            "grid_upper": node_max + remainder, "cell_uppers": cells,
            "cell_upper": max(cells), "quadratic_upper": quadratic_upper,
            "proved_global_bounds": bounds, "gap": upper - lower,
            "best_lower_rates": best_rates, "best_lower_index": best_index,
            "startup": _startup(bounds, p["K"], trace),
            "no_fixed_point_or_stable_face_gradient_claim": True}


def guard_case(spec, trace):
    bracket = spec["proved_coarse_counterexample_bounds"]
    decisions = tuple(_startup(bracket, k, trace) for k in spec["K"])
    before = len(trace.calls)
    rejected = trace.call("risk", lambda: risk(spec["underflow_s"], spec["underflow_A"], trace),
                          {"energy": spec["underflow_s"], "scale": spec["underflow_A"]}, expected=ValueError)
    calls = tuple(dict(c) for c in trace.calls[before:])
    return {"id": spec["id"], "kind": spec["kind"], "coarse_bounds": bracket,
            "coarse_bounds_come_from_published_analytic_counterexample": True,
            "decisions": decisions, "actual_solver_bounds_used_for_these_three_decisions": False,
            "unknown_means_only_this_coarse_bracket_is_inconclusive": True,
            "rejected": rejected, "rejection_call_prefix": calls,
            "adaptive_sqrt_precision": False}


def _risk_structure(r):
    s, a = r["energy"], r["scale"]
    base = (r["bits"] == 192 and -a <= r["g"].lo <= r["g"].hi <= 0
            and -a <= r["gp"].lo <= r["gp"].hi <= 0)
    if r["branch"] == "analytic_zero_scale":
        return base and a == 0 and r["g"].lo == r["g"].hi == r["gp"].lo == r["gp"].hi == 0 and not r["exp_endpoints"]
    if r["branch"] == "analytic_zero_energy":
        return base and s == 0 and r["g"].lo == r["g"].hi == 0 and r["gp"].lo == r["gp"].hi == -a and not r["exp_endpoints"]
    sq = r["sqrt"]
    lo, hi = sq["root"].lo, sq["root"].hi
    m, n = sq["integer_root"], sq["integer_floor"]
    endpoints = r["exp_endpoints"]
    return (base and s > 0 and a > 0 and sq["s"] == s and 0 < lo <= hi <= 32
            and m * m <= n < (m + 1) * (m + 1)
            and lo * lo <= s <= hi * hi and sq["squared_endpoints"] == (lo * lo, hi * hi)
            and endpoints[0]["argument"] == 2 * lo and endpoints[1]["argument"] == 2 * hi
            and r["exponential"].lo == endpoints[0]["returned"].lo
            and r["exponential"].hi == endpoints[1]["returned"].hi
            and 0 <= r["tanh"].lo <= r["tanh"].hi <= 1
            and 0 <= r["phi_prime"].lo <= r["phi_prime"].hi <= 1)


def check_case(value, trace):
    name = value["id"]
    if name != "R06":
        risks = ([value["risk"]] if name in ("R01", "R02") else
                 [r[k] for r in value["rows"] for k in ("grid_risk", "candidate_risk")])
        if name == "R04":
            risks.append(value["extra_witness"]["risk"])
        trace.check(name + ".all_retained_risk_structure", all(_risk_structure(r) for r in risks),
                    {"risk_returns": len(risks), "branches": tuple(r["branch"] for r in risks)})
    if name in ("R01", "R02"):
        trace.check(name + ".exact_degenerate_value", value["proved_global_bounds"] == (F(13, 72), F(13, 72)), value)
        trace.check(name + ".old_QP_kkt", value["qp"]["kkt"]["passed"] is True, value["qp"])
    elif name in ("R03", "R04", "R05"):
        p = value["problem"]
        trace.check(name + ".complete_fixed_grid", len(value["grid"]) == (65 if name == "R04" else 33)
                    and value["grid"][0] == 0 and value["grid"][-1] == value["domain_upper"], value["grid"])
        trace.check(name + ".all_original_KKT_and_dual", all(
            row["qp"]["kkt"]["passed"] is True
            and row["qp"]["continuous_gross_value"] == row["dual"]["upper"]
            and row["qp"]["activation_fee"] == 0 for row in value["rows"]),
            tuple({"index": r["index"], "primal": r["qp"]["continuous_gross_value"],
                   "dual": r["dual"]["upper"]} for r in value["rows"]))
        trace.check(name + ".all_true_candidates_feasible", all(
            0 <= row["candidate_energy"] <= value["domain_upper"]
            and dot(p["k"], row["qp"]["continuous_rates"]) <= p["B"]
            and all(0 <= r <= u for r, u in zip(row["qp"]["continuous_rates"], p["u"]))
            for row in value["rows"]), {"rows": len(value["rows"])})
        lo, hi = value["proved_global_bounds"]
        trace.check(name + ".global_bounds_order", 0 <= lo <= hi and value["gap"] == hi - lo,
                    {"bounds": (lo, hi), "grid": value["grid_upper"], "cells": value["cell_upper"],
                     "quadratic": value["quadratic_upper"]})
        if name == "R03":
            trace.check(name + ".strict_curvature_and_positive_candidate", value["chi"] == F(91, 96)
                        and lo > 0 and value["startup"]["decision"] == "certified_positive_candidate",
                        {"chi": value["chi"], "startup": value["startup"]})
        if name == "R04":
            trace.check(name + ".nonconcave_but_global_bounds", value["chi"] == F(-1, 3)
                        and value["extra_witness"]["true_bounds"][0] >= F(3, 65536)
                        and lo > p["K"], {"chi": value["chi"], "witness": value["extra_witness"], "bounds": (lo, hi)})
            trace.check(name + ".zero_anchor_is_not_global", value["rows"][0]["qp"]["continuous_rates"] == (F(0),)
                        and value["startup"]["decision"] == "certified_positive_candidate", value["startup"])
        if name == "R05":
            trace.check(name + ".zero_is_globally_optimal", (lo, hi) == (F(0), F(0))
                        and value["startup"]["decision"] == "certified_idle", value["startup"])
    else:
        trace.check(name + ".three_coarse_bound_verdicts", tuple(x["decision"] for x in value["decisions"])
                    == ("certified_positive_candidate", "unresolved", "certified_idle"), value["decisions"])
        prefix = value["rejection_call_prefix"]
        trace.check(name + ".underflow_retained_before_reject", value["rejected"]["expected_exception"]["type"] == "ValueError"
                    and "zero lower sqrt" in value["rejected"]["expected_exception"]["message"]
                    and sum(c["role"] == "sqrt" and c["retained"] for c in prefix) == 1
                    and not any(c["role"] == "exp" for c in prefix), value)
        sqrt_call = next(c for c in prefix if c["role"] == "sqrt")
        saved = trace.saved_value(sqrt_call["return"])
        trace.check(name + ".saved_underflow_exact_bracket", saved["s"] == F(1, 1 << 386)
                    and saved["root"].lo == 0 and saved["root"].hi == F(1, 1 << 192)
                    and saved["integer_root"] == 0, saved)


def qualify(trace):
    matrix = trace.call("matrix", fixed_matrix, {})
    trace.control("INPUT_MATRIX.json", matrix)
    results = []
    for spec in matrix["cases"]:
        trace.case = spec["id"]
        function = (degenerate_case if spec["id"] in ("R01", "R02") else
                    guard_case if spec["id"] == "R06" else grid_case)
        value = trace.call("case", lambda spec=spec, function=function: function(spec, trace), spec)
        # The entire returned case is now durable, before any qualification assertion.
        results.append(value)
        check_case(value, trace)
    counts = trace.counts()
    roles = counts["roles"]
    positive = sum(c.get("risk_branch") == "positive_energy" and c["retained"] for c in trace.calls)
    expected = matrix["expected"]
    trace.check("fixed_call_matrix", roles["qp"]["requested"] == expected["qp_calls"]
                and roles["risk"]["requested"] == expected["risk_requests"]
                and roles["risk"]["retained"] == expected["risk_returns"]
                and roles["risk"]["expected_exceptions"] == 1
                and roles["case"]["retained"] == 6 and roles["startup"]["retained"] == 8,
                {"expected": expected, "actual": counts})
    trace.check("strict_backend_relations", roles["sqrt"]["retained"] == positive + 1
                and roles["exp"]["retained"] == 2 * positive
                and roles["sqrt"]["requested"] <= expected["sqrt_max"]
                and roles["exp"]["requested"] <= expected["exp_max"]
                and counts["requested"] <= expected["total_named_requests_max"], counts)
    trace.check("no_unretained_return", all(not c["returned"] or c["retained"] for c in trace.calls), counts)
    return {"schema": "ndu.saturated-clock-risk.actual.v1", "passed": True,
            "semantic_cases": 6, "matrix": matrix, "case_results": tuple(results),
            "counts_before_final_return": trace.counts(),
            "scope": "new independent-clock radial saturation; no original NDU profile changed",
            "R06_unknown_is_coarse_bound_logic_not_a_forecast": True,
            "no_model_codec_target_or_policy_gradient_execution": True}
