"""Exact finite-time mixture kernels for the analytic Gaussian field family.

The kernel removes stochastic time-discretization error. Binary64 arithmetic
and pseudorandom sampling remain numerical operations. It does not return a
strong path driven by a caller-supplied Brownian realization.
"""

import math
import numbers

import numpy as np

from gaussian_decoupling_field import GaussianField


def transition_mixture(field, start, end, inputs):
    if not isinstance(field, GaussianField):
        raise TypeError('unsupported transition field')
    if isinstance(end, (bool, np.bool_)) or not isinstance(end, numbers.Real):
        raise ValueError('end must be a real time')
    end = float(end)
    if not math.isfinite(end) or end > field.horizon:
        raise ValueError('end must belong to [start, T]')
    x, width, p, _ = field._state(start, inputs)
    if end < start:
        raise ValueError('transition time cannot decrease')
    elapsed_variance = field.sigma**2 * (end - start)
    width_end = field.ell2 + field.sigma**2 * (field.horizon - end)
    variance = elapsed_variance * (width_end / width)
    if end > start and (not math.isfinite(variance) or variance <= 0):
        raise ValueError('positive transition variance is not representable')
    fraction = elapsed_variance / width
    means = x[:, None, :] + fraction * (field.centers[None, :, :] - x[:, None, :])
    expectation = np.einsum('nk,nkd->nd', p, means)
    if not np.isfinite(means).all() or not np.isfinite(expectation).all():
        raise ValueError('transition moments are outside the finite profile')
    return {'probabilities': p, 'component_means': means,
            'isotropic_component_variance': float(variance), 'mean': expectation}


def sample_transition(field, start, end, inputs, generator):
    """One conditional draw per input row, using an explicit NumPy generator."""
    if not isinstance(generator, np.random.Generator):
        raise TypeError('an explicit NumPy Generator is required')
    mixture = transition_mixture(field, start, end, inputs)
    means = mixture['component_means']
    if end == start:
        return means[:, 0, :].copy()
    cumulative = np.cumsum(mixture['probabilities'], axis=1)
    cumulative[:, -1] = 1.0
    indices = np.sum(generator.random(len(means))[:, None] >= cumulative, axis=1)
    selected = means[np.arange(len(means)), indices, :]
    result = selected + np.sqrt(mixture['isotropic_component_variance']) * generator.normal(
        size=selected.shape)
    if not np.isfinite(result).all():
        raise ValueError('sample is outside the finite profile')
    return result
