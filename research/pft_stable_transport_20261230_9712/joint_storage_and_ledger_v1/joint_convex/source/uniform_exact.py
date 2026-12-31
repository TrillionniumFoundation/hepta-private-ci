"""Exact dyadic norms and Gram for bound stored arrays; no floating reduction."""
from fractions import Fraction as F
import numpy as np

MAX_BITS=16384


def init_trace(trace):
    trace.update(status="running",completed=False,work=dict.fromkeys(("entries_attempted","entries_completed",
        "integer_products_attempted","integer_products_completed","maximum_integer_bits",
        "fraction_checks_attempted","fraction_checks_completed","matrix_entries_converted"),0))


def integer(value,trace):
    bits=abs(value).bit_length()
    trace["work"]["maximum_integer_bits"]=max(trace["work"]["maximum_integer_bits"],bits)
    if bits>MAX_BITS: raise ValueError("integer bit cap exceeded")
    return value


def checked(value,trace):
    trace["work"]["fraction_checks_attempted"]+=1
    if type(value) is not F or max(abs(value.numerator).bit_length(),value.denominator.bit_length())>MAX_BITS:
        raise ValueError("exact Fraction type/bit cap exceeded")
    trace["work"]["fraction_checks_completed"]+=1
    return value


def parse(record,*,nonnegative=False):
    if (type(record) is not dict or not {"numerator_hex","denominator_hex"}<=set(record)
            or not set(record)<={"numerator_hex","denominator_hex","decimal_lower","decimal_upper"}):
        raise ValueError("exact hexadecimal Fraction record required")
    values=[]
    for name in ("numerator_hex","denominator_hex"):
        text=record[name]
        if type(text) is not str or len(text)>4100: raise ValueError("Fraction text exceeds cap")
        value=int(text,16)
        if hex(value)!=text or abs(value).bit_length()>MAX_BITS: raise ValueError("Fraction integer noncanonical/over-cap")
        values.append(value)
    if values[1]<=0 or nonnegative and values[0]<0: raise ValueError("Fraction sign/domain mismatch")
    value=F(*values)
    if (value.numerator,value.denominator)!=tuple(values): raise ValueError("Fraction record must be reduced")
    return value


def serializable(value):
    if type(value) is F:
        p=10**18; lo=value.numerator*p//value.denominator; hi=-((-value.numerator*p)//value.denominator)
        def dec(n): return ("-" if n<0 else "")+str(abs(n)//p)+"."+str(abs(n)%p).zfill(18)
        return {"numerator_hex":hex(value.numerator),"denominator_hex":hex(value.denominator),
                "decimal_lower":dec(lo),"decimal_upper":dec(hi)}
    if isinstance(value,dict): return {k:serializable(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [serializable(v) for v in value]
    return value


def units(array,trace):
    if not isinstance(array,np.ndarray) or array.size>768*768 or array.dtype not in (np.dtype("<f4"),np.dtype("<f8")):
        raise ValueError("bounded F32/F64 array required")
    width=32 if array.dtype==np.dtype("<f4") else 64
    fraction_bits,exponent_bits=(23,8) if width==32 else (52,11)
    words=np.ascontiguousarray(array).view("<u4" if width==32 else "<u8").reshape(-1)
    mask=(1<<fraction_bits)-1;emax=(1<<exponent_bits)-1
    for word in words:
        trace["work"]["entries_attempted"]+=1
        word=int(word); exponent=(word>>fraction_bits)&emax; mantissa=word&mask
        if exponent==emax: raise ValueError("nonfinite stored input")
        if exponent: mantissa=(mantissa|(1<<fraction_bits))<<(exponent-1)
        if word>>(width-1): mantissa=-mantissa
        value=integer(mantissa,trace)
        trace["work"]["entries_completed"]+=1
        yield value


def product(x,y,trace):
    trace["work"]["integer_products_attempted"]+=1
    value=integer(x*y,trace)
    trace["work"]["integer_products_completed"]+=1
    return value


def squared_norm(array,trace):
    total=0
    for value in units(array,trace): total=integer(total+product(value,value,trace),trace)
    exponent=149 if array.dtype==np.dtype("<f4") else 1074
    return checked(F(total,1<<(2*exponent)),trace)


def gram_and_w(coefficients,trace):
    if (set(coefficients)!={"a0","a1","v","w"}
            or any(a.dtype!=np.dtype("<f8") or a.ndim!=1 for a in coefficients.values())
            or not coefficients["a0"].shape==coefficients["a1"].shape==coefficients["v"].shape):
        raise ValueError("Gram requires three equal-size F64 vectors and F64 w")
    vectors={name:list(units(coefficients[name],trace)) for name in ("a0","a1","v","w")}
    gram=[]
    for first in ("a0","a1","v"):
        row=[]
        for second in ("a0","a1","v"):
            total=0
            for x,y in zip(vectors[first],vectors[second]):
                total=integer(total+product(x,y,trace),trace)
            row.append(checked(F(total,1<<2148),trace))
        gram.append(row)
    total=0
    for x in vectors["w"]: total=integer(total+product(x,x,trace),trace)
    return gram,checked(F(total,1<<2148),trace)


def matrix(array,trace):
    if array.dtype!=np.dtype("<f8") or array.ndim!=2 or array.shape[0]>43 or array.shape[1]>768:
        raise ValueError("bounded F64 constraint matrix required")
    rows=[]
    for row in array:
        out=[]
        for value in row:
            out.append(checked(F(float(value)),trace))
            trace["work"]["matrix_entries_converted"]+=1
        rows.append(out)
    return rows
