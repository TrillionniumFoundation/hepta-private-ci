"""Q192 error propagation and moment queries for the frozen R14 model.

No I/O, solver, clock, import-time validation or model execution occurs here.
Interval values are immutable (Fraction, Fraction) pairs. Scientific scalar
inputs are int/Fraction or strict integer/rational strings; floats and bools
are rejected. A caller supplies budget.tick(name, amount=1). Counters count
attempted entries/terms and individual outward endpoint roundings, not
completed ODE solves. See TRIANGULAR_READOUT_ZH.md for the proof.
"""
from fractions import Fraction
import re

Q192 = 1 << 192
SERIES_UPPER = 48
SERIES_LOWER = 49
COUNTER_NAMES = (
    "kernel_calls", "kernel_terms", "kernel_roundings",
    "error_bound_calls", "readout_error_calls",
    "moment_query_calls", "horner_steps", "field_error_terms",
    "query_roundings",
)
_NAMES = ("e", "phi", "psi", "chi", "zeta")
_ZERO = Fraction(0)
_ONE = Fraction(1)
_RATIONAL = re.compile(r"[+-]?[0-9]+(?:/[+-]?[1-9][0-9]*)?\Z")


def _q(value):
    if isinstance(value, bool):
        raise TypeError("boolean is not a scientific scalar")
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str) and _RATIONAL.fullmatch(value):
        return Fraction(value)
    raise TypeError("expected exact int, Fraction, or integer/rational string")


def _vector(values, length, name):
    if not isinstance(values, (list, tuple)) or len(values) != length:
        raise ValueError(name + " has the wrong shape")
    return tuple(_q(x) for x in values)


def _nonnegative(values, name):
    if any(x < 0 for x in values):
        raise ValueError(name + " must be nonnegative")


