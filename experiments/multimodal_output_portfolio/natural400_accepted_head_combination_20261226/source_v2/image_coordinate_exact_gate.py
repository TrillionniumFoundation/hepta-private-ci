"""Directed dyadic exponential bounds and empirical CE gate. Draft, unexecuted.

No exp/log/F64 operation is used. Exact arguments must come from the actual
hard Fraction quality/fee returns, never a rounded exp argument.
Caller supplies a deadline gate and durable prefix-retainer.
"""
from fractions import Fraction as Q
import sys

PRECISION = 128
SCALE = 1 << PRECISION
TERMS = 32
INPUT_BITS = 256
INTEGER_BITS = 512

def _fraction(value):
    if type(value) is not Q or max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > INPUT_BITS:
        raise ValueError("Exact Fraction with bounded original numerator and denominator")
    return value

def exp_enclosure(x, *, check, retain):
    _fraction(x)
    if not -4 <= x <= 4 or not callable(check) or not callable(retain):
        raise ValueError("Exact x in[-4,4] and two explicit callbacks")
    divisions, stages = [], []
    attempted = 0
    primary = traceback = answer = None
    def divide(numerator, denominator, upward, label):
        nonlocal attempted
        check()
        if (type(numerator) is not int or type(denominator) is not int
                or numerator < 0 or denominator <= 0
                or max(numerator.bit_length(), denominator.bit_length()) > INTEGER_BITS):
            raise ValueError("Bounded nonnegative directed integer division")
        attempted += 1
        quotient, remainder = divmod(numerator, denominator)
        returned = quotient + int(upward and remainder != 0)
        divisions.append({"label": label, "numerator": numerator, "denominator": denominator,
                          "upward": upward, "quotient": quotient, "remainder": remainder,
                          "returned": returned})
        return returned
    try:
        check()
        n, d = abs(x.numerator), x.denominator
        scaled = n * SCALE
        xl = divide(scaled, d, False, "argument_lower")
        xu = divide(scaled, d, True, "argument_upper")
        if not 0 <= xl <= xu <= 4*SCALE:
            raise AssertionError("Original exact argument range")
        tl = tu = lower = upper = SCALE
        for k in range(1, TERMS+1):
            tl = divide(tl*xl, SCALE*k, False, "term_lower_%02d" % k)
            tu = divide(tu*xu, SCALE*k, True, "term_upper_%02d" % k)
            lower += tl; upper += tu
            stages.append({"k": k, "term_lower": tl, "term_upper": tu,
                           "sum_lower": lower, "sum_upper": upper})
        term33 = divide(tu*xu, SCALE*(TERMS+1), True, "remainder_first_term_upper")
        tail = divide(term33*(TERMS+2)*SCALE, (TERMS+2)*SCALE-xu,
                      True, "complete_positive_tail_upper")
        upper += tail
        positive = (lower, upper)
        if x < 0:
            lower, upper = (divide(SCALE*SCALE, upper, False, "reciprocal_lower"),
                            divide(SCALE*SCALE, lower, True, "reciprocal_upper"))
        if not 0 < lower <= upper:
            raise AssertionError("Positive outward enclosure")
        answer = {"schema": "natural400.exp-dyadic.draft.v1", "x": x,
                  "precision": PRECISION, "terms": TERMS, "denominator": SCALE,
                  "lower_numerator": lower, "upper_numerator": upper,
                  "lower": Q(lower, SCALE), "upper": Q(upper, SCALE),
                  "positive_interval_before_reciprocal": positive,
                  "positive_tail_upper_numerator": tail,
                  "series_steps": len(stages), "directed_divisions_attempted": attempted,
                  "directed_divisions_returned": len(divisions),
                  "math_exp_calls": 0, "math_log_calls": 0, "floating_operations": 0}
    except BaseException as error:
        primary, traceback = error, sys.exc_info()[2]
    finally:
        prefix = {"operation": "dyadic_exp", "x": x, "answer": answer,
                  "divisions_attempted": attempted, "divisions_returned": len(divisions),
                  "divisions": tuple(divisions), "stages": tuple(stages),
                  "primary_error": None if primary is None else
                      {"type": type(primary).__name__, "message": str(primary)}}
        try:
            retain(prefix)
        except BaseException as error:
            if primary is None:
                primary, traceback = error, sys.exc_info()[2]
            else:
                try: print("Enclosure prefix retention failed: "+repr(error), file=sys.stderr, flush=True)
                except BaseException: pass
    if primary is not None:
        raise primary.with_traceback(traceback)
    return answer

