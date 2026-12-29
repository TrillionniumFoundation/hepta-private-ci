"""Positive moment lift of a fixed exogenous Hepta renewal schedule.

Research adapter: no training, source permission or policy adoption.
Neural time is distinct from execution wall time.
"""
from dataclasses import dataclass
import math
import numpy as np
from scipy.linalg import expm


@dataclass(frozen=True)
class Segment:
    duration: float
    hazard: float

    def __post_init__(self):
        if any(isinstance(v, bool) or not math.isfinite(v)
               for v in (self.duration, self.hazard)):
            raise ValueError("finite real duration and hazard required")
        if self.duration < 0 or not 0 <= self.hazard <= 1:
            raise ValueError("nonnegative duration and hazard in [0,1] required")


def moment_lift(segments, eta, ready_probability=1.0):
    """Compute moments of Y=1-exp(-eta*N), with recovery rate 1/2.

    State: G2_ready, G2_inactive, S_ready, S_inactive, E[Y], E[Y^2].
    G2=E[q^(2N) 1_R], S=E[q^N(1-q^N) 1_R].
    """
    segments = tuple(segments)
    if (not segments or any(not isinstance(s, Segment) for s in segments)
            or isinstance(eta, bool) or not math.isfinite(eta) or not 0 < eta <= 32
            or isinstance(ready_probability, bool) or not math.isfinite(ready_probability)
            or not 0 <= ready_probability <= 1):
        raise ValueError("fixed schedule, eta in (0,32], ready probability in [0,1]")
    if sum(s.duration for s in segments) > 128 or len(segments) > 128:
        raise ValueError("research numeric profile: at most 128 segments and neural-time units")
    q, a = math.exp(-eta), -math.expm1(-eta)
    state = np.array([ready_probability, 1-ready_probability, 0., 0., 0., 0.])
    diagnostics = []
    for segment in segments:
        h, recovery = segment.hazard, .5
        matrix = np.zeros((6, 6), dtype=np.float64)
        matrix[0, 0], matrix[0, 1] = -h, recovery
        matrix[1, 0], matrix[1, 1] = q*q*h, -recovery
        matrix[2, 2], matrix[2, 3] = -h, recovery
        matrix[3, 0], matrix[3, 2], matrix[3, 3] = q*a*h, q*h, -recovery
        matrix[4, 0], matrix[4, 2] = a*h, a*h
        matrix[5, 0], matrix[5, 2] = a*a*h, 2*a*h
        state = expm(segment.duration*matrix) @ state
        if not np.isfinite(state).all():
            raise FloatingPointError("nonfinite lifted state")
        diagnostics.append(dict(duration=segment.duration, hazard=h,
                                minimum_component=float(state.min())))
    return _result(state, segments, eta, ready_probability, diagnostics)


def _result(state, segments, eta, ready_probability, diagnostics):
    mean, second = float(state[4]), float(state[5])
    g1, g2 = float(state[:4].sum()), float(state[:2].sum())
    variance_reward, variance_pgf = second-mean*mean, g2-g1*g1
    raw = variance_reward if mean <= .5 else variance_pgf
    # Admissibility tolerances are not certified expm roundoff enclosures.
    tolerance = 2e-12
    invariant_error = abs(mean+g1-1)
    if (state.min() < -tolerance or not -tolerance <= mean <= 1+tolerance
            or not -tolerance <= second <= mean+tolerance
            or raw < -tolerance or raw > .25+tolerance
            or invariant_error > tolerance):
        raise FloatingPointError("moment invariants outside numeric tolerance")
    return dict(mean=mean, second_moment=second, variance=max(0., raw),
                raw_variance_reward=variance_reward, raw_variance_pgf=variance_pgf,
                variance_clamped=raw < 0, variance_formula="reward" if mean <= .5 else "pgf",
                pgf_q=g1, pgf_q_squared=g2, conservation_error=invariant_error,
                lifted_state=state.tolist(), segments=diagnostics,
                recovery_rate=.5, eta=eta, ready_probability=ready_probability,
                total_neural_time=sum(s.duration for s in segments),
                payoff="1-exp(-eta*N_T)", payoff_interval=[0., 1.],
                numerical_tolerance=tolerance, certified_roundoff_bound=None,
                exogenous_schedule_required=True, production_adoption=False)


