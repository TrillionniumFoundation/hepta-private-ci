"""Conditional finite-history improvement with declared real logcosh-H.

This successor is not the original floating R381 operator. Same-kernel and
full-information bridges are external assumptions, never inferred from names.
"""
from variance_history_types import (
    Arithmetic, Band, ONE, ZERO, event_payoff, extremum, require, wire,
)
from nonlinear_history_types import (
    NonlinearProblem, signed_inverse_difference,
)
from nonlinear_history_admission import admit
from nonlinear_history_h import HAccess
from nonlinear_history_risk import risk_band


def backup(problem, key, action, continuation, arithmetic, h_access,
           domains, coarse, journal, phase):
    row = dict(history=key, action=action.label, phase=phase,
               status="STARTED", lp=[])
    journal["backups"].append(row)
    if action.stop is not None:
        row.update(operator="DIRECT_STOP", result=wire(action.stop), status="COMPLETE")
        return action.stop
    payoffs = []
    row["payoffs"] = []
    for outcome in action.outcomes:
        value = event_payoff(outcome, continuation[outcome.child], arithmetic)
        payoffs.append(value)
        row["payoffs"].append(wire(value))
    label = phase + "." + key + "." + action.label
    value = risk_band(problem.profile, payoffs,
                      [o.probability for o in action.outcomes], arithmetic, row, label)
    rhs = Band(arithmetic.add(value.lo, arithmetic.mul(
        problem.profile.delta, action.rate.lo)),
        arithmetic.add(value.hi, arithmetic.mul(
            problem.profile.delta, action.rate.hi)))
    row["exact_rhs"] = wire(rhs)
    result = h_access.invert(rhs, domains[key], coarse[(key, action.label)], label)
    row.update(operator="VARIANCE_F_THEN_DECLARED_LOGCOSH_H_INVERSE",
               result=wire(result), status="COMPLETE")
    return result


def setup_assessment(problem, baseline, candidate, gains, arithmetic,
                     h_access, setup_record, journal):
    root, setup = problem.root, problem.setup
    upper_before = arithmetic.sub(candidate[root].hi, baseline[root].lo)
    if setup is None:
        return dict(applied=False, net_gain_lower=wire(gains[root]),
                    net_gain_upper=wire(upper_before),
                    conditional_positive=gains[root] > ZERO)
    row = dict(status="STARTED", stage=setup.stage,
               common_cost=wire(setup.common_cost),
               incremental_candidate_cost=wire(setup.incremental_candidate_cost),
               common_rate=wire(setup.common_rate), domain=wire(setup.domain))
    journal["setup_evaluation"] = row
    delta = problem.profile.delta

    def rhs(value, extra):
        return Band(arithmetic.add(arithmetic.sub(arithmetic.sub(
            value.lo, setup.common_cost.hi), extra.hi),
            arithmetic.mul(delta, setup.common_rate.lo)),
            arithmetic.add(arithmetic.sub(arithmetic.sub(
                value.hi, setup.common_cost.lo), extra.lo),
                arithmetic.mul(delta, setup.common_rate.hi)))

    old_rhs = rhs(baseline[root], Band(ZERO, ZERO))
    new_rhs = rhs(candidate[root], setup.incremental_candidate_cost)
    row.update(baseline_exact_rhs=wire(old_rhs), candidate_exact_rhs=wire(new_rhs))
    old = h_access.invert(old_rhs, setup_record, setup_record["coarse"], "SETUP.BASELINE")
    new = h_access.invert(new_rhs, setup_record, setup_record["coarse"], "SETUP.CANDIDATE")
    low_slope, high_slope = setup_record["slopes"]
    d_low = arithmetic.sub(gains[root], setup.incremental_candidate_cost.hi)
    d_high = arithmetic.sub(upper_before, setup.incremental_candidate_cost.lo)
    require(d_low <= d_high, "setup signed RHS difference enclosure")
    lower = signed_inverse_difference(d_low, low_slope, high_slope, True, arithmetic)
    upper = signed_inverse_difference(d_high, low_slope, high_slope, False, arithmetic)
    require(lower <= upper, "setup inverse difference enclosure")
    row.update(
        baseline_value=wire(old), candidate_value=wire(new),
        cancelled_rhs_difference=wire(Band(d_low, d_high)),
        slopes=wire((low_slope, high_slope)), net_gain_lower=wire(lower),
        net_gain_upper=wire(upper), conditional_positive=lower > ZERO,
        proved_worse_with_declared_extra_fee=upper < ZERO,
        common_invoice_and_rate_cancellation_is_external_same_model_assumption=True,
        actual_fallback_cost_is_not_waived=True, status="COMPLETE")
    return row


