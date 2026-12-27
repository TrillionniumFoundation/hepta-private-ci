"""CPU-authored two-phase temporal primitives with distinct event semantics.

Row probabilities start at (not_ready, ready) = (1-a, a). Rates are fixed
within an interval and use inverse internal time, not physical seconds.
No fitted weights, gradients, language model or general QVI solver is used.
"""
import numpy as np

SCHEMA = "hepta.hcsn.direct-phase-primitives.v1"
LIMIT = 1e6
SOURCE = ("https://github.com/TrillionniumFoundation/hepta-private-ci/blob/"
          "143a05e75e0c2bc3bb2b7d23196316dff5968eb0/"
          "tools/hcsn/rsi_stem_20261227/model.py")


def _inputs(alpha, hit, initial_ready, time):
    values = []
    for value in (alpha, hit, initial_ready, time):
        raw = np.asarray(value)
        if raw.dtype.kind not in "fiu" or raw.size == 0:
            raise ValueError("parameters must be nonempty real numeric values")
        array = raw.astype(np.float64, copy=False)
        if not np.isfinite(array).all() or np.any(array < 0):
            raise ValueError("parameters must be finite and nonnegative")
        values.append(array)
    if np.any(values[2] > 1) or any(np.any(values[i] > LIMIT) for i in (0, 1, 3)):
        raise ValueError("ready must be in [0,1]; rates and time must be <= 1e6")
    return np.broadcast_arrays(*values)


def _phi(z):
    return np.divide(-np.expm1(-z), z, out=np.ones_like(z), where=z != 0)


def _one_minus_phi(z):
    series = z * (1/2 + z * (-1/6 + z * (1/24 + z * (-1/120 + z/720))))
    return np.where(z < 1e-3, series, 1 - _phi(z))


def _erlang2_cdf(z):
    series = z*z * (1/2 + z * (-1/3 + z * (1/8 + z * (-1/30 + z/144))))
    return np.where(z < 1e-3, series, -np.expm1(-z) - z * np.exp(-z))


def first_hit(alpha, hit, initial_ready, time):
    """Transient Q=[[-alpha,alpha],[0,-hit]]; hit is absorbing here.

    Equal rates use the continuous Erlang limit; zero rates retain mass.
    First-hit CDF uses cancellation-resistant expressions at short times.
    """
    alpha, hit, a, time = _inputs(alpha, hit, initial_ready, time)
    z, gap = np.minimum(alpha, hit) * time, np.abs(alpha - hit) * time
    two_phase_cdf = _erlang2_cdf(z) + z * np.exp(-z) * _one_minus_phi(gap)
    cdf = a * (-np.expm1(-hit*time)) + (1-a) * two_phase_cdf
    p0 = (1-a) * np.exp(-alpha*time)
    p1 = a * np.exp(-hit*time) + (1-a) * alpha*time * np.exp(-z) * _phi(gap)
    return dict(survival=p0+p1, first_hit_cdf=cdf,
                transient_probabilities=np.stack((p0, p1), axis=-1))


def renewal(alpha, hit, initial_ready, time):
    """Qr=[[-alpha,alpha],[hit,-hit]]; every hit resets to not_ready.

    Expected renewal count may exceed one; it is not a hit probability.
    Endpoint ready probability is not first-hit CDF or event count.
    """
    alpha, hit, a, time = _inputs(alpha, hit, initial_ready, time)
    rate = alpha + hit
    equilibrium = np.divide(alpha, rate, out=np.zeros_like(rate), where=rate != 0)
    z = rate * time
    ready = a * np.exp(-z) + equilibrium * (-np.expm1(-z))
    count = hit * time * (a * _phi(z) + equilibrium * _one_minus_phi(z))
    return dict(endpoint_ready=ready, expected_renewal_count=count,
                endpoint_probabilities=np.stack((1-ready, ready), axis=-1))


