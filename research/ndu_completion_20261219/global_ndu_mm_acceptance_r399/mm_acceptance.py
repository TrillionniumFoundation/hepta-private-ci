"""Conditional exact MM gate for the unchanged global terminal NDU objective.

No model, optimizer, estimator, square root, activation or filesystem effects.
SHA labels identify declared contracts; this module does not prove their truth.
"""
from fractions import Fraction as F
import re

from joint_moment_state import Work


def _number(work, journal, name, value):
    row = {"name": name, "type": type(value).__name__, "accepted": False}
    journal["number_admission"].append(row)
    journal["current_input"] = name
    if type(value) is F:
        row["value"] = value
    work.number(value)
    row["accepted"] = True
    journal["current_input"] = None
    return value


def _band(work, journal, name, value):
    journal["current_input"] = name
    if type(value) is not tuple or len(value) != 2:
        raise ValueError("two exact endpoints required: " + name)
    lo = _number(work, journal, name + ".lower", value[0])
    hi = _number(work, journal, name + ".upper", value[1])
    if lo > hi:
        raise ValueError("ordered interval required: " + name)
    journal["bands"][name] = (lo, hi)
    return lo, hi


def _start(journal):
    journal.update(schema="hepta.global-ndu.mm-gate.v1", number_admission=[],
                   current_input=None, bands={}, stages={}, prepared_result=None,
                   identity_admission=[], current_identity=None,
                   actual_coverage_admitted=False, cost_ledger_admitted=False,
                   supplied_law_witness_checked=False, parameter_update_performed=False,
                   global_policy_optimum_claimed=False, square_root_calls=0)


def _base_parameters(work, journal, beta, delta, payoff_box):
    _number(work, journal, "beta", beta)
    _number(work, journal, "delta", delta)
    lower, upper = _band(work, journal, "payoff_box", payoff_box)
    if not 0 <= beta <= 4 or not 0 < delta <= 4 or not -4 <= lower <= upper <= 4:
        raise ValueError("original beta/delta/payoff domain")
    stages = journal["stages"]
    diameter = work.op("sub", upper, lower)
    stages["diameter"] = diameter
    square = work.op("mul", diameter, diameter)
    stages["diameter_square"] = square
    maximum_variance = work.op("div", square, F(4))
    stages["maximum_supported_variance"] = maximum_variance
    lower_square = work.op("mul", lower, lower)
    stages["payoff_lower_square"] = lower_square
    upper_square = work.op("mul", upper, upper)
    stages["payoff_upper_square"] = upper_square
    minimum_second = F(0) if lower <= 0 <= upper else min(lower_square, upper_square)
    maximum_second = max(lower_square, upper_square)
    return lower, upper, maximum_variance, minimum_second, maximum_second


def _identities(comparison, journal):
    keys = {"schema", "objective_family", "baseline", "candidate",
            "baseline_anchor_evidence", "evaluation_error_evidence", "parameter_freeze"}
    if type(comparison) is not dict or len(comparison) != len(keys) or set(comparison) != keys:
        raise ValueError("explicit complete comparison contract")
    if (type(comparison["schema"]) is not str or type(comparison["objective_family"]) is not str or
            comparison["schema"] != "hepta.global-ndu.mm-comparison.v1" or comparison["objective_family"] not in (
                "global_terminal_ndu", "global_terminal_empirical_quality")):
        raise ValueError("global terminal objective family required")
    common = ("input_law", "terminal_contract", "cost_contract", "units")
    own = ("policy", "execution_law", "moment_evidence")
    admitted = {"objective_family": comparison["objective_family"]}

    def label(role, name, value):
        journal["current_identity"] = [role, name]
        if type(value) is not str or re.fullmatch("[0-9a-f]{64}", value) is None:
            raise ValueError("explicit immutable comparison identity")
        journal["identity_admission"].append({"role": role, "name": name, "sha256": value})
        return value

    for role in ("baseline", "candidate"):
        row = comparison[role]
        if type(row) is not dict or len(row) != len(common + own) or set(row) != set(common + own):
            raise ValueError("policy and own execution-law evidence required")
        admitted[role] = {name: label(role, name, row[name]) for name in common + own}
    for name in common:
        if admitted["baseline"][name] != admitted["candidate"][name]:
            raise ValueError("common input/terminal/cost/unit contract required")
    admitted["baseline_anchor_evidence"] = label("common", "baseline_anchor_evidence",
                                                comparison["baseline_anchor_evidence"])
    admitted["parameter_freeze"] = label("common", "parameter_freeze", comparison["parameter_freeze"])
    errors = comparison["evaluation_error_evidence"]
    if type(errors) is not tuple or len(errors) != 2:
        raise ValueError("two explicit evaluation-error evidence identities")
    admitted["evaluation_error_evidence"] = tuple(
        label(role, "evaluation_error_evidence", value)
        for role, value in zip(("baseline", "candidate"), errors))
    journal["current_identity"] = None
    journal["declared_comparison"] = admitted
    return admitted


