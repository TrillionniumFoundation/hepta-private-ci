"""Frozen retained-tree reference experiment; no generator entry points."""
from fractions import Fraction
import hashlib
import math
import struct
import numpy as np

SCHEMA="ndu.walsh-retained-reference.v1"
ETA=4.0
REF=(3/32,1/32,3/16)
BOUNDS=(-.35,1.0)
PRICE=1/2000
EMIT_FEE=9*PRICE
CONTINUE_FEE=18*PRICE
EXTRA=(1/2000,2/2000)
ATOL=2e-12
BASE_NATIVE="b066437990dae3b4950ac2711bcf3f7ac8f54d08"
NATIVE_SOURCE="59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551"
PROFILE="hepta.hcsn.native-weighted-regression-c0.research.v1"
NATIVE_FLOATS=("mean_increment","mean_utility","covariance","cross_moment","z",
    "normalized_weight_minus","normalized_weight_plus","maximum_weight",
    "scaled_total_weight","normalization_residual","condition_estimate",
    "increment_eigenvalue_lower_estimate","maximum_relative_residual")
EXPECTED_ROLES={"input_admission":1,"retained_table":4,"profile_replay":8,
    "scalar_c0":160,"action_ce":168,"context_ce":12,"moment_ce":4,
    "coefficient_gate":80,"original_numeric_comparison":4,"paired_diagnostic":4}
TOTAL_CALLS=sum(EXPECTED_ROLES.values())

def paths():
    result=[()]
    for depth in range(2):
        result.extend(p+((a,s),) for p in tuple(result) if len(p)==depth
                      for a in (1,2) for s in (-1,1))
    return tuple(sorted(result,key=lambda p:(len(p),p)))

PATHS=paths()
INTERNAL=tuple(p for p in PATHS if len(p)<2)

def word(value):
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("Explicit finite F64 scalar required")
    return struct.pack(">d",value).hex()

def finite(value):
    word(value)
    return value

def identity(value):
    if (type(value) is not str or len(value)!=64
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("Exact SHA256 identity")
    return value

def array(value,shape,*,log=False):
    if (type(value) is not np.ndarray or value.dtype.str!="<f8"
            or value.shape!=tuple(shape)):
        raise ValueError("Exact bounded F64 array layout")
    if log:
        if np.isnan(value).any() or np.isposinf(value).any():
            raise ValueError("Log masses may only have negative infinity")
    elif not np.isfinite(value).all():
        raise ValueError("Finite F64 array")
    result=np.array(value,dtype="<f8",copy=True)
    result.flags.writeable=False
    return result

def same(left,right):
    return (type(left) is np.ndarray and type(right) is np.ndarray
        and left.dtype==right.dtype and left.shape==right.shape
        and left.tobytes(order="C")==right.tobytes(order="C"))

def words(value):
    """Canonical bytes, including signed zero and supported negative infinity."""
    if type(value) is np.ndarray:
        raw=value.tobytes(order="C")
        return {"dtype":value.dtype.str,"shape":list(value.shape),
                "c_order_hex":raw.hex(),"sha256":hashlib.sha256(raw).hexdigest()}
    if type(value) is float:
        return {"f64_be_hex":word(value),"value":value}
    raise TypeError("Only declared F64 arrays/scalars")

def compare(label,actual,expected):
    """Return complete observations before the caller enforces the fixed gate."""
    a=np.asarray(actual,dtype="<f8");b=np.asarray(expected,dtype="<f8")
    if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("Equal finite comparison shapes required")
    errors=np.abs(a-b)
    return {"label":label,"actual_words":words(a),"expected_words":words(b),
        "max_absolute_error":float(np.max(errors)) if errors.size else 0.0,
        "all_word_equal":same(a,b),"absolute_tolerance":ATOL,
        "passed":bool(np.all(errors<=ATOL))}

def exact_difference(left,right):
    value=Fraction(finite(left))-Fraction(finite(right))
    return {"numerator":str(value.numerator),"denominator":str(value.denominator),
            "scope":"difference of returned binary64 words, not an outward graph bound"}
