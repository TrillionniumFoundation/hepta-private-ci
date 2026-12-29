"""Frozen polynomial input data; theta is evaluated only at zero."""
from fractions import Fraction as Q


def coeff(*values):
    return tuple(Q(v) for v in values)


def scalar_fixture():
    return {
        "weights": [coeff(1, 1), coeff(2, -1), coeff(1, 2)],
        "x": [[coeff(-1, 1)], [coeff(0, Q(1, 2))], [coeff(2, -1)]],
        "y": [[coeff(Q(7, 8), Q(-9, 8), 1)],
              [coeff(Q(-3, 8), Q(-15, 8), Q(1, 4))],
              [coeff(Q(27, 8), Q(-5, 4), 1)]],
        "duration": coeff(Q(1, 2), Q(1, 4)),
        "continuation_direction": [[Q(-1)], [Q(-2)], [Q(-1)]],
        "fee_direction": [[Q(1, 8)], [Q(-1, 8)], [Q(1, 4)]],
        "parameter_neighborhood": "abs(theta)<1/8; all raw weights and all three fees remain positive",
    }


def matrix_fixture():
    return {
        "weights": [coeff(1, 1), coeff(2, -1), coeff(1, 2), coeff(3, -1)],
        "x": [[coeff(-1, 1), coeff(0, 0, 1)],
              [coeff(0, Q(1, 2)), coeff(1, -1)],
              [coeff(2, -1), coeff(-1, Q(1, 3))],
              [coeff(1, Q(1, 4)), coeff(2, 1)]],
        "y": [[coeff(Q(7, 8), Q(-17, 16), 2), coeff(Q(-1, 4), Q(17, 8), -1, 1)],
              [coeff(Q(5, 8), Q(-23, 8), Q(1, 4)), coeff(Q(-1, 8), Q(23, 16), Q(-1, 2))],
              [coeff(Q(19, 8), Q(-11, 12), 1), coeff(Q(-19, 8), Q(35, 48), Q(-1, 3))],
              [coeff(Q(11, 4), Q(33, 16), Q(1, 16)), coeff(Q(3, 2), Q(35, 8), Q(1, 4))]],
        "seed_Z": [[Q(2), Q(-1)], [Q(3), Q(1, 2)]],
        "seed_mu": [Q(1, 3), Q(-2, 5)],
        "seed_nu": [Q(2, 7), Q(3, 11)],
        "parameter_neighborhood": "abs(theta)<1/8; positive raw weights; two-dimensional centered support spans R^2 at zero",
    }


def value_direction(polynomials):
    return ([p[0] for p in polynomials],
            [p[1] if len(p) > 1 else Q(0) for p in polynomials])


def at_zero(fixture):
    weights, dweights = value_direction(fixture["weights"])
    x, dx, y, dy = [], [], [], []
    for row in fixture["x"]:
        v, d = value_direction(row)
        x.append(v)
        dx.append(d)
    for row in fixture["y"]:
        v, d = value_direction(row)
        y.append(v)
        dy.append(d)
    return weights, x, y, dweights, dx, dy
