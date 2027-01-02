"""Exact bounded D5 causal action codec/reference; no learning or execution.

Histories are the lexicographic five-bit words 0..31, with 0=-1 and 1=+1.
The output is sign/magnitude Q16, rounded to nearest with ties to even.
Rounding to either unit action is refused, never clipped.
"""
from fractions import Fraction
import struct

D5, Q, ACTION_Q = 7372800, 1 << 24, 1 << 16
INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES = 576, 128, 64
IN_MAGIC = int.from_bytes(b'HD5ACR00', 'little')
OUT_MAGIC = int.from_bytes(b'HD5ACOUT', 'little')
DOMAIN_REFUSAL, UNIT_ACTION_REFUSAL = 0xffffffff, 0xfffffffe


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(catalog, word, depth, prefix):
    need(type(catalog) in (list, tuple) and len(catalog) == 32, '32 component rows')
    need(all(type(x) is int for x in (word, depth, prefix)), 'exact integer header')
    need(Q//4 <= word <= 3*Q//4 and 0 <= depth <= 4
         and 0 <= prefix < (1 << depth), 'parameter or causal prefix domain')
    for row in catalog:
        need(type(row) in (list, tuple) and len(row) == 2
             and all(type(x) is int and 1 <= x <= D5 for x in row), 'positive component row')
    need(sum(r[0] for r in catalog) == sum(r[1] for r in catalog) == D5,
         'normalized component laws')
    need(any(u != v for u, v in catalog), 'identifiable component laws')


def encode_input(catalog, word, depth, prefix):
    validate(catalog, word, depth, prefix)
    words = [IN_MAGIC, 1, D5, Q, word, depth, prefix, 32]
    words.extend(x for row in catalog for x in row)
    return struct.pack('<72Q', *words)


def decode_input(packet):
    need(type(packet) is bytes and len(packet) == INPUT_BYTES, 'complete source extent')
    words = struct.unpack('<72Q', packet)
    need(words[:4] == (IN_MAGIC, 1, D5, Q) and words[7] == 32, 'input header')
    catalog = [tuple(words[i:i+2]) for i in range(8, 72, 2)]
    validate(catalog, words[4], words[5], words[6])
    return catalog, words[4], words[5], words[6]


def evaluate(catalog, word, depth, prefix):
    validate(catalog, word, depth, prefix)
    masses = [(Q-word)*u + word*v for u, v in catalog]
    indices = [i for i in range(32) if i >> (5-depth) == prefix]
    total = sum(masses[i] for i in indices)
    plus = sum(masses[i] for i in indices if (i >> (4-depth)) & 1)
    need(len(indices) == 1 << (5-depth) and 0 < plus < total <= Q*D5, 'causal mass bounds')
    signed = 2*plus-total
    exact_sign = 1 if signed > 0 else (2 if signed < 0 else 0)
    absolute = abs(signed)
    numerator = absolute*ACTION_Q
    quotient, remainder = divmod(numerator, total)
    up = int(2*remainder > total or (2*remainder == total and quotient & 1))
    magnitude = quotient+up
    need(0 <= numerator < 1 << 63 and 0 <= remainder < total < 1 << 47,
         'finite-word intermediate bounds')
    exact = Fraction(signed, total)
    rounded = Fraction((1 if exact_sign == 1 else -1)*magnitude, ACTION_Q)
    need(abs(exact-rounded) <= Fraction(1, 2*ACTION_Q), 'nearest-even error bound')
    result = {'exact_action':exact, 'quantized_action':rounded, 'total_mass':total,
              'plus_mass':plus, 'absolute_numerator':absolute, 'scaled_numerator':numerator,
              'quotient':quotient, 'remainder':remainder, 'round_up':up,
              'exact_sign':exact_sign, 'magnitude':magnitude, 'matched_rows':len(indices)}
    if magnitude == ACTION_Q:
        return {**result, 'status':UNIT_ACTION_REFUSAL, 'output':None, 'work':None}
    need(magnitude < ACTION_Q, 'strict unit-action refusal')
    sign = exact_sign if magnitude else 0
    output = [OUT_MAGIC,1,Q,ACTION_Q,word,depth,prefix,total,plus,sign,magnitude,
              absolute,quotient,remainder,up,0]
    work = [D5,D5,len(indices),numerator,2*remainder,exact_sign,0,0]
    return {**result, 'status':OUTPUT_BYTES, 'output':struct.pack('<16Q', *output),
            'work':struct.pack('<8Q', *work)}
