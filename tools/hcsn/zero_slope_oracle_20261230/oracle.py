"""Continuous b=0 renewal tangents for two fixed calendar-drift families."""

import math
import time
import warnings

from scipy.integrate import quad

X, SIGMA, T, REFRACTORY = 0.5, 0.75, 2.0, 0.25
ACTIVE_TERMS = 8
DRIFTS = (0.0, -0.25)
QUAD_EPSABS = QUAD_EPSREL = 1e-12
QUAD_LIMIT = 256


def new_counters():
    result = {name+suffix: 0 for name in ("evaluate", "volterra_point", "scipy_quad")
              for suffix in ("_attempts", "_completed")}
    result["scipy_integrand_calls"] = 0
    return result


def _validate_a(a):
    if type(a) is not float:
        raise TypeError("a must be a Python float")
    if not math.isfinite(a) or a not in DRIFTS:
        raise ValueError("only the frozen a=0 and a=-1/4 families are supported")


def _validate_point(s, u):
    if type(s) is not float or type(u) is not float:
        raise TypeError("s and u must be Python floats")
    if not math.isfinite(s) or not math.isfinite(u):
        raise ValueError("s and u must be finite")
    if s < 0.0 or u <= 0.0 or s+u > T:
        raise ValueError("require s>=0, u>0 and s+u<=T")


def _density(y, a, u):
    if u == 0.0:
        return 0.0
    return y*math.exp(-(y+a*u)**2/(2.0*SIGMA**2*u))/(SIGMA*math.sqrt(2.0*math.pi*u**3))


def _tail(y, a, u):
    if u == 0.0:
        return 0.0
    return (y/(4.0*T*SIGMA**2)*math.exp(-a*y/SIGMA**2-a*a*u/(2.0*SIGMA**2))
            *math.erfc(y/(SIGMA*math.sqrt(2.0*u))))


def _event_slope(a, n, u):
    """u is active duration; calendar arrival u+(n-1)r varies inside integrals."""
    if u == 0.0:
        return 0.0
    y, calendar = n*X, u+(n-1)*REFRACTORY
    return -calendar*(y+a*u)*_density(y, a, u)/(2.0*T*SIGMA**2)-_tail(y, a, u)


def first_passage_slope(a, s, u):
    _validate_a(a)
    _validate_point(s, u)
    return -(s+u/2.0)*(X+a*u)*_density(X, a, u)/(T*SIGMA**2)-_tail(X, a, u)


def _integrate(function, upper, label, counters, trace):
    before = counters["scipy_integrand_calls"]
    record = {"label": label, "lower": 0.0, "upper": upper,
              "points": [upper/4.0, upper/2.0, 3.0*upper/4.0]}
    trace.append(record)
    wall, cpu = time.perf_counter(), time.process_time()

    def integrand(u):
        counters["scipy_integrand_calls"] += 1
        return function(u)

    try:
        counters["scipy_quad_attempts"] += 1
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = quad(integrand, 0.0, upper, points=record["points"],
                          epsabs=QUAD_EPSABS, epsrel=QUAD_EPSREL,
                          limit=QUAD_LIMIT, full_output=1)
        counters["scipy_quad_completed"] += 1
        value, error, info = result[:3]
        record.update(value=float(value), estimated_absolute_error=float(error),
                      reported_neval=int(info["neval"]), subintervals=int(info["last"]),
                      messages=[str(v) for v in result[3:]],
                      warnings=[{"category": w.category.__name__, "message": str(w.message)} for w in caught])
        record["status"] = "completed" if len(result) == 3 and not caught else "reported_failure"
        return float(value)
    except Exception as exc:
        record.update(status="exception", exception={"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        record["integrand_calls"] = counters["scipy_integrand_calls"]-before
        record["cost"] = {"wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu}


def evaluate(a, *, counters=None, trace=None):
    """Return JT_b by a finite sum and M_b/F1_b by finite numerical integrals.

    These are continuous b=0 formulas for mu(t)=a+b*t/T, with fixed x,
    sigma, T, deterministic refractory period and complete distance reset.
    F1_b reuses the n=1 count integral. No quadrature estimate is an enclosure.
    """
    counters = new_counters() if counters is None else counters
    trace = [] if trace is None else trace
    counters["evaluate_attempts"] += 1
    _validate_a(a)
    terms = []
    for n in range(1, ACTIVE_TERMS+1):
        upper = T-(n-1)*REFRACTORY
        terminal = _event_slope(a, n, upper)
        integral = _integrate(lambda u, n=n: _event_slope(a, n, u), upper,
                              "event_"+str(n), counters, trace)
        terms.append({"n": n, "active_upper": upper, "calendar_offset": (n-1)*REFRACTORY,
                      "terminal_density_b": terminal, "cumulative_probability_b": integral})
    values = {"M": math.fsum(row["cumulative_probability_b"] for row in terms),
              "JT": math.fsum(row["terminal_density_b"] for row in terms),
              "F1": terms[0]["cumulative_probability_b"]}
    counters["evaluate_completed"] += 1
    return {"parameters": {"x": X, "sigma": SIGMA, "a": a, "b": 0.0, "T": T, "r": REFRACTORY},
            "derivative_parameter": "b", "terms": terms, "values": values,
            "quadrature_trace": trace, "counts": dict(counters),
            "scope": "Continuous zero-slope formulas with floating-point quadrature; no interval enclosure."}


def volterra_point(a, s, u, *, counters=None, trace=None):
    """Evaluate the unsimplified g_b + integral K_b*f_x at one (s,u)."""
    counters = new_counters() if counters is None else counters
    trace = [] if trace is None else trace
    counters["volterra_point_attempts"] += 1
    _validate_a(a)
    _validate_point(s, u)
    probability_kernel = math.exp(-(X+a*u)**2/(2.0*SIGMA**2*u))/(SIGMA*math.sqrt(2.0*math.pi*u))
    source = -u*probability_kernel/(2.0*T)-(s+u/2.0)*(X+a*u)*_density(X, a, u)/(T*SIGMA**2)

    def integrand(v):
        if v == 0.0 or v == u:
            return 0.0
        if not 0.0 < v < u:
            raise ArithmeticError("quadrature point outside the frozen integration interval")
        remaining = u-v
        kernel = math.sqrt(remaining)*math.exp(-a*a*remaining/(2.0*SIGMA**2))/(2.0*T*SIGMA*math.sqrt(2.0*math.pi))
        return kernel*_density(X, a, v)

    integral = _integrate(integrand, u, "volterra", counters, trace)
    closed = first_passage_slope(a, s, u)
    counters["volterra_point_completed"] += 1
    return {"a": a, "s": s, "u": u, "t": s+u, "source_b": source,
            "convolution_b": integral, "volterra_sum": math.fsum((source, integral)),
            "closed": closed, "quadrature_trace": trace, "counts": dict(counters)}
