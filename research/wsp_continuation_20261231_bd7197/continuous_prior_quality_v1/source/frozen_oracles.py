"""Unchanged existing independent oracle functions; derived source identity is checked in prepare."""
from fractions import Fraction
import numpy as np

def oracle_step(q, observation, cursor, hazard):
    prior = q if cursor == 0 else hazard + (1-2*hazard)*q
    forecast = Fraction(1, 5) + Fraction(3, 5)*prior
    q = (Fraction(4, 5)*prior/forecast if observation == 1
         else Fraction(1, 5)*prior/(1-forecast))
    if not Fraction(1, 29) <= q <= Fraction(28, 29) or q.denominator.bit_length() > 342:
        raise ValueError("exact oracle bound")
    return forecast, q


def decode(path):
    with np.load(path, allow_pickle=False) as archive:
        return {k: archive[k].astype(np.float64) for k in
                ("prior", "transition", "emission", "readout", "regime_prior", "reset")}


def reference_step(weights, joint, observation, cursor):
    if cursor:
        rho = float(weights["reset"][0])
        pi = weights["regime_prior"]/weights["regime_prior"].sum()
        joint = (1-rho)*joint + rho*pi[:, None]*joint.sum(axis=0)[None, :]
        joint = np.einsum("kij,kj->ki", weights["transition"], joint)
    forecast = float((joint*weights["emission"][:, 1, :]).sum())
    result = joint*weights["emission"][:, (observation+1)//2, :]
    result = result/result.sum()
    return forecast, result


def integer_oracle(masses, observation, cursor, denominator):
    plus, minus = masses
    if cursor:
        plus, minus = ((denominator-1)*plus+minus, plus+(denominator-1)*minus)
    forecast = Fraction(4*plus+minus, 5*(plus+minus))
    plus, minus = ((4*plus, minus) if observation == 1 else (plus, 4*minus))
    return forecast, Fraction(plus, plus+minus), (plus, minus)

