"""Independent integer RN-even F64-word -> F32-word conversion reference."""
import math
import struct
import numpy as np

def _nearest(n, shift):
    if shift >= 0:
        return n << shift
    divisor=1 << (-shift)
    q,r=divmod(n,divisor)
    return q + int(2*r > divisor or (2*r == divisor and q&1))

def expected_word(u):
    if type(u) is not int or not 0 <= u < 1<<64:
        raise ValueError("One unsigned original F64 word")
    sign=(u>>63)<<31; e=(u>>52)&2047; m=u&((1<<52)-1)
    if e==2047:
        raise ValueError("Only finite original words")
    if e:
        n=(1<<52)|m; power=e-1023-52
    else:
        n=m; power=-1074
    if n==0:
        return sign
    exponent=n.bit_length()-1+power
    if exponent < -126:
        q=_nearest(n,power+149)
        if q>1<<23:raise AssertionError("Subnormal carry extent")
        return sign|q
    if exponent>127:
        raise ValueError("Outside finite F32 conversion profile")
    q=_nearest(n,power-exponent+23)
    if q==1<<24:
        q>>=1;exponent+=1
    if exponent>127:
        raise ValueError("Conversion would overflow F32")
    if not (1<<23)<=q<(1<<24):
        raise AssertionError("Normal significand extent")
    return sign|((exponent+127)<<23)|(q-(1<<23))

def cast_f32(original):
    # This is the actual new conversion, not the integer reference.
    return np.array(original,dtype="<f4",order="C",copy=True)

def check_storage(original,actual,role,gate):
    if (type(original) is not np.ndarray or original.dtype.str!="<f8"
            or type(actual) is not np.ndarray or actual.dtype.str!="<f4"
            or original.shape!=actual.shape or not actual.flags.c_contiguous
            or not np.isfinite(original).all() or not np.isfinite(actual).all()):
        raise ValueError("Complete finite F64/F32 arrays with matching shapes")
    a=original.tobytes(order="C");b=actual.tobytes(order="C")
    count=0;negative_zero=0;positive_zero=0
    for i,((u,),(observed,)) in enumerate(zip(struct.iter_unpack("<Q",a),struct.iter_unpack("<I",b))):
        if i%4096==0:gate()
        expected=expected_word(u)
        count+=1
        if observed!=expected:
            raise AssertionError("Actual RN32 storage word differs at "+role+":"+str(i))
        negative_zero+=int(observed==0x80000000);positive_zero+=int(observed==0)
    return {"role":role,"words_checked":count,"all_words_match_independent_RN_even":True,
            "negative_zero_words":negative_zero,"positive_zero_words":positive_zero,
            "scope":"Storage conversion only; no BLAS/FMA/FTZ arithmetic certification"}

def gate_values():
    # Stored as F64 source literals; eight actual conversions, no solver/old qualification.
    spellings=("0x0.0p+0","-0x0.0p+0","0x1.000001p+0","0x1.000003p+0",
               "0x1p-149","0x1p-150","-0x1p-150","0x1.fffffep+127")
    expected=(0,0x80000000,0x3f800000,0x3f800002,1,0,0x80000000,0x7f7fffff)
    return np.array([float.fromhex(v) for v in spellings],dtype="<f8"),expected

def validate_gate(actual,expected):
    words=tuple(v[0] for v in struct.iter_unpack("<I",actual.tobytes(order="C")))
    if words!=expected:raise AssertionError("Eight explicit RN-even endpoint words")
    return {"words":words,"signed_zeros_preserved":True}