def _scaled_band(work, coefficient, interval, record):
    # Both products are retained before min/max, including negative coefficients.
    record["coefficient"] = coefficient
    record["input"] = interval
    record["products"] = []
    for index, value in enumerate(interval):
        record["current_endpoint"] = index
        record["products"].append(work.op("mul", coefficient, value))
    record["current_endpoint"] = None
    answer = (min(record["products"]), max(record["products"]))
    record["result"] = answer
    return answer


def _moment_support(work, journal, name, mean, second, box, maximum_variance, qrange):
    m = _band(work, journal, name + ".mean", mean)
    q = _band(work, journal, name + ".second", second)
    if not box[0] <= m[0] <= m[1] <= box[1] or not qrange[0] <= q[0] <= q[1] <= qrange[1]:
        raise ValueError("moment intervals outside declared bounded support")
    row = {}
    journal["stages"][name + "_support"] = row
    row["mean_lower_square"] = work.op("mul", m[0], m[0])
    row["mean_upper_square"] = work.op("mul", m[1], m[1])
    minimum_square = F(0) if m[0] <= 0 <= m[1] else min(
        row["mean_lower_square"], row["mean_upper_square"])
    maximum_square = max(row["mean_lower_square"], row["mean_upper_square"])
    row["variance_outer_lower"] = max(F(0), work.op("sub", q[0], maximum_square))
    row["variance_outer_upper"] = work.op("sub", q[1], minimum_square)
    if row["variance_outer_upper"] < row["variance_outer_lower"] or row["variance_outer_lower"] > maximum_variance:
        raise ValueError("moment intervals contain no supported variance")
    # These necessary constraints are not a physical-law or joint coverage proof.
    return m, q


