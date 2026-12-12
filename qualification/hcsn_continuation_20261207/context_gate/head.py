"""A declared observable-context interaction, with a raw-feature slope bound."""
from fractions import Fraction
import numpy as np

RAW_BUDGET = 1000.
COEFFICIENT_BUDGET = RAW_BUDGET / np.sqrt(2.)


def expand(features, query, raw_center):
    if features.dtype != np.float32 or raw_center.dtype != np.float32:
        raise TypeError('FP32 frozen features and center required')
    q = np.asarray(query, dtype=np.float32)
    if q.shape != features.shape[:-1] or not np.isfinite(q).all() or np.any(abs(q) > 1):
        raise ValueError('observable query must have matching shape and lie in [-1,1]')
    z = features - raw_center
    return np.concatenate((z, q[..., None]*z, q[..., None]), axis=-1)


def exact_squared_norm(values):
    return sum((Fraction(float(v))**2 for v in values), Fraction(0))


def check_budget(weights):
    if weights.shape != (50,) or weights.dtype != np.float32 or not np.isfinite(weights).all():
        raise ValueError('expected 49 finite FP32 slopes and one intercept')
    limit = Fraction(1000000)
    slopes = weights[:-1]
    # Avoid comparing with a floating approximation of B/sqrt(2).
    if 2*exact_squared_norm(slopes) > limit:
        raise ArithmeticError('exact rational coefficient budget exceeded')
    first = [Fraction(float(v)) for v in slopes[:24]]
    gate = [Fraction(float(v)) for v in slopes[24:48]]
    endpoint = [sum(((a+sign*b)**2 for a, b in zip(first, gate)), Fraction(0))
                for sign in (-1, 1)]
    if max(endpoint) > limit:
        raise ArithmeticError('exact conditional raw-feature slope budget exceeded')
    return {'coefficient_norm': float(np.sqrt(float(exact_squared_norm(slopes)))),
            'conditional_raw_slope_max': float(np.sqrt(float(max(endpoint)))),
            'exact_rational_budget_pass': True}


def predict(features, query, raw_center, center, weights):
    return (expand(features, query, raw_center)-center)@weights[:-1]+weights[-1]


def qualify():
    rng = np.random.default_rng(890097)
    x = rng.normal(size=(11, 24)).astype(np.float32)
    center = rng.normal(size=24).astype(np.float32)
    q = rng.choice([-1., 1.], 11).astype(np.float32)
    z = expand(x, q, center)
    if not np.array_equal(z[:, :24], x-center) or not np.array_equal(z[:, 24:48], q[:, None]*(x-center)):
        raise AssertionError('context interaction mismatch')
    weights = np.r_[rng.normal(size=49), 0.].astype(np.float32)
    budget = check_budget(weights)
    # The mathematical FP32-coefficient function has this exact conditional slope.
    for sign in (-1., 1.):
        slope = weights[:24].astype(float)+sign*weights[24:48].astype(float)
        if np.linalg.norm(slope) > RAW_BUDGET:
            raise AssertionError('conditional slope bound failed')
    bad = weights.copy()
    bad[0] = 1001.
    try:
        check_budget(bad)
    except ArithmeticError:
        rejected = True
    else:
        raise AssertionError('invalid head accepted')
    return {'passed': True, 'observable_context_expansion': True,
            'oversized_head_rejected': rejected, **budget,
            'scope': 'Algebra and exact serialized slopes; not an encoder or population guarantee'}
