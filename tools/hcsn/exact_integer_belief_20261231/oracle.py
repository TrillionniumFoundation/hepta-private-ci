"""Independent normalized Fraction matrix filter of the original F32 model.

This module does not import the integer codec or its update operation. It
retains a normalized rational joint and applies the full T and E arrays.
"""
from fractions import Fraction as F


def initial(model):
    values = tuple(F.from_float(float(value)) for value in model.prior.ravel())
    return tuple(value/sum(values) for value in values)


def step(model, joint, cursor, observation):
    k = len(model.prior)
    if (type(joint) is not tuple or len(joint) != 2*k or any(type(value) is not F or value <= 0 for value in joint)
            or sum(joint) != 1 or type(cursor) is not int or cursor < 0
            or type(observation) is not int or observation not in (-1, 1)):
        raise ValueError("normalized positive rational joint and explicit clock/observation required")
    values = []
    for index in range(k):
        for new in (0, 1):
            forecast = sum((F.from_float(float(model.transition[index, new, old]))*joint[2*index+old]
                            for old in (0, 1)), F(0)) if cursor else joint[2*index+new]
            values.append(forecast*F.from_float(float(model.emission[index, (observation+1)//2, new])))
    normalizer = sum(values, F(0))
    if normalizer <= 0:
        raise ArithmeticError("positive model produced nonpositive evidence")
    return tuple(value/normalizer for value in values), normalizer
