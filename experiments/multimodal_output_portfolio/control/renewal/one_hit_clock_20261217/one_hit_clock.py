"""One scalar first-hit-or-clock segment for a fixed held mode.

This is a NumPy/F64 reference, not native active40 dynamics or an exact-real
sampler. Entry policy/action costs must already have been paid by the caller.
No RNG, decoder, policy, autograd, mode switching, or resource quantizer runs.
"""

from fractions import Fraction
import math
import sys

from ..initial_gap_20261217.initial_gap_kernel import sample_from_base


BRIDGE_BLOB = "607ec103d97a4abb6fa4805a658b5abbfb5fc996"
BRIDGE_SHA256 = "09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac"
MAX_BISECTIONS = 64
CDF_RESIDUAL_LIMIT = 2.0**-40
FRACTION_INPUT_BITS = 256
FRACTION_WORK_BITS = 4096


def _number(name, value, lower=None, upper=None):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError(name + " must be a finite Python F64 float")
    if ((lower is not None and value < lower)
            or (upper is not None and value > upper)):
        raise ValueError(name + " outside the admitted compact profile")
    return value


def _fraction(name, value, nonnegative=False):
    if type(value) is not Fraction:
        raise ValueError(name + " must be an exact Fraction")
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    if bits > FRACTION_INPUT_BITS:
        raise ValueError(name + " input bit cap exceeded")
    if nonnegative and value < 0:
        raise ValueError(name + " must be nonnegative")
    return value


def _work(value):
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    if bits > FRACTION_WORK_BITS:
        raise ArithmeticError("resource/utility work bit cap exceeded")
    return value


def _physical(initial_gap, mu, sigma):
    return (
        _number("initial_gap", initial_gap, 1.0 / 16, 2.0),
        _number("mu", mu, -1.0, 1.0),
        _number("sigma", sigma, 0.5, 2.0),
    )


def _cdf(time, gap, mu, sigma):
    if time == 0.0:
        return 0.0
    denominator = math.sqrt(2.0) * sigma * math.sqrt(time)
    left = 0.5 * math.erfc((gap - mu * time) / denominator)
    right = (
        math.exp(2.0 * mu * gap / (sigma * sigma))
        * 0.5 * math.erfc((gap + mu * time) / denominator)
    )
    value = math.fsum((left, right))
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ArithmeticError("computed reflection CDF outside [0,1]")
    return value


def first_hit_cdf(time, initial_gap, mu, sigma):
    """Numerical reflection CDF; no libm error enclosure is asserted."""
    gap, mu, sigma = _physical(initial_gap, mu, sigma)
    time = _number("time", time, 0.0, 2.0)
    return _cdf(time, gap, mu, sigma)


def truncated_hit_time(initial_gap, mu, sigma, clock, time_uniform):
    """Invert the computed CDF conditionally on a hit by this clock.

    Uniform zero, underflowed targets, failed monotonic checks or failed
    residual checks reject the entire call. Never clip, resample or drop it.
    Uniform one is a boundary witness, not a positive-probability atom.
    The returned bracket brackets computed CDF evaluations, not the exact CDF.
    """
    gap, mu, sigma = _physical(initial_gap, mu, sigma)
    clock = _number("clock", clock, 0.0, 2.0)
    if clock == 0.0:
        raise ValueError("clock must be strictly positive")
    uniform = _number("time_uniform", time_uniform, 0.0, 1.0)
    if uniform == 0.0:
        raise ValueError("time_uniform must lie in (0,1]")
    total = _cdf(clock, gap, mu, sigma)
    target = uniform * total
    if (total < sys.float_info.min or not math.isfinite(target)
            or target < sys.float_info.min):
        raise ArithmeticError("conditional CDF target is zero/subnormal")
    if uniform < 1.0 and target >= total:
        raise ArithmeticError("interior uniform rounded to the clock CDF")
    low, high, f_low, f_high = 0.0, clock, 0.0, total
    iterations = 0
    evaluations = 1
    stopped = "iteration_cap"
    if uniform == 1.0:
        low, f_low = clock, total
        stopped = "uniform_one_boundary"
    else:
        for _ in range(MAX_BISECTIONS):
            if (low > 0.0 and low < clock
                    and 0.0 <= (target - f_low) / total <= CDF_RESIDUAL_LIMIT
                    and high - low <= 16.0 * math.ulp(clock)):
                stopped = "existing_criteria_met"
                break
            middle = low + (high - low) / 2.0
            if middle == low or middle == high:
                stopped = "adjacent_floats"
                break
            f_middle = _cdf(middle, gap, mu, sigma)
            evaluations += 1
            iterations += 1
            if not f_low <= f_middle <= f_high:
                raise ArithmeticError("computed CDF lost bracket monotonicity")
            if f_middle < target:
                low, f_low = middle, f_middle
            else:
                high, f_high = middle, f_middle
    width = high - low
    residual = (target - f_low) / total
    if (low <= 0.0 or (uniform < 1.0 and low >= clock)
            or not 0.0 <= residual <= CDF_RESIDUAL_LIMIT
            or width > 16.0 * math.ulp(clock)):
        raise ArithmeticError("quantile refinement did not meet numeric criteria")
    return {
        "time": low,
        "computed_cdf_clock": total,
        "computed_target": target,
        "computed_cdf_at_time": f_low,
        "computed_bracket": [low, high],
        "computed_bracket_cdf": [f_low, f_high],
        "computed_bracket_width": width,
        "conditional_cdf_residual": residual,
        "iterations": iterations,
        "cdf_evaluations": evaluations,
        "stop_rule": stopped,
        "true_quantile_enclosure_verified": False,
        "libm_error_bound": None,
    }


