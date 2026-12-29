"""SOURCE_ONLY local VJP for a supplied, observed moment-NDU node.

No root solve, policy solve, training, I/O, network, or Torch import occurs here.
Returned derivatives are of the stated real model at supplied F64 arguments;
root residual and all arithmetic are observed F64 diagnostics, not certificates.
The caller owns provenance, full conditional-law assembly, and actual admission.
"""
from dataclasses import dataclass
import math

MAX_ATOMS = 1024
MASS_TOLERANCE = 1e-12


@dataclass(frozen=True)
class MomentNode:
    probabilities: tuple
    continuations: tuple
    value: float
    additive_reward: float
    delta: float
    rho: float
    lam: float
    beta: float
    bound: float


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(name + " must be a real scalar")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(name + " must be finite")
    return result


def _logcosh(value):
    magnitude = abs(value)
    if magnitude <= 0.5:
        return math.log1p(0.5 * math.expm1(magnitude)**2 / math.exp(magnitude))
    return magnitude + math.log1p(math.exp(-2.0*magnitude)) - math.log(2.0)


def node_vjp(node, cotangent, *, root_residual_tolerance):
    """Evaluate all first-order node paths, with a simplex-tangent law partial.

    additive_reward k is a separate input.  For k=delta*r, the caller must add
    r*bar_k to bar_delta and delta*bar_k to bar_r.  For k=-d.x, propagate through
    that expression once.  Do not use the law partial as a free revenue signal
    to train an unknown world-model forecast.
    """
    if not isinstance(node, MomentNode):
        raise TypeError("an explicit MomentNode is required")
    if not isinstance(node.probabilities, tuple) or not isinstance(node.continuations, tuple):
        raise TypeError("probability and continuation tuples required")
    n = len(node.probabilities)
    if not 1 <= n <= MAX_ATOMS or len(node.continuations) != n:
        raise ValueError("equal nonempty law vectors, at most 1024 atoms, required")
    p = tuple(_finite(x, "probability") for x in node.probabilities)
    y = tuple(_finite(x, "continuation") for x in node.continuations)
    value = _finite(node.value, "value")
    k = _finite(node.additive_reward, "additive_reward")
    delta = _finite(node.delta, "delta")
    rho = _finite(node.rho, "rho")
    lam = _finite(node.lam, "lambda")
    beta = _finite(node.beta, "beta")
    bound = _finite(node.bound, "bound")
    seed = _finite(cotangent, "cotangent")
    tolerance = _finite(root_residual_tolerance, "root_residual_tolerance")
    if not 1e-8 <= delta <= 1e6 or not 1e-8 <= bound <= 1e6:
        raise ValueError("bounded moment interface requires delta,bound in [1e-8,1e6]")
    if not 0 <= lam < rho <= 1e6 or beta < 0 or beta*bound > 1:
        raise ValueError("bounded monotone driver domain not admitted")
    if tolerance <= 0 or k > 0:
        raise ValueError("positive explicit residual tolerance and nonpositive k required")
    if any(x < 0 or x > 1 for x in p):
        raise ValueError("probabilities outside [0,1]")
    mass = math.fsum(p)
    if abs(mass-1.0) > MASS_TOLERANCE:
        raise ValueError("law mass outside observed tolerance; never renormalized")
    if not -bound <= value <= 0 or any(not -bound <= x <= 0 for x in y):
        raise ValueError("value or continuation outside declared [-bound,0]")
    a, b = 1.0+delta*rho, delta*lam
    if not a > b >= 0 or not all(math.isfinite(x) for x in (a, b)):
        raise ArithmeticError("nonrepresentable positive driver margin")
    mean = math.fsum(pi*yi for pi, yi in zip(p, y))
    variance = math.fsum(pi*(yi-mean)**2 for pi, yi in zip(p, y))
    scale = math.sqrt(1.0+variance/delta)
    scale_minus_one = (variance/delta)/(scale+1.0)
    penalty = beta*variance/(scale+1.0)
    rhs = math.fsum((mean, -penalty, k))
    logcosh = _logcosh(value)
    lhs = a*value+b*logcosh
    slope = a+b*math.tanh(value)
    residual = lhs-rhs
    intermediates = (mean, variance, scale, scale_minus_one, penalty, rhs,
                     logcosh, lhs, slope, residual)
    if not all(math.isfinite(x) for x in intermediates) or slope <= 0:
        raise ArithmeticError("nonfinite intermediate or nonpositive implicit slope")
    if abs(residual) > tolerance:
        error = ArithmeticError("supplied root exceeds observed residual tolerance")
        error.diagnostics = {"residual": residual, "tolerance": tolerance,
                             "value": value, "rhs": rhs, "slope": slope}
        raise error
    weights = tuple(pi*(1.0-beta*(yi-mean)/scale) for pi, yi in zip(p, y))
    if any(x < 0 for x in weights):
        raise ArithmeticError("negative observed monotonicity weight")
    law_numerators = tuple(yi-beta*(yi-mean)**2/(2.0*scale) for yi in y)
    law_mean = math.fsum(pi*bi for pi, bi in zip(p, law_numerators))
    multiplier = seed/slope
    partials = {
        "continuations": tuple(multiplier*wi for wi in weights),
        "probability_tangent": tuple(multiplier*bi for bi in law_numerators),
        "probability_logits": tuple(multiplier*pi*(bi-law_mean)
                                    for pi, bi in zip(p, law_numerators)),
        "additive_reward": multiplier,
        "delta": multiplier*(-rho*value-lam*logcosh
                              -beta*scale_minus_one**2/(2.0*scale)),
        "rho": -multiplier*delta*value,
        "lambda": -multiplier*delta*logcosh,
        "beta": -multiplier*delta*scale_minus_one,
    }
    for item in partials.values():
        values = item if isinstance(item, tuple) else (item,)
        if not all(math.isfinite(x) for x in values):
            raise ArithmeticError("nonfinite observed partial")
    return {
        "partials": partials,
        "observed": {"mean": mean, "variance": variance, "scale": scale,
                     "law_mass": mass, "weight_mass": math.fsum(weights),
                     "root_residual": residual, "root_slope": slope,
                     "continuation_atoms": n},
        "semantics": "fixed-support real-model local VJP at supplied forward node",
        "root_was_solved_here": False,
        "numerical_error_certificate": False,
        "calibration_or_policy_improvement_certificate": False,
    }
