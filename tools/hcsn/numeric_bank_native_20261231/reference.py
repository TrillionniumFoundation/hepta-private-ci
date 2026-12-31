"""Separate exact-rational oracle for the zero-redraw integer step; no fallback."""
from fractions import Fraction as F
import struct

D, Q = 1 << 16, 1 << 30


def floor(value):
    return value.numerator//value.denominator


def reference_step(config, state, observed):
    if len(config) < 12 or len(state) < 12 or type(observed) is not int or observed not in (0, 1):
        return 10, state
    k, rho = struct.unpack_from("<II", config, 4)
    sk, cursor = struct.unpack_from("<II", state, 4)
    if (config[:4] != b"RQ16" or state[:4] != b"RQ30" or k != sk or not 1 <= k <= 64
            or len(config) != 12+8*k or len(state) != 12+8*k):
        return 10, state
    if cursor == 0xffffffff:
        return 13, state
    channels = [struct.unpack_from("<II", config, 12+8*i) for i in range(k)]
    pairs = [struct.unpack_from("<II", state, 12+8*i) for i in range(k)]
    if rho != 0:
        raise ValueError("this independent oracle admits only the declared zero-redraw profile")
    if any(not 0 < p < D or h > D//2 for p, h in channels):
        return 11, state
    if any(value > Q for pair in pairs for value in pair) or sum(sum(pair) for pair in pairs) > Q:
        return 11, state
    masses = []
    for (p_integer, h_integer), (positive, negative) in zip(channels, pairs):
        p, h = F(p_integer, D), F(h_integer, D)
        old = (positive, negative)
        if cursor:
            positive = floor((1-h)*old[0]+h*old[1])
            negative = floor(h*old[0]+(1-h)*old[1])
        emission = (p, 1-p) if observed else (1-p, p)
        masses.append((floor(positive*emission[0]), floor(negative*emission[1])))
    normalization = sum(sum(pair) for pair in masses)
    if normalization == 0:
        return 12, state
    encoded = [floor(F(value*Q, normalization)) for pair in masses for value in pair]
    return 0, b"RQ30"+struct.pack("<II", k, cursor+1)+struct.pack("<"+"I"*len(encoded), *encoded)