def one_hit_or_clock(
    *, initial_gap, mu, sigma, barrier, hold, remaining_time,
    normal, bridge_exponential, time_uniform,
    available_resource, emission_reserve,
    running_resource_rate, hit_resource,
    running_utility_rate, hit_utility,
):
    """Return joint duration, event, post-state and exact represented-time ledger.

    available_resource is AFTER entry policy/action charges and still includes
    emission_reserve. The selected action must afford the worst-case running
    and hit charge. Infeasibility rejects this action; it does not prove every
    other action infeasible. Rates and fees are declared accounting units.
    """
    gap, mu, sigma = _physical(initial_gap, mu, sigma)
    barrier = _number("barrier", barrier, 0.25, 2.0)
    hold = _number("hold", hold, 1.0 / 16, 2.0)
    remaining_time = _number("remaining_time", remaining_time, 0.0, 16.0)
    if remaining_time == 0.0:
        raise ValueError("remaining_time must be strictly positive")
    normal = _number("normal", normal)
    exponential = _number("bridge_exponential", bridge_exponential)
    uniform = _number("time_uniform", time_uniform, 0.0, 1.0)
    if exponential <= 0.0 or uniform == 0.0:
        raise ValueError("positive exponential and uniform in (0,1] required")
    available = _fraction("available_resource", available_resource, True)
    reserve = _fraction("emission_reserve", emission_reserve, True)
    resource_rate = _fraction("running_resource_rate", running_resource_rate, True)
    event_cost = _fraction("hit_resource", hit_resource, True)
    utility_rate = _fraction("running_utility_rate", running_utility_rate)
    event_utility = _fraction("hit_utility", hit_utility)
    clock = min(hold, remaining_time)
    clock_q = Fraction.from_float(clock)
    admission_cost = _work(resource_rate * clock_q + event_cost)
    if available < reserve or available - reserve < admission_cost:
        raise ValueError("selected segment cannot preserve emission reserve")

    bridge = sample_from_base(
        normal, exponential, gap, mu, sigma, barrier, clock
    )
    hit = int(bridge["count"]) > 0
    quantile = None
    elapsed = clock
    if hit:
        quantile = truncated_hit_time(gap, mu, sigma, clock, uniform)
        elapsed = quantile["time"]
    terminal = elapsed == remaining_time
    reset = hit and not terminal
    # A u=1 tie at the final horizon is terminal-first. An ordinary clock tie
    # is hit-first. Both ties have probability zero under continuous inputs.
    if reset:
        post_gap, post_voltage, state_kind = barrier, 0.0, "reset"
    elif hit:
        post_gap, post_voltage, state_kind = 0.0, barrier, "terminal_boundary"
    else:
        post_gap = float(bridge["gap"])
        post_voltage = float(bridge["voltage"])
        state_kind = "survival"
    elapsed_q = Fraction.from_float(elapsed)
    remaining_q = _work(Fraction.from_float(remaining_time) - elapsed_q)
    spent = _work(resource_rate * elapsed_q + (event_cost if reset else 0))
    after = _work(available - spent)
    utility = _work(utility_rate * elapsed_q + (event_utility if reset else 0))
    if after < reserve:
        raise ArithmeticError("internal emission-reserve invariant failed")
    return {
        "schema": "hepta.scalar_one_hit_clock.v1",
        "reason": "terminal" if terminal else ("hit" if reset else "clock"),
        "elapsed": elapsed,
        "elapsed_fraction": str(elapsed_q),
        "effective_clock": clock,
        "remaining_time": float(remaining_q),
        "remaining_time_fraction": str(remaining_q),
        "hit_by_clock": hit,
        "reset_applied": reset,
        "terminal": terminal,
        "post_gap": post_gap,
        "post_voltage": post_voltage,
        "state_kind": state_kind,
        "resource": {
            "available_before": str(available),
            "emission_reserve": str(reserve),
            "worst_case_segment": str(admission_cost),
            "segment_spent": str(spent),
            "available_after": str(after),
            "free_after": str(_work(after - reserve)),
            "entry_charged_here": "0",
            "emission_charged_here": "0",
        },
        "utility": {
            "running": str(_work(utility_rate * elapsed_q)),
            "hit": str(event_utility if reset else Fraction(0)),
            "segment_increment": str(utility),
            "entry_or_emission_included": False,
        },
        "numeric": {
            "quantile": quantile,
            "bridge_calls": 1,
            "bridge_blob": BRIDGE_BLOB,
            "bridge_sha256": BRIDGE_SHA256,
            "source_identity_verified_here": False,
            "exact_real_sampling_claimed": False,
            "true_time_cost_enclosure_verified": False,
            "future_bridge_outputs_discarded": True,
        },
    }
