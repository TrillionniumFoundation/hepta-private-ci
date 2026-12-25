"""Interval-aware finite complete-policy mixture; no midpoint or execution authority."""
import time
from fractions import Fraction
import interval_column_lp as lp
from policy_column_export import export_column

MAX_REQUEST_BYTES = 32 * 1024 * 1024
PROFILE = "hepta.complete-policy-interval-lp.v1"

def need(value, message):
    if not value:
        raise ValueError(message)

def bounded_fraction(value, positive=False):
    need(type(value) is Fraction, "exact Fraction required")
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
         <= lp.LIMITS["input_bits"], "interval input bit cap")
    need(value >= 0 and (not positive or value > 0), "nonnegative coefficient")
    return value

def read_pair(value, positive=False):
    need(type(value) is list and len(value) == 2, "canonical rational pair")
    parts = []
    for text in value:
        need(type(text) is str and 1 <= len(text) <= 1234
             and (text == "0" or (text[0] in "123456789" and text.isascii()
                                  and text.isdigit())), "canonical integer text")
        number = int(text)
        need(number.bit_length() <= lp.LIMITS["input_bits"], "interval input bit cap")
        parts.append(number)
    need(parts[1] > 0, "positive rational denominator")
    result = Fraction(*parts)
    need([str(result.numerator), str(result.denominator)] == value,
         "reduced canonical rational")
    return bounded_fraction(result, positive)

def eta_exact(bits):
    need(type(bits) is str and len(bits) == 16
         and all(x in "0123456789abcdef" for x in bits), "eta word")
    word = int(bits, 16)
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(word >> 63 == 0 and word != 0 and exponent != 2047,
         "positive finite eta")
    numerator = fraction if exponent == 0 else fraction + (1 << 52)
    shift = -1074 if exponent == 0 else exponent - 1023 - 52
    result = (Fraction(numerator << shift) if shift >= 0
              else Fraction(numerator, 1 << -shift))
    return bounded_fraction(result, positive=True)

def solve_bounds(columns, budget, eta, work):
    """Mathematical primitive. Complete-law provenance is admitted by solve_requests."""
    work.check()
    bounded_fraction(budget)
    bounded_fraction(eta, positive=True)
    need(type(columns) is list and 1 <= len(columns) <= 8, "finite interval class")
    names, lower, upper = set(), [], []
    for row in columns:
        need(type(row) is tuple and len(row) == 5, "interval column tuple")
        name, ml, mu, cl, cu = row
        need(type(name) is str and name and len(name) <= 64
             and name not in names, "bounded unique policy ID")
        names.add(name)
        for value in (ml, mu):
            bounded_fraction(value, positive=True)
        for value in (cl, cu):
            bounded_fraction(value)
        need(ml <= mu and cl <= cu, "ordered coefficient bounds")
        lower.append((name, ml, cl))
        upper.append((name, mu, cu))
    optimistic = lp.solve(lower, budget, work)
    lower_check = lp.verify(lower, budget, optimistic, work)
    conservative = lp.solve(upper, budget, work)
    upper_check = lp.verify(upper, budget, conservative, work)
    result = dict(profile=PROFILE, columns=columns, budget=budget, eta=eta,
        optimistic=optimistic, conservative=conservative,
        independent_LP_checks=[lower_check, upper_check],
        selected_weights=None, selected_moment_bounds=None,
        selected_physical_cost_bounds=None, true_finite_optimum_bounds=None,
        CE_suboptimality_upper_without_log=None,
        scope="Supplied finite complete-policy root lotteries only",
        authority="deny_all", policy_weight_or_latent_averaging=False,
        actual_lottery_execution_and_overhead_accounted=False,
        new_exp_log_calls=0, all_framework_blockers_closed=False)
    if optimistic["status"] == "infeasible":
        need(conservative["status"] == "infeasible", "nested feasibility contradiction")
        result["status"] = "infeasible_for_all_enclosed_coefficients"
    elif conservative["status"] == "infeasible":
        result["status"] = "no_certified_feasible_mixture_actual_feasibility_unresolved"
    else:
        need(optimistic["status"] == "optimal", "optimistic optimum required")
        x = conservative["optimal"]["x"]
        lower_value = optimistic["optimal"]["moment"]
        upper_value = conservative["optimal"]["moment"]
        moment_lo = work.total([work.op("mul", a, row[1]) for a, row in zip(x, columns)])
        cost_lo = work.total([work.op("mul", a, row[3]) for a, row in zip(x, columns)])
        cost_hi = work.total([work.op("mul", a, row[4]) for a, row in zip(x, columns)])
        need(0 < lower_value <= moment_lo <= upper_value and cost_hi <= budget,
             "enclosed true optimum and conservative feasibility")
        loss = work.op("div", work.op("sub",
            work.op("div", upper_value, lower_value), work.q(1)), eta)
        need(loss >= 0, "nonnegative CE loss")
        result.update(status="conservative_feasible_finite_optimum_enclosed",
            selected_weights=x, selected_moment_bounds=(moment_lo, upper_value),
            selected_physical_cost_bounds=(cost_lo, cost_hi),
            true_finite_optimum_bounds=(lower_value, upper_value),
            CE_suboptimality_upper_without_log=loss)
    work.check()
    result["arithmetic_counts"] = dict(work.counts)
    return result

