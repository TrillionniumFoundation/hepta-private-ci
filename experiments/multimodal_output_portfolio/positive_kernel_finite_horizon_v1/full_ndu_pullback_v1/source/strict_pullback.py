"""Composable interval forward/VJP for negative-risk C0 and raw/normal CE.

No scientific function has been executed in this source-only delivery.
Each transcendental/full primitive return is sent to retain before checks.
The retention callback is a caller obligation, not an fsync implementation.
"""
from fractions import Fraction as F
from dependencies import action_ce_intervals as strict
from dependencies import strict_c0 as original_c0
from rational_intervals import (Interval, rational, box, interval, add, sub, neg,
    mul, div, square, cube, reciprocal, intersect, total, exact_tuple)


def _call(retain, label, function, *args, **kwargs):
    retain(label + ".request", {"args": args, "kwargs": kwargs})
    try:
        result = function(*args, **kwargs)
    except BaseException as error:
        retain(label + ".failure", {"type": type(error).__name__, "message": str(error)})
        raise
    retain(label + ".return", result)
    return result


def _tanh(z, retain, label):
    z = box(z)
    if max(abs(2*z.lo), abs(2*z.hi)) > 64:
        raise ValueError("Pinned strict exp domain")
    low = _call(retain, label + ".exp_low", strict.exp_point, 2*z.lo)
    high = low if z.lo == z.hi else _call(retain, label + ".exp_high", strict.exp_point, 2*z.hi)
    return interval((low.lo-1)/(low.lo+1), (high.hi-1)/(high.hi+1))


def c0_forward(weights, increments, children, coefficients, comparison_box, *, retain):
    """A point forward or monotone extension to two child-value intervals.

    Weights/increments/coefficients remain exact points. For interval children,
    the two ordered corners bound the root; Z uses its *cross* corners.
    No assumption that the two normalized weights have total raw mass one.
    """
    weights = exact_tuple(weights, 2, "weights")
    increments = exact_tuple(increments, 2, "increments")
    coefficients = exact_tuple(coefficients, 3, "coefficients")
    comparison_box = exact_tuple(comparison_box, 2, "comparison box")
    if type(children) is not tuple or len(children) != 2:
        raise ValueError("Two child intervals")
    children = tuple(box(v) for v in children)
    wm, wp = weights; xm, xp = increments; rho, kappa, amplitude = coefficients
    lo, hi = comparison_box
    if not (wm > 0 and wp > 0 and xm < xp and lo <= 0 <= hi and lo < hi
            and rho >= 0 and kappa >= 0 and amplitude >= 0
            and all(lo <= v.lo <= v.hi <= hi for v in children)):
        raise ValueError("Positive law and fixed C0 domain")
    raw_total = wm + wp; q, p = wm/raw_total, wp/raw_total; d = xp-xm
    margin = min(q, p)*d*d - 2*amplitude*(hi-lo)
    if margin <= 0:
        raise ValueError("Common-box positive child derivatives required")

    def point_forward(vals, label):
        request = dict(weights=weights, increments=increments, children=vals,
                       coefficients=coefficients, box=comparison_box)
        def exponential(x):
            return _call(retain, label + ".exp", strict.exp_point, x)
        retain(label + ".request", request)
        try:
            result = original_c0.forward(request, exp=exponential,
                emit=lambda name, value: retain(label + "." + name, value))
        except BaseException as error:
            retain(label + ".failure", {"type": type(error).__name__, "message": str(error)})
            raise
        retain(label + ".complete_api_return", result)
        return result

    lower = point_forward(tuple(v.lo for v in children), "C0.lower")
    points = all(v.lo == v.hi for v in children)
    upper = lower if points else point_forward(tuple(v.hi for v in children), "C0.upper")
    root = interval(lower["root_interval"][0], upper["root_interval"][1])
    z = div(sub(children[1], children[0]), F(d))
    t = (interval(*lower["score"]["tanh_interval"]) if points
         else _tanh(z, retain, "C0.cross_difference"))
    result = {"schema": "ndu.full-pullback.C0-tape.v1", "weights": weights,
        "increments": increments, "children": children, "coefficients": coefficients,
        "comparison_box": comparison_box, "normalized_weights": (q, p),
        "raw_total": raw_total, "d": d, "positive_score_margin": margin,
        "mean": add(mul(q, children[0]), mul(p, children[1])), "z": z,
        "tanh": t, "risk": square(t), "root": root,
        "ordered_corner_returns": (lower, upper),
        "corner_returns_are_same_call": points, "negative_risk_sign": True,
        "mathematical_graph_only": True}
    retain("C0.forward_return", result)
    return result


