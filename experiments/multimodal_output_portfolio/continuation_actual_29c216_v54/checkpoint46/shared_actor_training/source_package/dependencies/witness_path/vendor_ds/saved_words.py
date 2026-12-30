"""Inert numeric storage only. No array arithmetic or candidate reconstruction."""
import hashlib
import re
import struct


def dtype_size(dtype):
    if type(dtype) is not str or re.fullmatch(r'[<>=|][?biufc][0-9]+', dtype) is None:
        raise ValueError('Explicit plain numeric dtype')
    size = int(dtype[2:])
    legal = {'?': (1,), 'b': (1,), 'i': (1, 2, 4, 8), 'u': (1, 2, 4, 8),
             'f': (2, 4, 8, 16), 'c': (8, 16, 32)}
    if size not in legal[dtype[1]]: raise ValueError('Declared numeric word width')
    return size


class WordScalar:
    __slots__ = ('dtype', 'raw')
    def __init__(self, dtype, raw):
        if type(raw) is not bytes or len(raw) != dtype_size(dtype):
            raise ValueError('Full scalar words')
        self.dtype, self.raw = dtype, raw
    def __hash__(self): return hash((self.dtype, self.raw))
    def __eq__(self, other):
        return type(other) is WordScalar and (self.dtype, self.raw) == (other.dtype, other.raw)


class WordArray:
    __slots__ = ('dtype', 'shape', 'raw', 'order', 'nbytes')
    def __init__(self, dtype, shape, raw, order='C'):
        if type(shape) not in (list, tuple) or len(shape) > 64:
            raise ValueError('Array rank')
        size = dtype_size(dtype)
        for n in shape:
            if type(n) is not int or n < 0: raise ValueError('Array dimension')
            size *= n
        if type(raw) is not bytes or len(raw) != size or size > (16 << 20) - 65548:
            raise ValueError('Full plain array words and shape')
        if order not in ('C', 'F'): raise ValueError('Original order')
        self.dtype, self.shape, self.raw = dtype, tuple(shape), raw
        self.order, self.nbytes = order, size
    def clone(self, *, order):
        return WordArray(self.dtype, self.shape, self.raw, order)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def promote_f32_unit_words(raw):
    """Exact bit-format conversion only, not a pool/normalization reference.

    Every finite binary32 number is exactly representable in binary64.
    Sign, subnormal exponent and zero are handled with integer bit operations.
    """
    if type(raw) is not bytes or len(raw) % 4: raise ValueError('Full F32 words')
    out = bytearray()
    for (u,) in struct.iter_unpack('<I', raw):
        sign, exponent, fraction = u >> 31, (u >> 23) & 255, u & ((1 << 23) - 1)
        if exponent == 255: raise ValueError('Nonfinite retained F32 word')
        if exponent:
            word = (sign << 63) | ((exponent - 127 + 1023) << 52) | (fraction << 29)
        elif fraction:
            k = fraction.bit_length() - 1
            word = (sign << 63) | ((k - 149 + 1023) << 52) | ((fraction - (1 << k)) << (52 - k))
        else: word = sign << 63
        out.extend(struct.pack('<Q', word))
    return bytes(out)
