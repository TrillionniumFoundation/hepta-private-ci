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
    if driver.beta > 1:
        raise ValueError("bounded payoff profile requires beta<=1")
    if lifted.get("payoff_interval") != [0., 1.]:
        raise ValueError("declared bounded payoff required")
    value = from_moments(lifted["mean"], lifted["variance"], driver, reward)
    return dict(**value, monotonicity_sufficient_factor=driver.beta,
                inverse_lipschitz=driver.inverse_lipschitz,
                numerical_enclosure_available=False, production_adoption=False)
