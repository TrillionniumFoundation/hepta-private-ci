"""Finite frozen-history variance-F kernel with the affine-H subclass only."""
from variance_history_types import (
    Arithmetic, Band, ONE, ZERO, event_payoff, extremum, intersect,
    require, square, wire,
)
from variance_history_admission import admit


def backup(problem, key, action, continuation, arithmetic, journal, phase):
    node, profile = problem.histories[key], problem.profile
    row = {"history": key, "action": action.label, "phase": phase,
           "status": "STARTED", "lp": []}
    journal["backups"].append(row)
    if action.stop is not None:
        row.update({"operator": "DIRECT_STOP", "result": wire(action.stop),
                    "status": "COMPLETE"})
        return action.stop
    payoffs = [event_payoff(o, continuation[o.child], arithmetic)
               for o in action.outcomes]
    probabilities = [o.probability for o in action.outcomes]
    row["payoffs"] = wire(payoffs)
    mean = Band(
        extremum(probabilities, [x.lo for x in payoffs], False,
                 arithmetic, row["lp"], "mean.lower"),
        extremum(probabilities, [x.hi for x in payoffs], True,
                 arithmetic, row["lp"], "mean.upper"))
    row["mean"] = wire(mean)
    if profile.beta == ZERO or len(payoffs) == 1:
        value = mean
        row["risk_reason"] = "BETA_ZERO" if profile.beta == ZERO else "ONE_ATOM"
        row["variance"] = None if profile.beta == ZERO else wire(Band(ZERO, ZERO))
    else:
        squares = [square(x, arithmetic) for x in payoffs]
        second = Band(
            extremum(probabilities, [x.lo for x in squares], False,
                     arithmetic, row["lp"], "second.lower"),
            extremum(probabilities, [x.hi for x in squares], True,
                     arithmetic, row["lp"], "second.upper"))
        mean_square = square(mean, arithmetic)
        span = arithmetic.sub(profile.payoff.hi, profile.payoff.lo)
        variance = Band(
            max(ZERO, arithmetic.sub(second.lo, mean_square.hi)),
            min(arithmetic.div(arithmetic.mul(span, span), arithmetic.q(4 * ONE)),
                arithmetic.sub(second.hi, mean_square.lo)))
        require(ZERO <= variance.lo <= variance.hi, "variance enclosure inconsistent")
        row.update({"second_moment": wire(second), "mean_square": wire(mean_square),
                    "variance": wire(variance)})
        low_arg = arithmetic.add(ONE, arithmetic.div(variance.lo, profile.delta))
        high_arg = arithmetic.add(ONE, arithmetic.div(variance.hi, profile.delta))
        lower_root = (Band(ONE, ONE) if variance.lo == ZERO else
                      arithmetic.root(low_arg, profile.sqrt_bits, phase + ".lower"))
        upper_root = (lower_root if high_arg == low_arg else
                      arithmetic.root(high_arg, profile.sqrt_bits, phase + ".upper"))
        beta_delta = arithmetic.mul(profile.beta, profile.delta)
        value = Band(
            arithmetic.sub(mean.lo, arithmetic.mul(
                beta_delta, arithmetic.sub(upper_root.hi, ONE))),
            arithmetic.sub(mean.hi, arithmetic.mul(
                beta_delta, arithmetic.sub(lower_root.lo, ONE))))
        row["square_root_enclosure"] = wire(Band(lower_root.lo, upper_root.hi))
    value = intersect(value, Band(min(x.lo for x in payoffs),
                                  max(x.hi for x in payoffs)))
    row["F_enclosure"] = wire(value)
    image = Band(
        arithmetic.div(arithmetic.add(value.lo, arithmetic.mul(
            profile.delta, action.rate.lo)), profile.slope),
        arithmetic.div(arithmetic.add(value.hi, arithmetic.mul(
            profile.delta, action.rate.hi)), profile.slope))
    image = intersect(image, node.domain)
    row.update({"operator": "VARIANCE_F_THEN_AFFINE_H_INVERSE",
                "result": wire(image), "status": "COMPLETE"})
    return image


def setup_assessment(problem, baseline, candidate, gain, arithmetic):
    root = problem.root
    if problem.setup is None:
        return {"applied": False, "net_gain_lower": wire(gain[root]),
                "net_gain_upper": wire(arithmetic.sub(candidate[root].hi,
                                                       baseline[root].lo)),
                "conditional_positive": gain[root] > ZERO}
    setup, slope = problem.setup, problem.profile.slope
    common, extra = setup.common_cost, setup.incremental_candidate_cost
    old = Band(arithmetic.div(arithmetic.sub(baseline[root].lo, common.hi), slope),
               arithmetic.div(arithmetic.sub(baseline[root].hi, common.lo), slope))
    new = Band(arithmetic.div(arithmetic.sub(arithmetic.sub(
                   candidate[root].lo, common.hi), extra.hi), slope),
               arithmetic.div(arithmetic.sub(arithmetic.sub(
                   candidate[root].hi, common.lo), extra.lo), slope))
    lower = arithmetic.div(arithmetic.sub(gain[root], extra.hi), slope)
    upper = arithmetic.div(arithmetic.sub(arithmetic.sub(
                candidate[root].hi, baseline[root].lo), extra.lo), slope)
    return {"applied": True, "stage": setup.stage,
            "common_cost": wire(common), "incremental_candidate_cost": wire(extra),
            "baseline_value": wire(old), "candidate_value": wire(new),
            "net_gain_lower": wire(lower), "net_gain_upper": wire(upper),
            "conditional_positive": lower > ZERO,
            "proved_worse_with_declared_extra_fee": upper < ZERO,
            "actual_fallback_cost_is_not_waived": True,
            "common_invoice_cancellation_is_an_external_same_model_assumption": True}