def solve_requests(requests, budget_pair, work):
    """Freshly export original pinned complete trees, never trust a supplied column dict."""
    work.check()
    need(type(requests) is list and 1 <= len(requests) <= 8, "finite request class")
    total_bytes = 0
    for request in requests:
        need(type(request) is tuple and len(request) == 4, "frozen request tuple")
        need(type(request[0]) is bytes and type(request[1]) is bytes, "original input bytes")
        total_bytes += len(request[0]) + len(request[1])
        need(total_bytes <= MAX_REQUEST_BYTES, "aggregate original input byte cap")
    exported, intervals, signature = [], [], None
    for request in requests:
        work.check()
        column = export_column(*request)
        work.check()
        need(column["contract_revision"] == 3
             and column["status"] == "bound_complete_column"
             and column["authority"] == "deny_all"
             and column["numeric_scope"] == "conditional_on_frozen_leaf_evidence"
             and column["all_supported_paths_completed"] is True
             and column["numeric_verifier_or_decoder_authentication_performed"] is False,
             "unchanged complete-column admission")
        current = (column["scope"], column["context_catalog_sha"],
                   column["joint_law_source_sha"], column["path_budget_mac"])
        need(signature is None or current == signature, "incomparable policy columns")
        signature = current
        bounds = column["unrounded_root_bounds"]
        ml, mu = read_pair(bounds["lo"], True), read_pair(bounds["hi"], True)
        cost = read_pair(column["expected_physical_mac"])
        need(column["root_moment"]["kind"] in
             ("exact_rational_reference", "saved_interval160"), "unsupported root numeric kind")
        intervals.append((column["policy_id"], ml, mu, cost, cost))
        exported.append(column)
    result = solve_bounds(intervals, read_pair(budget_pair),
                          eta_exact(signature[0]["eta_bits"]), work)
    result.update(admitted_columns=exported, original_input_bytes=total_bytes,
        numeric_scope="conditional_on_frozen_leaf_evidence",
        root_bounds_consumed="Unrounded exact physical folds of all original leaf bounds",
        original_160bit_intervals_retained=True,
        external_decoder_or_numeric_verifier_authenticated=False,
        comparable_scope=signature[0],
        exporter_fraction_work=[column["work"] for column in exported],
        original_128bit_exact_adapter_unchanged=True)
    return result

def json_value(value):
    """Exact JSON projection only; Fraction endpoints never become floats."""
    if type(value) is Fraction:
        return [str(value.numerator), str(value.denominator)]
    if type(value) in (list, tuple):
        return [json_value(v) for v in value]
    if type(value) is dict:
        return {k: json_value(v) for k, v in value.items()}
    need(value is None or type(value) in (str, int, bool), "exact JSON value")
    return value

