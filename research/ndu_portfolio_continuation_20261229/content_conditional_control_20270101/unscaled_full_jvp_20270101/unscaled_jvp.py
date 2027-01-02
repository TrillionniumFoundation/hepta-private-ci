"""Original unscaled finite-law NDU: a first-order, fixed-topology JVP.

Standard-library binary64 point implementation; no native, Torch or owner calls.
Weights are explicitly normalized, including their derivative. Not an interval
certificate or a derivative through argmax, rounding, topology or stopping rules.
"""
from dataclasses import dataclass, asdict
from fractions import Fraction
import math
import time


@dataclass(frozen=True)
class Profile:
    h: float
    rho: float
    lam: float
    beta: float
    c: float


@dataclass(frozen=True)
class Direction:
    h: float = 0.0
    rho: float = 0.0
    lam: float = 0.0
    beta: float = 0.0
    c: float = 0.0


@dataclass
class Work:
    root_attempts: int = 0
    completed_roots: int = 0
    h_residual_evaluations: int = 0
    jvp_evaluations: int = 0
    root_seconds: float = 0.0


def _number(x, name):
    if type(x) not in (int, float):
        raise ValueError(name + ": finite Python int/float, excluding bool")
    x = float(x)
    if not math.isfinite(x):
        raise ValueError(name + ": finite number")
    return x


def _vector(xs, name, size=None):
    if type(xs) not in (tuple, list) or not 1 <= len(xs) <= 128:
        raise ValueError(name + ": one to 128 ordered entries")
    if size is not None and len(xs) != size:
        raise ValueError(name + ": matching shape")
    return tuple(_number(x, name) for x in xs)


def _profile(p, d):
    if type(p) is not Profile or type(d) is not Direction:
        raise ValueError("nominal Profile and Direction")
    p = Profile(**{k: _number(v, k) for k, v in asdict(p).items()})
    d = Direction(**{k: _number(v, "d" + k) for k, v in asdict(d).items()})
    if not (p.h > 0 and p.rho >= p.lam >= 0 and p.beta >= 0 and p.c >= 0):
        raise ValueError("h>0, rho>=lambda>=0, beta>=0 and c>=0")
    return p, d


def log_cosh(x):
    """Stable near zero and for large finite x."""
    x = abs(x)
    if x <= 1:
        return math.log1p(2 * math.sinh(x / 2) ** 2)
    return x + math.log1p(math.exp(-2 * x)) - math.log(2)


def _finite(*xs):
    if not all(math.isfinite(x) for x in xs):
        raise ArithmeticError("nonfinite derived binary64 quantity")


def _solve(p, rhs, work):
    """Bracket the unique real root; returned endpoints are point diagnostics."""
    work.root_attempts += 1
    started = time.perf_counter()
    try:
        minimum_derivative = 1 + p.h * (p.rho - p.lam)
        _finite(rhs, minimum_derivative)
        if rhs > 0 or minimum_derivative <= 0:
            raise ArithmeticError("nonpositive right-hand side and positive slope required")

        def residual(u):
            work.h_residual_evaluations += 1
            r = math.fsum(((1 + p.h * p.rho) * u,
                           p.h * p.lam * log_cosh(u), -rhs))
            _finite(r)
            return r

        if rhs == 0:
            result = (0.0, residual(0.0), (0.0, 0.0))
        else:
            lo, hi = rhs / minimum_derivative, 0.0
            flo = residual(lo)
            for _ in range(8):
                if flo <= 0:
                    break
                lo *= 2
                _finite(lo)
                flo = residual(lo)
            if flo > 0:
                raise ArithmeticError("binary64 bracket unavailable")
            fhi = residual(hi)
            for _ in range(256):
                middle = lo + (hi - lo) / 2
                if middle == lo or middle == hi:
                    break
                fm = residual(middle)
                if fm == 0:
                    lo = hi = middle
                    flo = fhi = fm
                    break
                if fm < 0:
                    lo, flo = middle, fm
                else:
                    hi, fhi = middle, fm
            else:
                raise ArithmeticError("fixed scalar iteration bound")
            u, r = (lo, flo) if abs(flo) <= abs(fhi) else (hi, fhi)
            result = (u, r, (lo, hi))
        work.completed_roots += 1
        return result
    finally:
        work.root_seconds += time.perf_counter() - started