def certify_edit(*, old_mean, old_second, new_mean, new_second,
                 beta, delta, eta, scale, payoff_box,
                 baseline_actual_mean, baseline_actual_variance, baseline_root,
                 error_old, error_new, threshold, comparison, journal):
    """Return a conditional lower bound; accepted never performs an update.

    Moment intervals may describe bounded surrogate laws. Explicit error_old
    and error_new bound their G discrepancy from the respective actual laws.
    The baseline anchor intervals must instead cover the actual baseline law.
    """
    with Work(journal, "conditional_global_mm_edit") as work:
        _start(journal)
        identities = _identities(comparison, journal)
        lower, upper, vmax, qmin, qmax = _base_parameters(
            work, journal, beta, delta, payoff_box)
        for name, value in (("eta", eta), ("scale", scale),
                            ("error_old", error_old), ("error_new", error_new),
                            ("threshold", threshold)):
            _number(work, journal, name, value)
        if not lower <= eta <= upper or not 1 <= scale <= 64:
            raise ValueError("original eta/auxiliary-scale domain")
        if min(error_old, error_new, threshold) < 0:
            raise ValueError("nonnegative explicit error and threshold required")
        old_m, old_q = _moment_support(
            work, journal, "old", old_mean, old_second, payoff_box, vmax, (qmin, qmax))
        new_m, new_q = _moment_support(
            work, journal, "new", new_mean, new_second, payoff_box, vmax, (qmin, qmax))
        actual_m = _band(work, journal, "baseline_actual_mean", baseline_actual_mean)
        actual_v = _band(work, journal, "baseline_actual_variance", baseline_actual_variance)
        roots = _band(work, journal, "baseline_root", baseline_root)
        if not lower <= actual_m[0] <= actual_m[1] <= upper:
            raise ValueError("actual baseline mean outside declared payoff box")
        if not 0 <= actual_v[0] <= actual_v[1] <= vmax or roots[0] < 1:
            raise ValueError("actual baseline variance/root support")
        stages = journal["stages"]
        root_check = {"root_interval": roots, "variance_interval": actual_v}
        stages["baseline_root_check"] = root_check
        root_check["variance_lower_over_delta"] = work.op("div", actual_v[0], delta)
        root_check["target_lower"] = work.op("add", F(1), root_check["variance_lower_over_delta"])
        root_check["variance_upper_over_delta"] = work.op("div", actual_v[1], delta)
        root_check["target_upper"] = work.op("add", F(1), root_check["variance_upper_over_delta"])
        root_check["root_lower_square"] = work.op("mul", roots[0], roots[0])
        root_check["root_upper_square"] = work.op("mul", roots[1], roots[1])
        if (root_check["root_lower_square"] > root_check["target_lower"] or
                root_check["root_upper_square"] < root_check["target_upper"]):
            raise ValueError("root interval fails full actual-variance enclosure")
        root_check["accepted_squared_witness"] = True
        root_check["interval_extends_beyond_auxiliary_cap"] = roots[1] > 64
        coefficients = {}
        stages["coefficients"] = coefficients
        coefficients["twice_scale"] = work.op("mul", F(2), scale)
        coefficients["beta_eta"] = work.op("mul", beta, eta)
        coefficients["beta_eta_over_scale"] = work.op("div", coefficients["beta_eta"], scale)
        coefficients["mean"] = work.op("add", F(1), coefficients["beta_eta_over_scale"])
        coefficients["beta_over_twice_scale"] = work.op("div", beta, coefficients["twice_scale"])
        coefficients["second"] = work.op("sub", F(0), coefficients["beta_over_twice_scale"])
        differences = {"mean": [], "second": []}
        stages["moment_differences"] = differences
        differences["mean"].append(work.op("sub", new_m[0], old_m[1]))
        differences["mean"].append(work.op("sub", new_m[1], old_m[0]))
        differences["second"].append(work.op("sub", new_q[0], old_q[1]))
        differences["second"].append(work.op("sub", new_q[1], old_q[0]))
        scaled = {"mean": {}, "second": {}}
        stages["scaled_differences"] = scaled
        mean_term = _scaled_band(work, coefficients["mean"], tuple(differences["mean"]), scaled["mean"])
        second_term = _scaled_band(work, coefficients["second"], tuple(differences["second"]), scaled["second"])
        delta_g = []
        stages["surrogate_G_difference"] = delta_g
        delta_g.append(work.op("add", mean_term[0], second_term[0]))
        delta_g.append(work.op("add", mean_term[1], second_term[1]))
        anchor = {"mean_offsets": [], "scale_offsets": []}
        stages["baseline_actual_anchor"] = anchor
        for value in actual_m:
            anchor["mean_offsets"].append(work.op("sub", eta, value))
        for value in roots:
            anchor["scale_offsets"].append(work.op("sub", scale, value))
        anchor["mean_radius"] = max(abs(value) for value in anchor["mean_offsets"])
        anchor["scale_radius"] = max(abs(value) for value in anchor["scale_offsets"])
        anchor["mean_radius_square"] = work.op("mul", anchor["mean_radius"], anchor["mean_radius"])
        anchor["scale_radius_square"] = work.op("mul", anchor["scale_radius"], anchor["scale_radius"])
        anchor["delta_scale_radius_square"] = work.op("mul", delta, anchor["scale_radius_square"])
        anchor["squared_gap_sum"] = work.op("add", anchor["mean_radius_square"], anchor["delta_scale_radius_square"])
        anchor["gap_upper"] = work.op("mul", coefficients["beta_over_twice_scale"], anchor["squared_gap_sum"])
        correction = {}
        stages["actual_gain_lower"] = correction
        correction["combined_G_error"] = work.op("add", error_old, error_new)
        correction["after_G_error"] = work.op("sub", delta_g[0], correction["combined_G_error"])
        correction["lower"] = work.op("sub", correction["after_G_error"], anchor["gap_upper"])
        correction["surplus_above_threshold"] = work.op("sub", correction["lower"], threshold)
        accepted = correction["surplus_above_threshold"] > 0
        result = {
            "schema": "hepta.global-ndu.mm-edit-result.v1",
            "objective_family": comparison["objective_family"],
            "conclusion": "CONDITIONALLY_CERTIFIED" if accepted else "NOT_CERTIFIED",
            "accepted_under_declared_assumptions": accepted,
            "surrogate_G_difference": tuple(delta_g),
            "baseline_actual_anchor_gap_upper": anchor["gap_upper"],
            "actual_J_gain_lower": correction["lower"],
            "strict_threshold": threshold,
            "surplus_above_threshold": correction["surplus_above_threshold"],
            "common_auxiliary_parameters": {"beta": beta, "delta": delta, "eta": eta, "scale": scale},
            "declared_comparison": identities,
            "baseline_root_interval": roots,
            "actual_coverage_admitted": False, "cost_ledger_admitted": False,
            "policy_activation": False, "parameter_update_performed": False,
            "global_policy_optimum_claimed": False,
        }
        journal["prepared_result"] = result
        return work.finish(result)