def c0_pullback(tape, seed, *, retain):
    """All six atom operands and all three coefficients, independent coordinates."""
    if tape.get("schema") != "ndu.full-pullback.C0-tape.v1" or tape["negative_risk_sign"] is not True:
        raise ValueError("Fresh declared negative-risk interval tape")
    seed = box(seed)
    q, p = tape["normalized_weights"]; rho, kappa, amplitude = tape["coefficients"]
    vm, vp = tape["children"]; y, t = tape["root"], tape["tanh"]
    d, raw_total = tape["d"], tape["raw_total"]
    denominator = add(F(1)+rho, mul(3*kappa, square(y)))
    inverse = reciprocal(denominator)
    risk_prime = mul(F(2), mul(t, sub(F(1), square(t))))
    mean_bar = mul(seed, inverse)
    z_bar = neg(mul(mean_bar, mul(amplitude, risk_prime)))
    child_minus = sub(mul(q, mean_bar), div(z_bar, d))
    child_plus = add(mul(p, mean_bar), div(z_bar, d))
    # The unit partial floor is proved by the common-box gate. Signed seeds
    # are not clipped using that fact.
    unit_floor = tape["positive_score_margin"]/(d*d*denominator.hi)
    increments = (mul(z_bar, div(sub(vp, vm), d*d)),
                  neg(mul(z_bar, div(sub(vp, vm), d*d))))
    weights = tuple(mul(mean_bar, div(sub(v, tape["mean"]), raw_total)) for v in (vm, vp))
    result = {"schema": "ndu.full-pullback.C0-bars.v1", "seed": seed,
        "children": (child_minus, child_plus), "raw_weights": weights,
        "increments": increments,
        "coefficients": (neg(mul(mean_bar, y)), neg(mul(mean_bar, cube(y))),
                         neg(mul(mean_bar, tape["risk"]))),
        "mean": mean_bar, "z": z_bar, "denominator": denominator,
        "risk_prime": risk_prime,
        "unit_child_sum_identity_interval": inverse,
        "unit_child_strict_lower_bound": unit_floor,
        "duration_storage": box(F()),
        "fixed_h1_not_a_wall_clock_or_step_size_derivative": True,
        "intervals_enclose_real_VJP_not_F64_return": True}
    retain("C0.pullback_return", result)
    return result


def _probabilities(logs, retain, label):
    """Logs are intervals or None; each finite coordinate remains supported."""
    if type(logs) is not tuple or not 1 <= len(logs) <= 5:
        raise ValueError("One to five fixed supported coordinates")
    active = tuple(i for i, v in enumerate(logs) if v is not None)
    if not active:
        raise ValueError("Empty support")
    logs = tuple(None if v is None else box(v) for v in logs)
    shift = max(logs[i].hi for i in active)
    if shift - min(logs[i].lo for i in active) > 64:
        raise ValueError("Pinned strict exp span")
    exponentials = [box(F()) for _ in logs]
    for i in active:
        low = _call(retain, label + ".exp_low_" + str(i), strict.exp_point, logs[i].lo-shift)
        high = low if logs[i].lo == logs[i].hi else _call(
            retain, label + ".exp_high_" + str(i), strict.exp_point, logs[i].hi-shift)
        exponentials[i] = interval(low.lo, high.hi)
    probability = [box(F()) for _ in logs]
    for i in active:
        e = exponentials[i]
        other_hi = sum((exponentials[j].hi for j in active if j != i), F())
        other_lo = sum((exponentials[j].lo for j in active if j != i), F())
        probability[i] = interval(e.lo/(e.lo+other_hi), e.hi/(e.hi+other_lo))
    lower = _call(retain, label + ".LSE_low", strict.logsumexp_enclosure,
                  tuple(logs[i].lo for i in active))
    upper = lower if all(logs[i].lo == logs[i].hi for i in active) else _call(
        retain, label + ".LSE_high", strict.logsumexp_enclosure, tuple(logs[i].hi for i in active))
    return {"probabilities": tuple(probability), "log_total": interval(lower["result"].lo, upper["result"].hi),
            "shift": shift, "shifted_exp_intervals": tuple(exponentials),
            "LSE_returns": (lower, upper), "active": active}


def ce_forward(values, logs, *, normalized, fee=F(), retain):
    """Eta=4. Raw log mass is preserved unless normalization is explicit.

    Same implementation for action and context nodes; no hidden uniform law.
    Values and logs may enclose outputs of earlier nodes/maps.
    """
    if (type(values) is not tuple or type(logs) is not tuple or len(values) != len(logs)
            or type(normalized) is not bool):
        raise ValueError("Exact CE tuple/support/mode contract")
    values = tuple(box(v) for v in values)
    logs = tuple(None if v is None else box(v) for v in logs)
    prior = _probabilities(logs, retain, "CE.prior")
    terms = tuple(None if ell is None else sub(ell, mul(F(4), v)) for ell, v in zip(logs, values))
    posterior = _probabilities(terms, retain, "CE.posterior")
    raw = mul(F(-1, 4), posterior["log_total"])
    mass_offset = mul(F(1, 4), prior["log_total"])
    value = add(raw, mass_offset) if normalized else raw
    result = {"schema": "ndu.full-pullback.CE-tape.v1", "values": values, "logs": logs,
        "normalized": normalized, "fee": box(fee), "eta": F(4),
        "prior": prior, "posterior": posterior, "raw_value": raw,
        "mass_offset": mass_offset, "value_before_fee": value, "value": sub(value, fee),
        "zero_mass_is_None_not_a_finite_log": True}
    retain("CE.forward_return", result)
    return result


