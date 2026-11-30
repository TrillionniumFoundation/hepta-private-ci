"""Precompute normalized uniformization weights for the archived reference contract."""
from math import ceil, log, log1p

import numpy as np

from directed_response import gain_function


def reference_kernel(gamma, relative_operator_tolerance=5e-4, panels=2048):
    """Return the hop coefficients, with all high residues collected at the last hop.

    The analytic tolerance applies to exact Fourier samples. Finite quadrature and
    floating-point errors are tracked separately in the verification program.
    """
    if not (np.isfinite(gamma) and gamma > 0 and 0 < relative_operator_tolerance < 1):
        raise ValueError("gamma must be positive and the tolerance between zero and one")
    # graph_tail_interval.py certifies f(-.06)/f(0)<4 for this single contract.
    degree = ceil(log(8 / relative_operator_tolerance) / log1p(.06 / gamma))
    count = 1 << ((2 * (degree + 1) - 1).bit_length())
    f = gain_function(panels)
    f0 = f(0)
    phase = np.exp(2j * np.pi * np.arange(count) / count)
    samples = np.array([f(gamma * (1 - z)) / f0 for z in phase])
    masses = np.fft.fft(samples) / count
    if np.max(abs(masses.imag)) > 2e-11 or masses.real.min() < -2e-11:
        raise ArithmeticError("complex roundoff or negative Fourier mass outside tolerance")
    early = np.maximum(masses.real[:degree], 0.)
    tail = 1 - early.sum()
    if not 0 <= tail <= 1:
        raise ArithmeticError("invalid residual probability")
    return dict(gamma=float(gamma), static_gain=float(f0), degree=degree, fourier_samples=count,
                quadrature_panels=panels, coefficients=np.append(early, tail).tolist(),
                analytic_relative_operator_bound=float(8*np.exp(-degree*log1p(.06/gamma))),
                fourier_alias_mass_bound=float(4*np.exp(-count*log1p(.06/gamma))))


def shorten_for_mixing(spec, block, contraction_bound, tolerance):
    """Compress a kernel when every admitted P satisfies tau(P**block) <= given bound."""
    if block < 1 or int(block) != block or not 0 <= contraction_bound <= 1:
        raise ValueError("a positive block length and a valid contraction upper bound are required")
    base = spec["analytic_relative_operator_bound"]
    if tolerance < base:
        raise ValueError("base kernel tolerance exceeds requested compressed tolerance")
    weights = np.asarray(spec["coefficients"])
    tails = np.cumsum(weights[::-1])[::-1]
    for degree in range(len(weights)):
        remainder = tails[degree + 1] if degree + 1 < len(weights) else 0.
        error = base + 2 * remainder * contraction_bound ** (degree // block)
        if error <= tolerance:
            compressed = np.r_[weights[:degree], tails[degree]]
            return dict(spec, degree=degree, coefficients=compressed.tolist(),
                        analytic_relative_operator_bound=float(error), mixing_block=block,
                        required_mixing_upper_bound=contraction_bound)
    raise ArithmeticError("the unchanged kernel should have passed")