def finite_scale_truncation_bound(*, beta, delta, payoff_box, maximum, journal):
    """Bound a deliberately truncated auxiliary maximization, not an MM gap.

    This separate result does not weaken the old outer_grid_bound admission.
    Do not deduct it again if a baseline anchor gap already includes truncation.
    """
    with Work(journal, "finite_scale_truncation") as work:
        _start(journal)
        _base_parameters(work, journal, beta, delta, payoff_box)
        _number(work, journal, "maximum", maximum)
        if not 1 <= maximum <= 64:
            raise ValueError("original maximum auxiliary-scale domain")
        row = {}
        journal["stages"]["finite_scale"] = row
        row["maximum_square"] = work.op("mul", maximum, maximum)
        row["variance_over_delta"] = work.op(
            "div", journal["stages"]["maximum_supported_variance"], delta)
        row["maximum_possible_optimal_scale_square"] = work.op("add", F(1), row["variance_over_delta"])
        covered = row["maximum_square"] >= row["maximum_possible_optimal_scale_square"]
        bound = F(0)
        if not covered:
            row["denominator"] = work.op("mul", F(8), maximum)
            row["numerator"] = work.op("mul", beta, journal["stages"]["diameter_square"])
            bound = work.op("div", row["numerator"], row["denominator"])
        result = {
            "schema": "hepta.global-ndu.finite-scale-result.v1",
            "whole_payoff_box_optimal_scale_covered": covered,
            "unrestricted_to_restricted_loss_upper": bound,
            "conditional_on_common_payoff_box": payoff_box,
            "maximum_auxiliary_scale": maximum,
            "not_an_extra_deduction_when_anchor_already_covers_gap": True,
            "actual_coverage_admitted": False, "policy_activation": False,
        }
        journal["prepared_result"] = result
        return work.finish(result)