def first_hit_mean(alpha, hit, initial_ready):
    """Unconditional first-hit mean; infinity includes non-hitting mass."""
    alpha, hit, a, _ = _inputs(alpha, hit, initial_ready, 0)
    with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
        delay = np.divide(1-a, alpha, out=np.full_like(alpha, np.inf), where=alpha != 0)
        delay = np.where(a == 1, 0, delay)
        return delay + np.divide(1, hit, out=np.full_like(hit, np.inf), where=hit != 0)


def invert_hit_from_mean(mean, alpha, initial_ready, hit_bounds=(0.0, 1.0)):
    """Identify hit from one finite mean ONLY with alpha and a fixed.

    Reject unreachable or unidentifiable boundaries. This is a direct scalar
    moment inversion, not inversion of an unknown multidimensional field.
    """
    if len(hit_bounds) != 2:
        raise ValueError("hit_bounds must contain lower and upper limits")
    lo, hi = hit_bounds
    for value in (mean, alpha, initial_ready, lo, hi):
        raw = np.asarray(value)
        if raw.ndim or raw.dtype.kind not in "fiu" or not np.isfinite(raw):
            raise ValueError("moment inversion requires finite real scalar inputs")
    mean, alpha, a, lo, hi = map(float, (mean, alpha, initial_ready, lo, hi))
    _inputs(alpha, lo, a, 0)
    _inputs(alpha, hi, a, 0)
    if lo > hi or hi == 0 or mean <= 0:
        raise ValueError("no admissible positive hit rate for this finite mean")
    if alpha == 0 and a != 1:
        raise ValueError("non-hitting mass makes every unconditional mean infinite")
    delay = 0.0 if a == 1 else (1-a)/alpha
    minimum = delay + 1/hi
    maximum = delay + 1/lo if lo else np.inf
    remaining = mean - delay
    if not minimum <= mean <= maximum or remaining <= 0:
        raise ValueError("mean is outside reachable or numerically distinguishable bounds")
    hit = hi if mean == minimum else lo if mean == maximum else 1/remaining
    if not lo <= hit <= hi or not np.isfinite(hit):
        raise ValueError("recovered hit rate violates the admitted bounds")
    forward = float(first_hit_mean(alpha, hit, a))
    return dict(schema=SCHEMA, target_mean=mean, alpha=alpha, initial_ready=a,
                hit=hit, hit_bounds=[lo, hi], reachable_mean_minimum=minimum,
                reachable_mean_maximum=None if lo == 0 else maximum,
                forward_mean=forward, absolute_residual=abs(forward-mean),
                identified_parameters=["hit"], fixed_parameters=["alpha", "initial_ready"],
                cpu_only=True, optimizer_steps=0, production_adoption=False)


def make_parameter_bank():
    """Six explicit fixtures, including equal rates and both zero-rate limits."""
    profiles = np.array([[.5, .25, 0], [.5, .5, 1], [.5, 1, .5],
                         [0, 0, .25], [.5, 0, .75], [0, 1, 1]], dtype=np.float64)
    alpha, hit, a = profiles.T
    q = np.zeros((len(profiles), 2, 2), dtype=np.float64)
    q[:, 0, 0], q[:, 0, 1], q[:, 1, 1] = -alpha, alpha, -hit
    qr = q.copy()
    qr[:, 1, 0] = hit
    return dict(schema=SCHEMA, profiles=profiles, first_hit_generators=q,
                renewal_generators=qr, initial_probabilities=np.stack((1-a, a), axis=-1),
                metadata=dict(profile_columns=["alpha", "hit", "initial_ready"],
                    units=dict(alpha="inverse_internal_time", hit="inverse_internal_time",
                               time="internal_time", expected_renewal_count="count"),
                    state_order=["not_ready", "ready"], state_convention="row_probability",
                    construction="literal_cpu_parameter_program", source=SOURCE,
                    source_scope="ready-state recovery rate 0.5; chosen hit channels in [0,1]",
                    formulas_scope="homogeneous two-state renewal and absorbing first-event models",
                    optimizer_steps=0, training_examples=0, gpu_weight_updates=0,
                    advisory=True, production_adoption=False, effect_authority="none",
                    boundary_mean_identifies_all_rates=False, general_qvi_claim=False,
                    raw_language_or_foundation_capability_claim=False))
