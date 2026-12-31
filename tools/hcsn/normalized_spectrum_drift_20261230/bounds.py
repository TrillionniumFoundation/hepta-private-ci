"""Real-formula evaluations for a positive normalized lowpass memory.

These ordinary binary64 evaluations are diagnostics, not outward-rounded
numerical bounds. The accompanying proof states the exact real inequalities.
"""

import math

MAX_MODES = 4096


def _positive_rate(value):
    if isinstance(value, bool):
        raise ValueError("a positive finite rate is required")
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("a positive finite rate is required")
    return value


def _duration(value):
    if isinstance(value, bool):
        raise ValueError("a nonnegative finite duration is required")
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError("a nonnegative finite duration is required")
    return value


def decay_gap(old_rate, new_rate, duration):
    """Absolute difference between two decay coefficients at a finite time."""
    a, b = sorted((_positive_rate(old_rate), _positive_rate(new_rate)))
    time = _duration(duration)
    if a == b or time == 0:
        return 0.0
    return math.exp(-a * time) * -math.expm1(-(b - a) * time)


def common_input_drift(old_rate, new_rate, duration=None, *, initial=None):
    """Supremum over common [0,1] input histories and a common initial value.

    The finite-time value is sharp for continuous piecewise-constant input with
    an event at the density crossing. An arbitrary fixed event grid is a subset.
    initial=None permits any common initial value in [0,1]. A supplied initial
    value fixes that value in both processes. duration=None gives the uniform
    all-time bound; a fixed initial value does not reduce that supremum.
    """
    a, b = sorted((_positive_rate(old_rate), _positive_rate(new_rate)))
    if initial is not None:
        if isinstance(initial, bool):
            raise ValueError("initial state must be in [0,1]")
        initial = float(initial)
        if not math.isfinite(initial) or not 0 <= initial <= 1:
            raise ValueError("initial state must be in [0,1]")
    time = None if duration is None else _duration(duration)
    if a == b or time == 0:
        return 0.0
    relative = (b - a) / a
    log_ratio = math.log1p(relative) if math.isfinite(relative) else math.log(b) - math.log(a)
    if log_ratio < 700:
        scaled_peak = log_ratio / math.expm1(log_ratio)
    else:
        scaled_peak = log_ratio * math.exp(-log_ratio) / -math.expm1(-log_ratio)
    if time is not None and a * time < scaled_peak:
        result = decay_gap(a, b, time)
    else:
        result = math.exp(-scaled_peak) * -math.expm1(-log_ratio)
    if time is not None and initial is not None:
        result -= min(initial, 1 - initial) * decay_gap(a, b, time)
    return result


def weight_drift(old_weights, new_weights):
    """Exact real box supremum for two same-coordinate linear readouts."""
    old, new = tuple(map(float, old_weights)), tuple(map(float, new_weights))
    if not old or len(old) != len(new) or len(old) > MAX_MODES:
        raise ValueError("equal bounded nonempty mode sets are required")
    if any(not math.isfinite(x) or x <= 0 for x in (*old, *new)):
        raise ValueError("positive finite readout weights are required")
    if any(abs(math.fsum(x) - 1) > 1e-12 for x in (old, new)):
        raise ValueError("normalized readout weights are required")
    delta = tuple(b - a for a, b in zip(old, new))
    return max(math.fsum(max(x, 0) for x in delta),
               math.fsum(max(-x, 0) for x in delta))


def bank_drift(old_rates, new_rates, old_weights, new_weights, duration=None, *, initial=None):
    """Same ordered modes and common input; all coordinates have this initial.

    initial=None also allows different initial values between modes, provided
    each old/new mode pair starts from the same value. It never relabels a State.
    """
    old, new = tuple(old_rates), tuple(new_rates)
    before, after = tuple(old_weights), tuple(new_weights)
    if not old or len(old) > MAX_MODES or not (len(old) == len(new) == len(before) == len(after)):
        raise ValueError("the same bounded ordered mode set is required")
    mixing = weight_drift(before, after)
    modes = tuple(common_input_drift(a, b, duration, initial=initial) for a, b in zip(old, new))
    spectrum = min(math.fsum(float(w) * g for w, g in zip(before, modes)),
                   math.fsum(float(w) * g for w, g in zip(after, modes)))
    return {"mode_drift": list(modes), "weight_drift": mixing,
            "spectrum_drift": spectrum,
            "readout_drift": min(max(math.fsum(before), math.fsum(after)), mixing + spectrum)}
