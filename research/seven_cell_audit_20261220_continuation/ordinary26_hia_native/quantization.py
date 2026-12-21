"""Checked power-of-two Q12 packing; exact independent arithmetic is in verification."""
import math
from fractions import Fraction
import numpy as np

Q=4096
R=16
N=26

class Hold(ValueError):
    """The row/head is outside this finite wrapper's declared domain."""

def quantize_head(beta):
    beta=np.asarray(beta,dtype=np.float64)
    if beta.shape!=(N,) or not np.isfinite(beta).all():
        raise Hold("finite 26-coordinate head required")
    maximum=float(np.max(np.abs(beta)))
    if maximum==0:
        exponent=0
    else:
        fraction,exponent=math.frexp(maximum)
        exponent-=int(fraction==0.5)
    scale_exponent=exponent-20
    if not (-1022<=scale_exponent and scale_exponent+29<=1023):
        raise Hold("exact finite normal dequantization exponent required")
    W=math.ldexp(1.0,exponent)
    values=np.rint((beta/W)*Q).astype(np.int64)
    if np.any(np.abs(values)>Q):
        raise Hold("head quantization range")
    return W,values,math.ldexp(1.0,scale_exponent)

def quantize_features(phi):
    phi=np.asarray(phi,dtype=np.float64)
    if phi.shape!=(N,) or not np.isfinite(phi).all() or np.any(np.abs(phi)>R):
        raise Hold("finite [26] features within R=16 required")
    values=np.rint((phi/R)*Q).astype(np.int64)
    if np.any(np.abs(values)>Q):
        raise Hold("feature quantization range")
    return values

def fraction(value):
    return Fraction.from_float(float(value))

def ratio(value):
    return [value.numerator,value.denominator]

def upward(value):
    result=float(value)
    if fraction(result)<value:
        result=math.nextafter(result,math.inf)
    return result