def bounded_utility(lifted, driver, from_moments, reward=0.0):
    """Use the pinned moment NDU under a sufficient bounded-payoff gate.

    beta<=1 ensures monotonicity for payoff oscillation at most one.
    This does not authenticate a caller's moment dictionary or prove an
    adaptive control information structure.
    """
    coefficients = (driver.dt, driver.rho, driver.curvature, driver.beta, reward)
    if any(isinstance(x, bool) or not math.isfinite(x) for x in coefficients):
        raise ValueError("finite driver and reward required")
    if not (driver.dt > 0 and driver.rho >= driver.curvature >= 0
            and 0 <= driver.beta <= 1):
        raise ValueError("dt>0, rho>=curvature>=0 and beta in [0,1] required")
    if lifted.get("payoff_interval") != [0., 1.]:
        raise ValueError("declared bounded payoff required")
    mean, variance = lifted["mean"], lifted["variance"]
    if (any(isinstance(x, bool) or not math.isfinite(x) for x in (mean, variance))
            or not 0 <= mean <= 1 or not 0 <= variance <= .25):
        raise ValueError("finite bounded-payoff moments required")
    # The pinned solver's real-valued Driver domain is wider than its safe F64
    # evaluation domain. Check its actual coefficients and bracket arithmetic;
    # do not change the upstream objective or silently repair invalid output.
    a, b = 1. + driver.dt*driver.rho, driver.dt*driver.curvature
    lower, upper = a-b, a+b
    if any(not math.isfinite(x) for x in (a, b, lower, upper)) or lower <= 0:
        raise ValueError("implicit coefficients outside finite bracket profile")
    scaled_variance = variance/driver.dt
    if not math.isfinite(scaled_variance):
        raise ValueError("variance/dt outside finite numerical domain")
    scale = math.sqrt(1.+scaled_variance)
    penalty = driver.beta*driver.dt*scaled_variance/(scale+1.)
    rhs = mean+driver.dt*reward-penalty
    if any(not math.isfinite(x) for x in (scale, penalty, rhs)):
        raise ValueError("implicit right hand side outside finite numerical domain")
    lo, hi = (rhs/upper, rhs/a) if rhs >= 0 else (rhs/lower, rhs/a)
    if (any(not math.isfinite(x) for x in (lo, hi, lo+hi))
            or max(abs(lo), abs(hi)) > np.finfo(np.float64).max/2):
        raise ValueError("implicit midpoint bracket outside finite numerical domain")
    for endpoint in (lo, hi):
        linear = a*endpoint
        nonlinear = b*(float(np.logaddexp(endpoint, -endpoint))-math.log(2.))
        if any(not math.isfinite(x) for x in (linear, nonlinear, linear+nonlinear)):
            raise ValueError("implicit bracket evaluation outside finite numerical domain")
    value = from_moments(mean, variance, driver, reward)
    required = ("value", "implicit_residual", "risk_scale", "mean", "variance", "penalty")
    if any(not math.isfinite(value[key]) for key in required):
        raise FloatingPointError("pinned moment solver returned nonfinite output")
    if (value["implicit_residual"] < 0 or value["risk_scale"] < 1
            or value["penalty"] < 0 or not 0 < driver.inverse_lipschitz <= 1):
        raise FloatingPointError("pinned moment solver violated numeric invariants")
    return dict(**value, monotonicity_sufficient_factor=driver.beta,
                inverse_lipschitz=driver.inverse_lipschitz,
                numeric_driver_profile="finite effective coefficients, brackets and solver output",
                implicit_bracket=[lo, hi],
                numerical_enclosure_available=False, production_adoption=False)
