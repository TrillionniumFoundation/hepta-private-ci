"""Sixteen fixed synthetic Fraction cases; no bank, saved tree, or model."""
from fractions import Fraction as Q
import quotient_error_bounds as tested
from floor_contract import floor_moment_certificate
import independent_reference as ref


IDS = ("K01", "K02", "H01", "H02", "D01", "D02", "C01", "C02",
       "W01", "W02", "F01", "F02", "R01", "R02", "R03", "R04")
EXPECTED = dict(groups=16, requested=21, attempted=21, returned=16,
                exceptions=5, retained_returns=16, retained_exceptions=5,
                reference_evidence=16, records=92)


def law(weights=(Q(1), Q(1)), x=(Q(-1), Q(1)), labels=("a", "b")):
    return tested.Law(weights, x, labels)


def result(checks, reference):
    return {"checks": tuple((name, bool(ok)) for name, ok in checks),
            "independent_reference": reference}


def refusal(meter, label, fn, args, exception):
    try:
        meter.call(label, fn, *args)
    except Exception as actual:
        return type(actual) is exception, {
            "expected_type": exception.__name__,
            "actual_type": type(actual).__name__, "actual_args": actual.args}
    return False, {"expected_type": exception.__name__, "unexpected_return": True}


def run(case, meter):
    if case == "K01":
        a = law((Q(1), Q(3)))
        b = law((Q(1), Q(3)), (Q(-2), Q(2)))
        sa = meter.call("population.a", tested.population, a)
        sb = meter.call("population.b", tested.population, b)
        ra = ref.two_atom_reference(a.weights, a.increments, (Q(0), Q(1)))
        rb = ref.two_atom_reference(b.weights, b.increments, (Q(0), Q(1)))
        za, zb = sa["a"]["b"] / sa["covariance"], sb["a"]["b"] / sb["covariance"]
        return result((
            ("same_P", sa["P"] == sb["P"] == {"a": Q(1, 4), "b": Q(3, 4)}),
            ("closed_form_C", sa["covariance"] == ra["covariance"] == Q(3, 4)
             and sb["covariance"] == rb["covariance"] == Q(3)),
            ("different_Z", za == ra["z"] == Q(1, 2)
             and zb == rb["z"] == Q(1, 4)),
            ("same_mean_utility", ra["mean_utility"] == rb["mean_utility"] == Q(3, 4)),
        ), {"a": ra, "b": rb, "evaluated_class_z": (za, zb)})
    if case == "K02":
        a = law((Q(1), Q(3)), labels=("same", "same"))
        s = meter.call("population.collapsed_class", tested.population, a)
        return result((
            ("class_mass_one", s["P"] == {"same": Q(1)}),
            ("class_centered_zero", s["a"] == {"same": Q(0)}),
            ("physical_covariance_retained", s["covariance"] == Q(3, 4)),
        ), {"physical_support": 2, "class_count": 1,
            "variance_from_pq_dx2": Q(3, 16) * 4})
    if case == "H01":
        a = law((Q(1), Q(3)), (Q(-2), Q(2)))
        b = law()
        da = tested.Driver(Q(3, 32), Q(1, 32), Q(3, 16), Q(1, 1000))
        db = tested.Driver(Q(3, 32), Q(1, 32), Q(3, 16), Q(0))
        s = meter.call("c0_defect.nonzero", tested.c0_defect, a, b, da, db)
        expected = {"tv": Q(1, 4), "centered_l1": Q(1, 2),
                    "covariance_difference": Q(2), "covariance_lower": Q(1),
                    "reference_centered_l1": Q(1), "z_upper": Q(27, 16),
                    "conditional_upper": Q(10139, 14000),
                    "whole_box_margins": (Q(133, 40), Q(53, 40))}
        return result(tuple((k, s[k] == v) for k, v in expected.items()), expected)
    if case == "H02":
        a = law((Q(27), Q(133)))
        margin = meter.call("box_margin.equality", tested.box_margin, a)
        d = tested.Driver(Q(1, 20), Q(0), Q(1, 4), Q(0))
        rejected, evidence = refusal(
            meter, "c0_defect.equality_refusal", tested.c0_defect,
            (a, a, d, d), ValueError)
        # |(tanh^2)'|<1 gives an alternative strictly positive numerator,
        # despite rejection by the weaker sufficient gate.
        stronger = Q(27, 160) - Q(1, 4) / 2
        return result((("gate_exactly_zero", margin == 0),
                       ("expected_conservative_refusal", rejected),
                       ("not_an_impossibility_certificate", stronger == Q(7, 160) > 0)),
                      {"refusal": evidence, "alternative_numerator_lower": stronger})
    if case == "D01":
        zero3, zero2 = (Q(0),) * 3, (Q(0),) * 2
        s = meter.call("depth2.emit", tested.depth2_bound,
                       (Q(1), Q(0), Q(0)), zero2, zero3, zero3)
        return result((("emit_not_discounted", s["root_upper"] == Q(1)),
                       ("wrong_L_squared_is_smaller", Q(400, 441) < Q(1))),
                      {"forced_emit_true": Q(1), "forced_emit_abstract": Q(0),
                       "exact_difference": Q(1), "scope": "forced Emit / declared full-action class"})
    if case == "D02":
        zero3, zero2 = (Q(0),) * 3, (Q(0),) * 2
        s = meter.call("depth2.two_continuations", tested.depth2_bound,
                       (Q(0), Q(0), Q(1, 10)), zero2, zero3, zero3)
        r = ref.two_constant_cubic_steps(Q(1, 10))
        return result((("two_actual_linear_roots", s["root_upper"] == r["second"] == Q(40, 441)),
                       ("stop_depth_bounds", s["stop_depth_bounds"] == (Q(0), Q(0), Q(40, 441)))),
                      r)
    if case == "C01":
        s = meter.call("external_moment.zero_fee", tested.external_moment_bound,
                       Q(1, 20), Q(1, 4), Q(21, 20), Q(1, 10), Q(0), Q(1))
        c = meter.call("ce_error.positive_lower", tested.ce_error_bound,
                       Q(13, 100), Q(5, 8))
        r = ref.physical_mixture_reference()
        return result((("moment_bound", s["conditional_upper"] == Q(13, 100)),
                       ("independent_mixture_is_enclosed", r["difference"] == Q(1, 8) <= s["conditional_upper"]),
                       ("rational_log_upper", c == Q(13, 250))),
                      {"mixture": r, "exp_fee_certificate": "exp(0)=1 exactly",
                       "log_inequality": "log(1+x)<=x for x>=0"})
    if case == "C02":
        s = meter.call("regret.risk_margin", tested.constrained_regret,
                       Q(1, 100), Q(1, 200), Q(1, 1000))
        required, robust = Q(1, 200), Q(1, 100)
        worst_abstract = robust - Q(1, 200)
        unsafe_comparator_abstract = Q(1, 200) - Q(1, 200)
        return result((("acceptance_margin", s["abstract_ce_margin"] == required),
                       ("robust_comparator_included", worst_abstract == required),
                       ("no_unmargined_claim", unsafe_comparator_abstract < required
                        and not s["covers_unmargined_or_larger_policy_class"]),
                       ("regret_bound", s["common_robust_class_regret"] == Q(21, 1000))),
                      {"B": Q(0), "true_robust_CE": robust,
                       "worst_abstract_CE": worst_abstract,
                       "smaller_margin_abstract_CE": unsafe_comparator_abstract})
    if case == "W01":
        yes = meter.call("reserve.boundary_pass", tested.reserve_predicate, (10,), (4,), (6,))
        no = meter.call("reserve.worst_branch_refusal", tested.reserve_predicate, (10,), (4,), (7,))
        return result((("boundary_completed", yes["covered_by_supplied_bounds"]),
                       ("all_paths_required", not no["covered_by_supplied_bounds"]),
                       ("average_is_not_path_gate", Q(7 + 11, 2) <= 10 < 11)),
                      {"positive_probability_path_costs": (7, 11), "mean": Q(9), "maximum": 11})
    if case == "W02":
        yes = meter.call("reserve.two_E_comparator", tested.reserve_predicate, (9,), (9,), (0,))
        no = meter.call("reserve.one_E_excluded", tested.reserve_predicate, (9,), (10,), (0,))
        return result((("robust_resource_comparator", yes["covered_by_supplied_bounds"]),
                       ("feasible_boundary_may_be_excluded", not no["covered_by_supplied_bounds"])),
                      {"B": 10, "error": 1, "safe_estimated_limit": 9,
                       "robust_true_and_estimated": (8, 9), "boundary_true_and_estimated": (9, 10)})
    if case in ("F01", "F02"):
        m = (Q(1), Q(7), Q(13)) if case == "F01" else (Q(1), Q(13), Q(13))
        s = meter.call("floor.moment_certificate", floor_moment_certificate, m)
        r = ref.floor_vertices(m)
        checks = [("independent_vertices", s["closed_floor_optimal_moment"] == r["minimum_moment"]),
                  ("correct_span_enclosure", s["gap_log_argument"] <= s["span_bound_log_argument"])]
        if case == "F01":
            checks += [("strict_wrong_constant_counterexample", s["gap_log_argument"] == Q(17, 8) > Q(8, 7))]
        else:
            checks += [("span_bound_tight", s["gap_log_argument"] == s["span_bound_log_argument"] == Q(5, 2)),
                       ("original_Q_100_counterexample", Q(7, 8) + Q(5, 8) == Q(3, 2) > Q(8, 7))]
        return result(checks, {"vertices": r, "ordered_positive_log_arguments_only": True,
                              "exp4_strict_lower_witness": "e^4 > 1+4 = 5",
                              "quality_box_embedding": "Q_i=1-log(m_i)/4 is in (0,1]; e^4>1+4+8=13",
                              "common_moment_scale": "exp(-4) cancels from all moment ratios and optimizing pi",
                              "exp_log_function_calls": 0})
    if case == "R01":
        ok, r = refusal(meter, "population.zero_mass", tested.population,
                        (law((Q(0), Q(1))),), ValueError)
    elif case == "R02":
        ok, r = refusal(meter, "population.zero_rank", tested.population,
                        (law(x=(Q(1), Q(1))),), ValueError)
    elif case == "R03":
        ok, r = refusal(meter, "population.bool_mass", tested.population,
                        (law((True, Q(1))),), TypeError)
    elif case == "R04":
        ok, r = refusal(meter, "population.bit_cap", tested.population,
                        (law((Q(2 ** 4096), Q(1))),), ValueError)
    else:
        raise ValueError("unknown fixed case")
    return result((("exact_refusal_type", ok),), r)
