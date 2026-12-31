"""Inputs fixed before any execution; no dataset or adaptive case search."""

from fractions import Fraction as F

from .model import readout


def specifications():
    p0, p1 = (F(1, 2), F(1, 4), F(1, 4)), (F(1, 4), F(1, 2), F(1, 4))
    product = tuple(a*b for a in p0 for b in p1)
    inherited = (F(1, 32), F(-1, 32), F(1, 64), F(-1, 64),
                 F(1, 64), F(-1, 64), F(1, 32), F(-1, 32))
    cross = (F(), F(), F(1, 16), F(), F(), F(-1, 16), F(), F())
    correlated = (F(1, 4), F(1, 4), F(), F(), F(1, 4), F(), F(), F(), F(1, 4))
    return (
        {"name": "independent_product", "weights": (F(),)*8, "initial": product, "time": F(2)},
        {"name": "inherited_instantaneous_coupling", "weights": inherited, "initial": product, "time": F(2)},
        {"name": "cross_channel_coupling", "weights": cross, "initial": product, "time": F(1, 8)},
        {"name": "correlated_initial_independent_rates", "weights": (F(),)*8, "initial": correlated, "time": F(1, 4)},
    )


def payoffs():
    c = readout()
    return {
        "call_average": tuple((c[i][0]+c[j][0])/2 for i in range(3) for j in range(3)),
        "put_product": tuple(c[i][1]*c[j][1] for i in range(3) for j in range(3)),
        "both_recovery": tuple(F(i == 2 and j == 2) for i in range(3) for j in range(3)),
        "zero": (F(),)*9,
        "one": (F(1),)*9,
    }
