"""Cubic clock profile with one Bernoulli evaluation for a pair of rates."""
import numpy as np

from positive_taylor import forward as propagate
from operators import PhysicalNetwork, bernoulli, reference


def bernoulli_pair(pe):
    magnitude = abs(pe)
    low = bernoulli(magnitude)
    high = low + magnitude
    positive = pe >= 0
    return np.where(positive, high, low), np.where(positive, low, high)


def paired_rate_function(model):
    if model.dtype != np.dtype(np.float64):
        raise TypeError("paired rates require the declared FP64 profile")
    diffusion, top, dx = np.float64(reference.DIFFUSION), np.float64(reference.TOP), model.geo["dx"]
    reference_drive, ratio = np.float64(reference.REFERENCE), diffusion/top
    scale, force = diffusion/(dx*dx), model.geo["force"]

    def rates(u):
        pe = (reference_drive-ratio*u[..., None]-force)*dx/diffusion
        up, down = bernoulli_pair(pe)
        up *= scale
        down *= scale
        up[..., -1] = 0
        return up, down

    return rates


class PairedRateNetwork(PhysicalNetwork):
    """The original legacy step/forward with only its rate evaluator replaced."""
    def __init__(self, frozen_model):
        self.__dict__.update(frozen_model.__dict__)
        self._paired_rates = paired_rate_function(frozen_model)

    def rates(self, u):
        return self._paired_rates(u)


def forward(model, params, x):
    run = propagate(model, params, x, full_order=3,
                    rate_function=None if model.arm == "tanh" else paired_rate_function(model))
    run["rate_profile"] = "one_positive_bernoulli_and_nonnegative_sum"
    return run