def certify_actual_net_rewards(old_net, new_net, historical_net, baseline, delta, *, check, retain):
    """Conservative real empirical CE check on actual hard Fraction returns.

    Caller must separately pass the complete hard/owner/F64 acceptance gate.
    Overlapping enclosures mean not certified, never mathematically worse.
    """
    if any(type(v) is not tuple or len(v) != 8 for v in (old_net, new_net, historical_net)):
        raise ValueError("Complete current, candidate and original historical eight-row reward vectors")
    for value in (*old_net, *new_net, *historical_net, baseline, delta):
        _fraction(value)
    if (any(not -1 <= r <= 1 for r in (*old_net, *new_net, *historical_net))
            or not -1 <= baseline <= 1 or not 0 < delta <= 1):
        raise ValueError("Frozen reward, baseline and positive improvement range")
    completed = []
    requested = 0
    active = primary = traceback = result = None
    def bound(label, value):
        nonlocal active, requested
        check(); active = {"label": label, "exact_x": value}; requested += 1
        answer = exp_enclosure(value, check=check,
            retain=lambda prefix: retain({"label": label, "prefix": prefix}))
        completed.append({"label": label, "answer": answer})
        active = None
        return answer
    try:
        old = tuple(bound("old_%d" % i, -4*r) for i, r in enumerate(old_net))
        new = tuple(bound("candidate_%d" % i, -4*r) for i, r in enumerate(new_net))
        historical = tuple(bound("historical_%d" % i, -4*r) for i, r in enumerate(historical_net))
        floor = bound("fixed_baseline_word", -4*baseline)
        improvement = bound("required_improvement", 4*delta)
        old_lower = sum(v["lower_numerator"] for v in old)
        new_upper = sum(v["upper_numerator"] for v in new)
        # Common factors8 and SCALE cancel exactly; no logarithm is needed.
        improve = new_upper * improvement["upper_numerator"] <= old_lower * SCALE
        feasible = new_upper <= 8 * floor["lower_numerator"]
        historical_lower = sum(v["lower_numerator"] for v in historical)
        historical_feasible = new_upper <= historical_lower
        result = {"schema": "natural400.coordinate-real-CE-gate.draft.v1",
                  "certified": improve and feasible and historical_feasible,
                  "true_CE_at_least_original_historical_real_CE": historical_feasible,
                  "true_CE_improves_by_at_least_delta": improve,
                  "true_CE_at_least_fixed_word_baseline": feasible,
                  "delta": delta, "baseline_exact_word_value": baseline,
                  "old_moment_lower": Q(old_lower, 8*SCALE),
                  "historical_moment_lower": Q(historical_lower, 8*SCALE),
                  "new_moment_upper": Q(new_upper, 8*SCALE),
                  "e_to_4delta_upper": improvement["upper"],
                  "e_to_minus4baseline_lower": floor["lower"],
                  "enclosures_requested": requested, "enclosures_returned": len(completed),
                  "series_steps_returned": sum(r["answer"]["series_steps"] for r in completed),
                  "directed_divisions_returned": sum(r["answer"]["directed_divisions_returned"]
                                                     for r in completed),
                  "math_exp_calls": 0, "math_log_calls": 0,
                  "reported_F64_and_owner_gate_still_required": True,
                  "inconclusive_means_keep_incumbent_not_candidate_worse": True,
                  "exact_input_authentication_is_the_callers_responsibility": True}
    except BaseException as error:
        primary, traceback = error, sys.exc_info()[2]
    finally:
        try:
            retain({"operation": "complete_or_partial_real_CE_gate", "requested": requested,
                    "completed": tuple(completed), "active_request": active, "result": result,
                    "primary_error": None if primary is None else
                        {"type": type(primary).__name__, "message": str(primary)}})
        except BaseException as error:
            if primary is None:
                primary, traceback = error, sys.exc_info()[2]
            else:
                try: print("CE gate prefix retention failed: "+repr(error), file=sys.stderr, flush=True)
                except BaseException: pass
    if primary is not None:
        raise primary.with_traceback(traceback)
    return result
