"""Exact frozen-head affine endpoints from IEEE words, without floating matvec."""
import struct
from fractions import Fraction as F


def scaled_words(raw):
    if len(raw)%8:
        raise ValueError('whole F64 words required')
    parts=[]
    for (word,) in struct.iter_unpack('<Q',raw):
        exponent=(word>>52)&2047;mantissa=word&((1<<52)-1)
        if exponent==2047:
            raise ValueError('finite endpoint words required')
        if exponent:
            mantissa|=1<<52;shift=exponent-1075
        else:
            shift=-1074
        if word>>63:mantissa=-mantissa
        parts.append((mantissa,shift))
    power=max([0]+[-shift for mantissa,shift in parts if mantissa])
    return tuple(mantissa<<(shift+power) if mantissa else 0 for mantissa,shift in parts),power


def endpoint_forms(hidden_raw, left_scaled, right_scaled):
    if len(hidden_raw)!=384 or any(len(q)!=147 for q,power in (left_scaled,right_scaled)):
        raise ValueError('complete original H48 and both Q147 endpoint vectors required')
    h,hpower=scaled_words(hidden_raw+struct.pack('<d',1.0))
    output=[]
    for q,power in (left_scaled,right_scaled):
        denominator=1<<(power+hpower)
        output.append(tuple(F(sum(h[j]*q[49*a+j] for j in range(49)),denominator) for a in range(3)))
    return tuple(output)
