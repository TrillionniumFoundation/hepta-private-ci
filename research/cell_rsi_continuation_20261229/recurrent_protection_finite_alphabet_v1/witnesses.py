"""Exact dyadic examples; none is presented as an actual HCSN parameter fit."""

from fractions import Fraction as Q

from .reference import make_system


def mixed_sequence_counterexample(*, tiny_feature=False):
    # Both fast maps contract in max norm and keep x in [0,1], y in [0,1/2].
    a = ((Q(1, 2), 0, Q(1, 2)), (0, Q(1, 2), 0), (0, 0, 1))
    b = ((Q(1, 2), 0, 0), (Q(1, 4), Q(1, 2), 0), (0, 0, 1))
    scale = Q(1, 2**60) if tiny_feature else Q(1)
    c = ((0, scale, 0), (0, 0, 1))
    return make_system({"a": (a, c), "b": (b, c)}, (0, 0, 1))


def common_invariant_positive():
    # Every reachable state has y=2x; both symbol-dependent feature maps keep it.
    a = ((Q(1, 2), 0, Q(1, 8)), (0, Q(1, 2), Q(1, 4)), (0, 0, 1))
    b = ((Q(1, 4), 0, Q(1, 4)), (0, Q(1, 4), Q(1, 2)), (0, 0, 1))
    ca = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    cb = ((2, 0, Q(1, 8)), (0, 2, Q(1, 4)), (0, 0, 1))
    return make_system({"a": (a, ca), "b": (b, cb)}, (0, 0, 1))


def singular_post_token_example():
    return make_system({"a": (((0, 0), (0, 1)), ((1, 0), (0, 1)))}, (1, 1))


def symbol_dependent_feature_example():
    identity = ((1, 0), (0, 1))
    shifted = ((1, 1), (0, 1))
    return make_system({"a": (identity, identity), "b": (identity, shifted)}, (0, 1))