def ce_pullback(tape, seed, *, retain):
    if tape.get("schema") != "ndu.full-pullback.CE-tape.v1" or tape["eta"] != 4:
        raise ValueError("Declared CE tape")
    seed = box(seed)
    pi, alpha = tape["prior"]["probabilities"], tape["posterior"]["probabilities"]
    logbars = tuple(mul(seed, mul(F(1, 4), sub(p, a) if tape["normalized"] else neg(a)))
                    for p, a in zip(pi, alpha))
    result = {"schema": "ndu.full-pullback.CE-bars.v1", "values": tuple(mul(seed, a) for a in alpha),
        "logs": logbars, "outside_fee": neg(seed), "seed": seed,
        "normalized": tape["normalized"], "fixed_support": tape["prior"]["active"]}
    retain("CE.pullback_return", result)
    return result


def weighted_ce_forward(values, raw_weights, *, normalized, fee=F(), retain):
    """Explicit real raw-weight parameterization, distinct from saved log words."""
    if type(raw_weights) is not tuple or len(raw_weights) != len(values):
        raise ValueError("One real raw weight per value")
    weights = exact_tuple(raw_weights, len(raw_weights), "CE raw weights")
    if any(w < 0 for w in weights) or not any(w > 0 for w in weights):
        raise ValueError("Fixed nonempty nonnegative CE support")
    logs = tuple(None if w == 0 else _call(retain, "CE.weight_log_" + str(i),
                 strict.log_point, w) for i, w in enumerate(weights))
    result = {"schema": "ndu.full-pullback.weighted-CE-tape.v1", "raw_weights": weights,
        "ce": ce_forward(values, logs, normalized=normalized, fee=fee, retain=retain),
        "zero_weight_support_variations_allowed": False}
    retain("weighted_CE.forward_return", result)
    return result


def weighted_ce_pullback(tape, seed, *, retain):
    if tape.get("schema") != "ndu.full-pullback.weighted-CE-tape.v1":
        raise ValueError("Real raw-weight CE tape")
    local = ce_pullback(tape["ce"], seed, retain=retain)
    weights = tape["raw_weights"]
    result = dict(local, raw_weights=tuple(box(F()) if w == 0 else div(b, w)
                  for w, b in zip(weights, local["logs"])),
                  zero_weight_bars_are_fixed_support_placeholders=True)
    retain("weighted_CE.pullback_return", result)
    return result


def logsoftmax_pullback(log_bars, probability_proof, temperature, *, retain):
    """Chain exact log-softmax; never substitute unrelated saved F64 p words.

    probability_proof is the prior return from this module for the actual
    temperature-scaled logits. Its underlying real probabilities sum to one.
    Interval endpoints need not individually sum to one.
    """
    temperature = rational(temperature)
    probabilities = probability_proof["probabilities"]
    if (temperature <= 0 or type(log_bars) is not tuple or len(log_bars) != len(probabilities)):
        raise ValueError("Fixed supported softmax chain")
    bars = tuple(box(v) for v in log_bars)
    active = probability_proof["active"]
    if any((bars[i].lo != 0 or bars[i].hi != 0) for i in range(len(bars)) if i not in active):
        raise ValueError("Cotangent on an absent action")
    sum_bar = total(bars[i] for i in active)
    result = tuple(mul(temperature, sub(b, mul(p, sum_bar))) if i in active else box(F())
                   for i, (b, p) in enumerate(zip(bars, probabilities)))
    retain("control.logsoftmax_pullback_return", result)
    return result


def affine_chain(local_bars, jacobian_columns, *, retain):
    """Exact supplied Jacobian columns, including both law and increment edges.

    This does not assert that a caller's Jacobian is the derivative of an
    IEEE graph or of standardized sqrt increments. Bind that map separately.
    """
    if type(local_bars) is not tuple or type(jacobian_columns) is not dict:
        raise TypeError("Explicit input bars and parameter Jacobian columns")
    result = {}
    for name, column in jacobian_columns.items():
        if type(name) is not str:
            raise TypeError("Parameter name")
        column = exact_tuple(column, len(local_bars), "Jacobian column")
        result[name] = total(mul(b, d) for b, d in zip(local_bars, column))
    retain("control.affine_chain_return", result)
    return result
