"""Exact paired-half laws; no RNG, model, data or executable work at import."""
from fractions import Fraction as Q
from math import comb

PROFILES = ("affine", "quadratic", "cubic", "reciprocal", "entropic")
PARAMETERS = (Q(1, 4), Q(1, 2), Q(3, 4))
R = Q(3, 8)
PLAN = dict(cases=154, atoms=1840, checks=835, level_cases=75, cap_cases=75,
            counterexamples=4, model_calls=0, dataset_reads=0, random_draws=0,
            optimizer_updates=0, native_calls=0)


def transform(name, m, n):
    if name == "affine":
        return n
    if name == "quadratic":
        return 2 * m * n
    if name == "cubic":
        return 3 * m * m * n
    if name == "reciprocal":
        return -n / (m * m)
    if name == "entropic":
        return -n / m
    raise ValueError("Unknown fixed profile")


def metadata(name, p):
    if name not in PROFILES or p not in PARAMETERS:
        raise ValueError("Outside the frozen finite qualification")
    shift = int(name in ("reciprocal", "entropic"))
    hessian = dict(affine=Q(0), quadratic=Q(2), cubic=6 / p + 6,
                   reciprocal=6 / p + 4, entropic=2 / p + 2)[name]
    multiplier = 2 if name == "quadratic" else 3 if name == "cubic" else 1
    second, fourth = Q(0), Q(0)
    for value, mass in ((0, 1 - p), (1, p)):
        squared = (value - p) ** 2 + (Q(value) / p - 1) ** 2
        second += mass * squared
        fourth += mass * squared * squared
    return dict(shift=shift, mean_z=shift + p, mean_g=Q(1), M=hessian,
                m2=second, m4=fourth, base_second_bound=(multiplier / p) ** 2)


def binomial(n, k, p):
    return comb(n, k) * p ** k * (1 - p) ** (n - k)


def level_atoms(name, p, level):
    if type(level) is not int or not 0 <= level <= 4:
        raise ValueError("Only declared levels 0..4")
    shift = metadata(name, p)["shift"]
    if level == 0:
        for k in (0, 1):
            z, g = shift + Q(k), Q(k) / p
            fine = transform(name, z, g)
            yield dict(level=0, samples=1, counts=[k], probability=binomial(1, k, p),
                       mean_z=z, mean_g=g, fine=fine, coarse=None, delta=fine)
        return
    half, size = 1 << (level - 1), 1 << level
    for first in range(half + 1):
        for second in range(half + 1):
            az, ag = shift + Q(first, half), Q(first, half) / p
            bz, bg = shift + Q(second, half), Q(second, half) / p
            z, g = (az + bz) / 2, (ag + bg) / 2
            fine = transform(name, z, g)
            coarse = (transform(name, az, ag) + transform(name, bz, bg)) / 2
            yield dict(level=level, samples=size, counts=[first, second],
                       probability=binomial(half, first, p) * binomial(half, second, p),
                       mean_z=z, mean_g=g, fine=fine, coarse=coarse, delta=fine - coarse)
