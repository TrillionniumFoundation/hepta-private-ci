"""Closed-form and vertex references; does not import the tested helper."""
from fractions import Fraction as Q


def two_atom_reference(weights, increments, utilities):
    W = weights[0] + weights[1]
    q, p = weights[0] / W, weights[1] / W
    d = increments[1] - increments[0]
    return {
        "probabilities": (q, p),
        "mean_increment": increments[0] + p * d,
        "covariance": p * q * d * d,
        "centered_atoms": (-p * q * d, p * q * d),
        "mean_utility": q * utilities[0] + p * utilities[1],
        "z": (utilities[1] - utilities[0]) / d,
    }


def two_constant_cubic_steps(gap):
    # Independent exact roots of (1+rho)y=v, rho=1/20, kappa=0,
    # constant children give Z=0 even for nonzero risk amplitude.
    first = gap / (1 + Q(1, 20))
    second = first / (1 + Q(1, 20))
    return {"first": first, "second": second}


def physical_mixture_reference():
    reference = Q(1, 2) * Q(1, 4) + Q(1, 2) * Q(1)
    actual = Q(2, 5) * Q(3, 10) + Q(3, 5) * Q(21, 20)
    return {"reference": reference, "actual": actual,
            "difference": abs(actual - reference)}


def floor_vertices(moments):
    vertices = []
    for selected in range(3):
        pi = tuple(Q(7, 8) if i == selected else Q(1, 16) for i in range(3))
        vertices.append({"pi": pi, "moment": sum(
            (pi[i] * moments[i] for i in range(3)), Q())})
    return {"vertices": tuple(vertices),
            "minimum_moment": min(v["moment"] for v in vertices)}
