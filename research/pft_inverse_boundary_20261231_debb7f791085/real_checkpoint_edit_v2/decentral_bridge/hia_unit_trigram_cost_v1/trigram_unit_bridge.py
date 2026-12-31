"""Exact unit-weight 124-bit bridge to the frozen signed six-limb Gram kernel.

This module binds a bounded decomposition and composition. It does not replace
Typed/source admission or prove the compiled native program correct for all inputs.
No HIA or native code is imported or executed at import time.
"""
import json
import struct

R=1<<62
RADIX=1<<31
U64=(1<<64)-1
MAX_M=32
MAX_K=33
SLOTS=561
WORKSPACE_BYTES=33680
CANONICAL_WORDS=3927
DENOMINATOR_EXPONENT=248

def validate_rows(rows,source_bits=124):
    if type(rows) not in (tuple,list) or not 1<=len(rows)<=MAX_M:
        raise ValueError("unit bridge requires 1..32 rows")
    if type(rows[0]) not in (tuple,list) or not 1<=len(rows[0])<=MAX_K:
        raise ValueError("unit bridge requires 1..33 columns")
    if type(source_bits) is not int or source_bits not in (62,124):
        raise ValueError("undeclared source width")
    k=len(rows[0]);limit=1<<source_bits;out=[]
    for row in rows:
        if type(row) not in (tuple,list) or len(row)!=k:
            raise ValueError("rectangular exact-integer source required")
        if any(type(z) is not int or not -limit<z<limit for z in row):
            raise ValueError("source integer outside strict frozen range")
        out.append(tuple(row))
    return tuple(out)

def split_unit_rows(rows):
    rows=validate_rows(rows)
    low=[];high=[];difference=[]
    for row in rows:
        lr=[];hr=[];dr=[]
        for z in row:
            sign=(z>0)-(z<0);h,l=divmod(abs(z),R)
            lo=sign*l;hi=sign*h;delta=lo-hi
            if not(-R<lo<R and -R<hi<R and -R<delta<R):
                raise ArithmeticError("same-sign decomposition domain failure")
            if z!=lo+R*hi:
                raise ArithmeticError("exact integer reconstruction failure")
            lr.append(lo);hr.append(hi);dr.append(delta)
        low.append(tuple(lr));high.append(tuple(hr));difference.append(tuple(dr))
    return rows,(tuple(low),tuple(high),tuple(difference))

def encode_unit62(rows):
    rows=validate_rows(rows,62);m=len(rows);k=len(rows[0])
    words=[m,k]+[1]*m+[z&U64 for row in rows for z in row]
    payload=struct.pack("<"+"Q"*len(words),*words)
    if len(payload)!=8*(2+m+m*k) or len(payload)>8720:
        raise ArithmeticError("unit old-domain input width")
    return payload

def decode_unit62(workspace,m,k):
    if type(workspace) is not bytes or len(workspace)!=WORKSPACE_BYTES:
        raise ValueError("exact existing workspace bytes required")
    if type(m) is not int or type(k) is not int or not 1<=m<=MAX_M or not 1<=k<=MAX_K:
        raise ValueError("decoder dimensions")
    words=struct.unpack_from("<3927Q",workspace,0)
    signs=words[:SLOTS];limbs=words[SLOTS:];used=k*(k+1)//2
    if any(s not in (0,1,U64) for s in signs) or any(d>=RADIX for d in limbs):
        raise ValueError("noncanonical six-limb native output")
    if any(signs[used:]) or any(limbs[6*used:]):
        raise ValueError("unused canonical output slots nonzero")
    bound=m*(R-1)**2;values=[]
    for index in range(SLOTS):
        part=limbs[6*index:6*index+6]
        if (signs[index]==0)!=(not any(part)):
            raise ValueError("noncanonical signed zero")
        magnitude=sum(d<<(31*j) for j,d in enumerate(part))
        sign=-1 if signs[index]==U64 else signs[index]
        if index<used:
            value=sign*magnitude
            if abs(value)>bound:
                raise ValueError("native unit Gram exceeds exact source-domain bound")
            values.append(value)
    index=0
    for j in range(k):
        if values[index]<0:
            raise ValueError("native unit Gram has negative component diagonal")
        index+=k-j
    return tuple(values)