def analyze(problem, journal):
    require(type(journal) is dict and not journal, "fresh caller-owned journal required")
    journal.update({"schema": "hepta.variance-history.affine-H.v1",
                    "status": "STARTED", "calls_entered": 1, "calls_returned": 0,
                    "first_error": None, "current_history": None,
                    "roots": [], "backups": [], "gain_rows": [],
                    "baseline": {}, "candidate": {}, "selected_policy": {},
                    "local_margin": {}, "gain_lower": {},
                    "checked_operations": 0, "maximum_integer_bits": 0,
                    "isqrt_started": 0, "isqrt_returned": 0})
    arithmetic = Arithmetic(journal)
    try:
        order, span = admit(problem, arithmetic, journal)
        baseline, candidate, selected, margins, gains = {}, {}, {}, {}, {}
        for key in order:
            journal["current_history"] = key
            node = problem.histories[key]
            if node.terminal is not None:
                baseline[key] = node.terminal
                selected[key], margins[key] = None, ZERO
            else:
                values = {action.label: backup(problem, key, action, baseline,
                          arithmetic, journal, "BASELINE_CONTINUATION")
                          for action in node.actions}
                baseline[key] = values[node.baseline]
                chosen, margin = node.baseline, ZERO
                for action in node.actions:
                    delta = arithmetic.sub(values[action.label].lo, baseline[key].hi)
                    if action.label != node.baseline and delta > margin:
                        chosen, margin = action.label, delta
                selected[key], margins[key] = chosen, margin
            journal["baseline"][key] = wire(baseline[key])
            journal["selected_policy"][key] = selected[key]
            journal["local_margin"][key] = wire(margins[key])
        factor = arithmetic.div(arithmetic.sub(ONE, arithmetic.mul(
                    problem.profile.beta, span)), problem.profile.slope)
        journal["nonlinear_gain_factor"] = wire(factor)
        for key in order:
            journal["current_history"] = key
            node = problem.histories[key]
            row = {"history": key, "status": "STARTED", "lp": []}
            journal["gain_rows"].append(row)
            if node.terminal is not None:
                candidate[key], gains[key] = node.terminal, ZERO
                row["kind"] = "TERMINAL"
            else:
                action = next(a for a in node.actions if a.label == selected[key])
                candidate[key] = backup(problem, key, action, candidate,
                                        arithmetic, journal, "SELECTED_POLICY")
                continuation = ZERO
                if action.stop is None:
                    coefficients = [arithmetic.mul(o.discount.lo, gains[o.child])
                                    for o in action.outcomes]
                    continuation = extremum(
                        [o.probability for o in action.outcomes], coefficients, False,
                        arithmetic, row["lp"], "nonnegative-child-gain")
                    row["child_gain_coefficients"] = wire(coefficients)
                gains[key] = arithmetic.add(margins[key],
                                             arithmetic.mul(factor, continuation))
                row.update({"kind": "STOP" if action.stop is not None else "CONTINUE",
                            "selected_action": selected[key],
                            "local_margin": wire(margins[key]),
                            "continuation_minimum": wire(continuation)})
            require(gains[key] >= ZERO, "negative certified gain")
            require(gains[key] <= arithmetic.sub(candidate[key].hi, baseline[key].lo),
                    "gain and value enclosures inconsistent")
            journal["candidate"][key] = wire(candidate[key])
            journal["gain_lower"][key] = wire(gains[key])
            row.update({"candidate_value": wire(candidate[key]),
                        "gain_lower": wire(gains[key]), "status": "COMPLETE"})
        assessment = setup_assessment(problem, baseline, candidate, gains, arithmetic)
        result = {
            "objective_id": problem.objective_id, "epoch_id": problem.epoch_id,
            "clock_id": problem.clock_id, "tariff_id": problem.tariff_id,
            "information": problem.information,
            "operator_family": "VARIANCE_F_DELTA_AFFINE_H_SUBCLASS",
            "actual_R381_nonlinear_H_supported": False,
            "uncertainty_scope": "PER_TRUE_MODEL_ENVELOPE_NOT_RECTANGULAR_EQUALITY",
            "scope": "DECLARED_FROZEN_FULL_OBSERVABLE_HISTORY_ONLY",
            "baseline": journal["baseline"], "candidate": journal["candidate"],
            "selected_policy": journal["selected_policy"],
            "local_margin": journal["local_margin"],
            "gain_lower": journal["gain_lower"],
            "nonlinear_gain_factor": wire(factor),
            "initial_gain_lower": wire(gains[problem.root]),
            "setup_assessment": assessment,
            "actual_generator_admitted": False,
            "global_optimum_claimed": False,
            "machine_FP_or_score_bridge_established": False,
            "unmodeled_selector_cost_supported": False,
        }
        journal.update({"result": result, "status": "COMPLETE",
                        "current_history": None, "calls_returned": 1})
        return result
    except BaseException as error:
        journal["first_error"] = {"class": type(error).__name__, "message": str(error)}
        journal["status"] = "FAILED"
        raise