def _floor(x):
    return Fraction((x.numerator * Q192) // x.denominator, Q192)


def _ceil(x):
    return Fraction(-((-x.numerator * Q192) // x.denominator), Q192)


def _rounded(lo, hi, budget, counter):
    budget.tick(counter, 2)
    if lo > hi:
        raise ArithmeticError("reversed interval")
    return (_floor(lo), _ceil(hi))


def _upper(x, budget, counter):
    budget.tick(counter)
    return _ceil(x)


def _scale(interval, factor, budget, counter):
    if factor >= 0:
        return _rounded(interval[0] * factor, interval[1] * factor,
                        budget, counter)
    return _rounded(interval[1] * factor, interval[0] * factor,
                    budget, counter)


def _add(left, right):
    # Both operands are Q192 endpoints; addition is exact on this grid.
    return (left[0] + right[0], left[1] + right[1])


def _subtract(left, right):
    return (left[0] - right[1], left[1] - right[0])


def _intersect_nonnegative(interval):
    if interval[1] < 0:
        raise ArithmeticError("nonnegative integral has negative upper bound")
    return (max(_ZERO, interval[0]), interval[1])


def kernels(lambda_, t, budget):
    """Enclose e, phi, psi, chi, zeta at exact lambda,t; require lambda*t<1."""
    budget.tick("kernel_calls")
    lam, time = _q(lambda_), _q(t)
    if lam <= 0 or time < 0 or lam * time >= 1:
        raise ValueError("kernel domain requires lambda>0, t>=0, lambda*t<1")
    if time == 0:
        return {name: ((_ONE, _ONE) if name == "e" else (_ZERO, _ZERO))
                for name in _NAMES}

    z = lam * time
    time2, time3 = time * time, time * time * time
    sums = {name: (_ZERO, _ZERO) for name in _NAMES}
    term = (_ONE, _ONE)  # Encloses (-z)^n/n!.
    upper = None
    for n in range(SERIES_LOWER + 1):
        budget.tick("kernel_terms")
        factors = {
            "phi": time / (n + 1),
            "psi": time2 / (n + 2),
            "chi": time2 / ((n + 1) * (n + 2)),
            "zeta": time3 / ((n + 2) * (n + 3)),
        }
        sums["e"] = _add(sums["e"], term)
        for name, factor in factors.items():
            sums[name] = _add(
                sums[name],
                _scale(term, factor, budget, "kernel_roundings"))
        if n == SERIES_UPPER:
            upper = {name: sums[name][1] for name in _NAMES}
        if n < SERIES_LOWER:
            term = _scale(term, -z / (n + 1), budget, "kernel_roundings")

    if upper is None:
        raise ArithmeticError("missing even Taylor upper bound")
    caps = {"e": _ONE, "phi": time, "psi": time2 / 2,
            "chi": time2 / 2, "zeta": time3 / 6}
    result = {}
    for name in _NAMES:
        domain_lo = _ONE - z if name == "e" else _ZERO
        allowed = _rounded(domain_lo, caps[name], budget, "kernel_roundings")
        lo = max(sums[name][0], allowed[0])
        hi = min(upper[name], allowed[1])
        if lo > hi:
            raise ArithmeticError("empty Taylor/kernel enclosure")
        result[name] = (lo, hi)
    return result

def error_bounds(lambda_, width, *, incoming, residual, true_R_bound,
                 readout=None, budget):
    """Propagate two L1 errors and optionally integrate over [t0,t1].

    whole_R_error_upper bounds |R-R_tilde| on the entire panel.
    whole_R_upper bounds |R_tilde| there. No readout request returns
    integral_upper=None; an empty requested intersection returns exact zeros.
    """
    budget.tick("error_bound_calls")
    lam, w = _q(lambda_), _q(width)
    e0, f0 = _vector(incoming, 2, "incoming")
    er, ew = _vector(residual, 2, "residual")
    br = _q(true_R_bound)
    _nonnegative((e0, f0, er, ew, br), "errors and true_R_bound")
    if lam <= 0 or w < 0 or lam * w >= 1:
        raise ValueError("panel requires lambda>0, width>=0, lambda*width<1")
    interval = None
    if readout is not None:
        interval = _vector(readout, 2, "readout")
        if not (0 <= interval[0] <= interval[1] <= w):
            raise ValueError("readout lies outside the panel")

    emax = _upper(max(e0, er / lam), budget, "kernel_roundings")
    nominal_bound = _upper(br + emax, budget, "kernel_roundings")
    coupling = _upper(2 * (br + nominal_bound), budget, "kernel_roundings")
    cache = {}

    def at(time):
        if time not in cache:
            cache[time] = kernels(lam, time, budget)
        return cache[time]

    end = at(w)
    endpoint_r = _upper(
        e0 * end["e"][1] + er * end["phi"][1],
        budget, "kernel_roundings")
    endpoint_w = _upper(
        f0 * end["e"][1] + ew * end["phi"][1]
        + coupling * (e0 * w * end["e"][1] + er * end["psi"][1]),
        budget, "kernel_roundings")
    integrated = None
    readout_kernels = None
    if interval is not None:
        budget.tick("readout_error_calls")
        alpha, beta = interval
        if alpha == beta:
            readout_kernels = {key: (_ZERO, _ZERO)
                               for key in ("S0", "S1", "S2", "S3")}
        else:
            ka, kb = at(alpha), at(beta)
            readout_kernels = {
                key: _intersect_nonnegative(_subtract(kb[name], ka[name]))
                for key, name in (("S0", "phi"), ("S1", "chi"),
                                  ("S2", "psi"), ("S3", "zeta"))
            }
        s0, s1, s2, s3 = (
            readout_kernels[key][1] for key in ("S0", "S1", "S2", "S3"))
        integrated = (
            _upper(e0 * s0 + er * s1, budget, "kernel_roundings"),
            _upper(f0 * s0 + ew * s1
                   + coupling * (e0 * s2 + er * s3),
                   budget, "kernel_roundings"),
        )
    return {
        "lambda": lam, "width": w, "incoming": (e0, f0),
        "residual": (er, ew), "true_R_bound": br,
        "whole_R_error_upper": emax, "whole_R_upper": nominal_bound,
        "K": coupling, "endpoint_upper": (endpoint_r, endpoint_w),
        "readout": interval, "integral_upper": integrated,
        "readout_kernels": readout_kernels,
        "kernels_by_time": {str(t): value for t, value in cache.items()},
    }


def _horner(coefficients, z, budget):
    result = (_ZERO, _ZERO)
    for coefficient in reversed(coefficients):
        budget.tick("horner_steps")
        point = _rounded(coefficient, coefficient, budget, "query_roundings")
        result = _add(_scale(result, z, budget, "query_roundings"), point)
    return result


def query_moments(m_nominal, v_nominal, *, numeric_l1, field_coeff_error,
                  d, rho, beta, a, D, budget):
    """Enclose ideal m,v,C using the actual decoded drift displacement d.

    Numeric L1 radii cover the central coefficient/readout computation only.
    The componentwise field errors and signed order-seven remainder are
    additional sources. This routine does not generate c/s or adopt a field.
    """
    budget.tick("moment_query_calls")
    mm = _vector(m_nominal, 7, "m_nominal")
    vv = _vector(v_nominal, 7, "v_nominal")
    em, ev = _vector(numeric_l1, 2, "numeric_l1")
    if not isinstance(field_coeff_error, (list, tuple)) or len(field_coeff_error) != 2:
        raise ValueError("field_coeff_error has the wrong shape")
    fm = _vector(field_coeff_error[0], 7, "mean field error")
    fv = _vector(field_coeff_error[1], 7, "variance field error")
    displacement, radius = _q(d), _q(rho)
    drift_margin, reset, diffusion = _q(beta), _q(a), _q(D)
    _nonnegative((em, ev) + fm + fv, "coefficient error radii")
    if radius <= 0 or drift_margin <= 0 or reset <= 0 or diffusion <= 0:
        raise ValueError("rho, beta, a and D must be positive")
    if abs(displacement) > radius:
        raise ValueError("actual encoded drift lies outside the Taylor domain")
    z = displacement / radius
    mp, vp = _horner(mm, z, budget), _horner(vv, z, budget)
    numeric = (_upper(em, budget, "query_roundings"),
               _upper(ev, budget, "query_roundings"))
    field = [_ZERO, _ZERO]
    power = _ONE
    for k in range(7):
        budget.tick("field_error_terms", 2)
        field[0] += _upper(fm[k] * power, budget, "query_roundings")
        field[1] += _upper(fv[k] * power, budget, "query_roundings")
        power *= abs(z)

    magnitude7 = abs(displacement) ** 7
    bm = _upper(reset * magnitude7 / drift_margin ** 8,
                budget, "query_roundings")
    bv = _upper(72 * diffusion * reset * magnitude7 / drift_margin ** 10,
                budget, "query_roundings")
    if displacement < 0:
        remainders = ((-bm, _ZERO), (-bv, _ZERO))
    elif displacement > 0:
        remainders = ((_ZERO, bm), (_ZERO, bv))
    else:
        remainders = ((_ZERO, _ZERO), (_ZERO, _ZERO))

    totals = (numeric[0] + field[0], numeric[1] + field[1])
    m = _add(_add(mp, (-totals[0], totals[0])), remainders[0])
    v = _add(_add(vp, (-totals[1], totals[1])), remainders[1])
    if m[0] <= 0 or v[0] <= 0:
        raise ValueError("full ideal mean and variance intervals must be positive")
    normalized = _rounded(v[0] / (m[1] * m[1]),
                          v[1] / (m[0] * m[0]), budget, "query_roundings")
    return {
        "d": displacement, "rho": radius, "z": z,
        "beta": drift_margin, "a": reset, "D": diffusion,
        "polynomial": {"m": mp, "v": vp},
        "numeric_l1": numeric, "field_radius": tuple(field),
        "signed_remainder": {"m": remainders[0], "v": remainders[1]},
        "m": m, "v": v, "C": normalized,
        "numeric_l1_counted_once": True,
        "new_ODE_solves": 0, "new_parameter_fields": 0,
    }