def compose_unit_grams(low,high,difference,m,k):
    if type(m) is not int or type(k) is not int or not 1<=m<=MAX_M or not 1<=k<=MAX_K:
        raise ValueError("composition dimensions")
    used=k*(k+1)//2;component_bound=m*(R-1)**2
    for values in (low,high,difference):
        if type(values) not in (list,tuple) or len(values)!=used:
            raise ValueError("component upper-triangle width")
        if any(type(z) is not int or abs(z)>component_bound for z in values):
            raise ValueError("component unit Gram range")
        index=0
        for j in range(k):
            if values[index]<0:
                raise ValueError("component unit Gram negative diagonal")
            index+=k-j
    final_bound=m*(R*R-1)**2;out=[];index=0
    for j in range(k):
        for ell in range(j,k):
            first=(1+R)*low[index]
            second=first+(R+R*R)*high[index]
            value=second-R*difference[index]
            if any(abs(x)>=(1<<254) for x in (first,second,value)):
                raise ArithmeticError("signed intermediate reached 254-bit bound")
            if abs(value)>final_bound or (j==ell and value<0):
                raise ArithmeticError("wide Gram output bound or diagonal failed")
            out.append(value);index+=1
    return tuple(out)

def bridge_unit124(rows,invoke):
    """invoke(payload) returns packed u64 status and immutable workspace bytes.

    The caller owns/fences the admitted native image and live guarded allocations.
    All three calls use the same implicit unit weights and exact coordinate order.
    """
    source,parts=split_unit_rows(rows);m=len(source);k=len(source[0]);grams=[]
    for part in parts:
        packed,workspace=invoke(encode_unit62(part))
        if type(packed) is not int or not 0<=packed<=U64 or packed>>32 or packed&0xffffffff:
            raise RuntimeError("nonzero packed ABI/Core status")
        grams.append(decode_unit62(workspace,m,k))
    return compose_unit_grams(*grams,m,k)

def direct_unit_rowwise(rows):
    rows=validate_rows(rows);k=len(rows[0]);out=[0]*(k*(k+1)//2)
    for row in rows:
        index=0
        for j in range(k):
            left=row[j]
            for ell in range(j,k):
                out[index]+=left*row[ell];index+=1
    return tuple(out)

def direct_unit_columnsum(rows):
    rows=validate_rows(rows);columns=tuple(zip(*rows));k=len(columns)
    return tuple(sum(a*b for a,b in zip(columns[j],columns[ell]))
                 for j in range(k) for ell in range(j,k))

def wide_record(values,m,k):
    if type(m) is not int or type(k) is not int or not 1<=m<=MAX_M or not 1<=k<=MAX_K:
        raise ValueError("wide output dimensions")
    if type(values) not in (tuple,list) or len(values)!=k*(k+1)//2:
        raise ValueError("wide output width")
    bound=m*(R*R-1)**2
    if any(type(v) is not int or abs(v)>bound for v in values):
        raise ValueError("wide signed output bound")
    index=0
    for j in range(k):
        if values[index]<0:
            raise ValueError("wide output has a negative diagonal")
        index+=k-j
    if any(abs(v).bit_length()>279 for v in values):
        raise ValueError("nine-radix31-limb capacity")
    return {"schema":"pft.host-wide-unit-Gram-den248.v1","rows":m,"columns":k,
            "denominator_exponent":DENOMINATOR_EXPONENT,"magnitude_limb_capacity":9,
            "limb_base":RADIX,"upper_triangle_integer_decimals":[str(x) for x in values],
            "native_six_limb_output_relabelled":False,"Typed_source_admission_replaced":False}

def encode_wide_record(values,m,k):
    return (json.dumps(wide_record(values,m,k),sort_keys=True,separators=(",",":"))+"\n").encode()
