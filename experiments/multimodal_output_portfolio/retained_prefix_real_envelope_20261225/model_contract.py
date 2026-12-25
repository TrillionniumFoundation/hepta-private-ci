"""Finite real-tail object: fixed actual prefix, exact real continuation/head."""
from dataclasses import dataclass
from fractions import Fraction as F

PROFILE = 'hepta.retained-actual-prefix.real-dynamics-envelope.v1.cap40'
VISIBLE = tuple(i for i in range(64) if (i//8+i%8) % 2 == 0)
MISSING = tuple(i for i in range(64) if i not in VISIBLE)
ETA, FLOOR, INTERIOR = F(4), F(1, 16), F(13, 16)


def dyadic_word(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError('An unsigned binary64 word is required')
    sign, exponent, tail = word >> 63, (word >> 52) & 2047, word & ((1 << 52)-1)
    if exponent == 2047:
        raise ValueError('Nonfinite binary64 words are outside the real profile')
    significand = tail if exponent == 0 else (1 << 52)+tail
    power = -1074 if exponent == 0 else exponent-1075
    value = F(significand << power) if power >= 0 else F(significand, 1 << -power)
    return -value if sign else value


LOW = dyadic_word(0xbfdccccccccccccd)
SPAN = dyadic_word(0x3fd999999999999a)
DT = dyadic_word(0x3f8999999999999a)
RELAXATION = F(3, 2)
PRICE = dyadic_word(0x3f40624dd2f1a9fc)
MARGIN = dyadic_word(0x3ddb7cdfd9d7bdbb)
KAPPA = DT*RELAXATION


@dataclass(frozen=True)
class Context:
    observed: tuple
    boundary: tuple
    encoded: tuple
    labels: tuple
    targets: tuple
    alpha: tuple
    raw_probability_sum: F


@dataclass(frozen=True)
class FrozenHead:
    head_w: tuple
    head_b: tuple
    actor_w: tuple
    actor_b: tuple