def analyze(problem, journal):
    require(type(journal) is dict and not journal, "fresh caller-owned journal required")
    journal.update(schema="hepta.variance-history.logcosh-H.v1",
                   status="STARTED", calls_entered=1, calls_returned=0,
                   first_error=None, current_history=None, result=None,
                   roots=[], backups=[], gain_rows=[], baseline={}, candidate={},
                   selected_policy={}, local_margin={}, gain_lower={},
                   checked_operations=0, maximum_integer_bits=0,
                   isqrt_started=0, isqrt_returned=0)
    arithmetic = Arithmetic(journal)
    try:
        require(type(problem) is NonlinearProblem, "NonlinearProblem required")
        h_access = HAccess(problem.profile, arithmetic, journal)
        order, span, domains, coarse, setup_record = admit(
            problem, arithmetic, h_access, journal)
        baseline, candidate, selected, margins, gains = {}, {}, {}, {}, {}
        for key in order:
            journal["current_history"] = key
            node = problem.histories[key]
            if node.terminal is not None:
                baseline[key], selected[key], margins[key] = node.terminal, None, ZERO
            else:
                values = {}
                for action in node.actions:
                    values[action.label] = backup(
                        problem, key, action, baseline, arithmetic, h_access,
                        domains, coarse, journal, "BASELINE_CONTINUATION")
                baseline[key] = values[node.baseline]
                chosen, margin = node.baseline, ZERO
                for action in node.actions:
                    difference = arithmetic.sub(values[action.label].lo, baseline[key].hi)
                    if action.label != node.baseline and difference > margin:
                        chosen, margin = action.label, difference
                selected[key], margins[key] = chosen, margin
            journal["baseline"][key] = wire(baseline[key])
            journal["selected_policy"][key] = selected[key]
            journal["local_margin"][key] = wire(margins[key])
        density_lower = arithmetic.sub(ONE, arithmetic.mul(problem.profile.beta, span))
        journal["density_lower"] = wire(density_lower)
        for key in order:
            journal["current_history"] = key
            node = problem.histories[key]
            row = dict(history=key, status="STARTED", lp=[])
            journal["gain_rows"].append(row)
            if node.terminal is not None:
                candidate[key], gains[key] = node.terminal, ZERO
                row["kind"] = "TERMINAL"
            else:
                action = next(a for a in node.actions if a.label == selected[key])
                candidate[key] = backup(
                    problem, key, action, candidate, arithmetic, h_access,
                    domains, coarse, journal, "SELECTED_POLICY")
                continuation, factor = ZERO, ZERO
                if action.stop is None:
                    low_slope, high_slope = domains[key]["slopes"]
                    factor = arithmetic.div(density_lower, high_slope)
                    coefficients = [arithmetic.mul(o.discount.lo, gains[o.child])
                                    for o in action.outcomes]
                    continuation = extremum(
                        [o.probability for o in action.outcomes], coefficients, False,
                        arithmetic, row["lp"], "nonnegative-child-gain")
                    row.update(slopes=wire((low_slope, high_slope)),
                               child_gain_coefficients=wire(coefficients))
                gains[key] = arithmetic.add(
                    margins[key], arithmetic.mul(factor, continuation))
                row.update(kind="STOP" if action.stop is not None else "CONTINUE",
                           selected_action=selected[key], local_margin=wire(margins[key]),
                           gain_factor=wire(factor), continuation_minimum=wire(continuation))
            require(gains[key] >= ZERO, "negative certified gain")
            require(gains[key] <= arithmetic.sub(candidate[key].hi, baseline[key].lo),
                    "gain and value enclosures inconsistent")
            journal["candidate"][key] = wire(candidate[key])
            journal["gain_lower"][key] = wire(gains[key])
            row.update(candidate_value=wire(candidate[key]), gain_lower=wire(gains[key]),
                       status="COMPLETE")
        assessment = setup_assessment(
            problem, baseline, candidate, gains, arithmetic, h_access, setup_record, journal)
        result = dict(
            objective_id=problem.objective_id, epoch_id=problem.epoch_id,
            clock_id=problem.clock_id, tariff_id=problem.tariff_id,
            information=problem.information, operator_family="VARIANCE_F_LOGCOSH_H_REAL",
            h_target=problem.profile.h.target,
            uncertainty_scope="PER_TRUE_MODEL_ENVELOPE_NOT_RECTANGULAR_EQUALITY",
            scope="DECLARED_FROZEN_FULL_OBSERVABLE_HISTORY_ONLY",
            baseline=journal["baseline"], candidate=journal["candidate"],
            selected_policy=journal["selected_policy"], local_margin=journal["local_margin"],
            gain_lower=journal["gain_lower"], initial_gain_lower=wire(gains[problem.root]),
            setup_assessment=assessment, actual_generator_admitted=False,
            actual_R381_full_operator_admitted=False, global_optimum_claimed=False,
            original_80step_float_H_admitted=False, machine_FP_or_score_bridge_established=False,
            unmodeled_selector_cost_supported=False)
        journal.update(result=result, status="COMPLETE",
                       current_history=None, calls_returned=1)
        return result
    except BaseException as error:
        try:
            journal.update(first_error=dict(type=type(error).__name__, message=str(error)),
                           status="FAILED")
        except BaseException as retention_error:
            try:
                error.add_note("nonlinear history prefix also failed: " +
                               type(retention_error).__name__)
            except BaseException:
                pass
        raise