def finite_law_jvp(profile, direction, atoms, atom_direction, weights,
                   weight_direction, *, work):
    """Solve H_h(u)=E[Y]-beta*(sqrt(1+Var[Y])-1)-h*c and differentiate.

    p_i=w_i/sum(w); dp_i=(dw_i-p_i*sum(dw))/sum(w). Tangents
    are formal smooth directions; callers must separately ensure feasibility.
    At zero weights only admissible one-sided directions may exist.
    """
    if type(work) is not Work:
        raise ValueError("explicit Work meter required")
    p, d = _profile(profile, direction)
    y = _vector(atoms, "atoms")
    dy = _vector(atom_direction, "atom_direction", len(y))
    w = _vector(weights, "weights", len(y))
    dw = _vector(weight_direction, "weight_direction", len(y))
    if max(y) > 0 or min(w) < 0:
        raise ValueError("nonpositive net atoms and nonnegative weights")
    total, dtotal = math.fsum(w), math.fsum(dw)
    _finite(total, dtotal)
    if total <= 0:
        raise ValueError("positive probability mass")
    probabilities = tuple(x / total for x in w)
    dp = tuple((dx - pi * dtotal) / total
               for pi, dx in zip(probabilities, dw))
    mean = math.fsum(pi * yi for pi, yi in zip(probabilities, y))
    centered = tuple(yi - mean for yi in y)
    variance = math.fsum(pi * zi * zi for pi, zi in zip(probabilities, centered))
    dmean = math.fsum([pi * dyi for pi, dyi in zip(probabilities, dy)]
                     + [dpi * yi for dpi, yi in zip(dp, y)])
    dvariance = math.fsum([dpi * zi * zi for dpi, zi in zip(dp, centered)]
        + [2 * pi * zi * dyi for pi, zi, dyi in zip(probabilities, centered, dy)])
    _finite(mean, variance, dmean, dvariance)
    scale = math.sqrt(1 + variance)
    risk_shape = variance / (scale + 1)
    rhs = math.fsum((mean, -p.beta * risk_shape, -p.h * p.c))
    u, residual, bracket = _solve(p, rhs, work)
    curvature = log_cosh(u)
    denominator = 1 + p.h * (p.rho + p.lam * math.tanh(u))
    terms = dict(mean=dmean, variance=-p.beta * dvariance / (2 * scale),
        beta=-risk_shape * d.beta, cost=-p.h * d.c, rho=-p.h * u * d.rho,
        lam=-p.h * curvature * d.lam,
        physical_h=-(p.rho * u + p.lam * curvature + p.c) * d.h)
    tangent = math.fsum(terms.values()) / denominator
    _finite(denominator, tangent, *terms.values(), *probabilities, *dp)
    if denominator <= 0:
        raise ArithmeticError("positive implicit derivative")
    work.jvp_evaluations += 1
    return dict(value=u, jvp=tangent, mean=mean, variance=variance,
        mean_jvp=dmean, variance_jvp=dvariance, denominator=denominator,
        numerator_terms=terms, probabilities=list(probabilities),
        probability_jvp=list(dp), normalized_weight_sum=math.fsum(probabilities),
        normalized_weight_tangent_sum=math.fsum(dp), input_weight_sum=total,
        input_weight_tangent_sum=dtotal, observed_residual=residual,
        point_bracket=list(bracket), interval_certified=False,
        native_calls=0, model_calls=0, owner_calls=0)


def euler_mark_jvp(profile, direction, values, value_direction, source,
                   destinations, rates, rate_direction, fees, fee_direction, *, work):
    """One fixed Euler stage; parallel and same-state marks remain distinct."""
    p, d = _profile(profile, direction)
    values = _vector(values, "values")
    dv = _vector(value_direction, "value_direction", len(values))
    q = _vector(rates, "rates")
    dq = _vector(rate_direction, "rate_direction", len(q))
    fee = _vector(fees, "fees", len(q))
    dfee = _vector(fee_direction, "fee_direction", len(q))
    if type(source) is not int or not 0 <= source < len(values):
        raise ValueError("source state")
    if type(destinations) not in (tuple, list) or len(destinations) != len(q):
        raise ValueError("ordered destinations for every mark")
    if any(type(j) is not int or not 0 <= j < len(values) for j in destinations):
        raise ValueError("destination state")
    if min(q) < 0 or min(fee) < 0 or max(values) > 0:
        raise ValueError("nonnegative rate/fee and nonpositive continuation")
    if Fraction.from_float(p.h) * sum(map(Fraction.from_float, q)) > 1:
        raise ValueError("exact Euler h*sum(q)<=1")
    event_weights = [p.h * qi for qi in q]
    event_dw = [d.h * qi + p.h * dqi for qi, dqi in zip(q, dq)]
    weights = [1 - math.fsum(event_weights), *event_weights]
    dw = [-math.fsum(event_dw), *event_dw]
    atoms = [values[source], *(values[j] - k for j, k in zip(destinations, fee))]
    datoms = [dv[source], *(dv[j] - dk for j, dk in zip(destinations, dfee))]
    result = finite_law_jvp(p, d, atoms, datoms, weights, dw, work=work)
    result["euler_net_atoms"] = atoms
    result["euler_net_atom_jvp"] = datoms
    result["euler_raw_weights"] = weights
    result["euler_raw_weight_jvp"] = dw
    result["parallel_marks_preserved"] = True
    return result

