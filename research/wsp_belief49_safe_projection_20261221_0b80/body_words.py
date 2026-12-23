"""Actual serialized Belief49 edits with byte protection of the other147 words."""
import math
import struct
from dyadic_exact import body_words

MUTABLE = (*range(144, 192), 195)
PROTECTED = tuple(i for i in range(196) if i not in MUTABLE)
ALPHAS = (1., 1.-2.**-40, .5, 0.)


def delta(parent, candidate, arithmetic):
    p, c = body_words(parent, arithmetic), body_words(candidate, arithmetic)
    if any(parent[8*i:8*i+8] != candidate[8*i:8*i+8] for i in PROTECTED):
        raise ValueError('protected Continuation word changed')
    return [arithmetic.sub(c[i], p[i]) for i in MUTABLE]


def emit(parent, point, alpha):
    if type(parent) is not bytes or len(parent) != 1568 or len(point) != 49:
        raise ValueError('whole196 parent and49 proposal')
    if alpha not in ALPHAS:
        raise ValueError('fixed alpha axis')
    if alpha == 0.:
        return parent
    body = bytearray(parent)
    for coordinate, index in enumerate(MUTABLE):
        origin = struct.unpack('<d', parent[8*index:8*index+8])[0]
        scaled = alpha*point[coordinate]
        changed = origin+scaled
        if not math.isfinite(changed):
            raise ValueError('finite separately multiplied and added parameter')
        body[8*index:8*index+8] = struct.pack('<d', changed)
    return bytes(body)
