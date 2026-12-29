"""Exact input conversion and independent arbitrary-precision integer oracle."""
from fractions import Fraction
import itertools
import json
import math
from pathlib import Path
import struct

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
P = json.loads((HERE/'PARAMETERS.json').read_text())
S, D, W, B = P['input_scale'], P['weight_denominator'], tuple(P['integer_weights']), P['integer_bias']
REJECT = (1 << 64)-1
INPUT = struct.Struct('<QIIIIQqQ')
REQUEST = struct.Struct('<qqq')
RETURN = struct.Struct('<Q')


def nearest_even(value):
    value = Fraction(value)
    whole, remainder = divmod(value.numerator, value.denominator)
    if 2*remainder > value.denominator or (2*remainder == value.denominator and whole % 2):
        whole += 1
    return whole


def from_bits(bits):
    if type(bits) is not int or not 0 <= bits < (1 << 32):
        raise ValueError('exact u32 F32 encoding required')
    value = struct.unpack('<f',struct.pack('<I',bits))[0]
    if not math.isfinite(value) or not -1 <= value <= 1:
        raise ValueError('finite F32 code in [-1,1] required')
    return Fraction(value)


def quantize(bits):
    return nearest_even(from_bits(bits)*S)


def score(words):
    if len(words) != 3 or any(type(q) is not int for q in words):
        raise ValueError('three exact integer words required')
    return sum(w*q for w,q in zip(W,words)) + B*S


def oracle(words):
    if any(not -S <= q <= S for q in words):
        return REJECT
    return int(score(words) >= 0)


def probes():
    axis = (-S,-S//2,0,S//2,S)
    rows = set(itertools.product(axis,repeat=3))
    for q0,q1 in itertools.product(axis,repeat=2):
        edge = -(W[0]*q0+W[1]*q1+B*S)//W[2]
        for q2 in (edge-1,edge,edge+1):
            if -S <= q2 <= S:
                rows.add((q0,q1,q2))
    for index in range(3):
        for value in (-S-1,-S,S,S+1,-(1 << 63),(1 << 63)-1):
            row=[0,0,0]
            row[index]=value
            rows.add(tuple(row))
    return sorted(rows)


def pin(path):
    import hashlib
    raw=Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
