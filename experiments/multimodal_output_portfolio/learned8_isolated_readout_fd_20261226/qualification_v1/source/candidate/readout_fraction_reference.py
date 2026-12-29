"""Independent exact-real reference from explicit stored F64 input words.

Uses no candidate readout/composition/VJP function. Binary64 outputs of the
candidate are compared with this rational expression only within an announced
rounding tolerance; this does not differentiate an IEEE rounding operation.
"""
from fractions import Fraction as Q


def _q(value):
    return Q.from_float(float(value))


def evaluate(boundary, active, age, escape, potentials, mixtures, cotangent,
             active_weights, age_weights, low, span):
    n = len(boundary)
    phi = tuple(tuple(tuple(_q(v) for v in cell) for cell in feature)
                for feature in potentials)
    lam = tuple(_q(v) for v in mixtures)
    wa = tuple(_q(v) for v in active_weights)
    wg = tuple(_q(v) for v in age_weights)
    coeff = wa + wg + (Q(1),)
    masses = tuple(tuple(tuple(_q(v) for v in active[i][c])
                         + tuple(_q(v) for v in age[i][c])
                         + (_q(escape[i][c]),) for c in range(8)) for i in range(n))
    old = tuple(tuple(2 * sum((coeff[k] * masses[i][j][k] for k in range(49)), Q()) - 1
                      for j in range(8)) for i in range(n))
    learned = tuple(tuple(sum((phi[j][c][k] * masses[i][c][k]
                        for c in range(8) for k in range(49)), Q()) / 8
                          for j in range(8)) for i in range(n))
    output = tuple(tuple(2 * (_q(boundary[i][c]) - _q(low)) / _q(span) - 1
                         for c in range(8))
                   + tuple((1-lam[j]) * old[i][j] + lam[j] * learned[i][j]
                           for j in range(8)) for i in range(n))
    bar = tuple(tuple(_q(v) for v in row) for row in cotangent)
    boundary_bar = tuple(tuple(2 * bar[i][c] / _q(span) for c in range(8)) for i in range(n))
    mass_bar = tuple(tuple(tuple(2 * (1-lam[c]) * bar[i][8+c] * coeff[k]
                           + sum((bar[i][8+j] * lam[j] * phi[j][c][k] / 8
                                  for j in range(8)), Q())
                                for k in range(49)) for c in range(8)) for i in range(n))
    potentials_bar = tuple(tuple(tuple(sum((bar[i][8+j] * lam[j] * masses[i][c][k] / 8
                                           for i in range(n)), Q())
                                      for k in range(49)) for c in range(8)) for j in range(8))
    mixtures_bar = tuple(sum((bar[i][8+j] * (learned[i][j]-old[i][j]) for i in range(n)), Q())
                         for j in range(8))
    return {"output": output, "learned": learned, "legacy_last8": old,
            "boundary_bar": boundary_bar, "mass_bar": mass_bar,
            "potentials_bar": potentials_bar, "mix_bar": mixtures_bar,
            "scope": "Exact real polynomial/affine expression in saved F64 words; no IEEE graph enclosure."}
