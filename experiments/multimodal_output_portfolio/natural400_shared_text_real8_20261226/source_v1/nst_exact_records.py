"""Lossless exact-math transport, separate from the original4096-bit codec.

Only new solver data uses this codec. Hex avoids decimal conversion limits.
No original physical-record Fraction bound or mathematical bound is relaxed.
"""
from fractions import Fraction as Q
import re
import math

MAX_NODES=100000
MAX_DEPTH=64
MAX_RETURN_BITS=131074
HEX=re.compile(r"(?:0|-?[1-9a-f][0-9a-f]*)\Z")
POS=re.compile(r"[1-9a-f][0-9a-f]*\Z")
QTAG="shared_text_exact_fraction_hex_v1"
ITAG="shared_text_exact_integer_hex_v1"

def _hex(value):
    if type(value) is not int or abs(value).bit_length()>MAX_RETURN_BITS:
        raise ValueError("Bounded exact input/returned integer")
    return ("-" if value<0 else "")+format(abs(value),"x")

def encode(value):
    nodes=0
    def walk(x,depth):
        nonlocal nodes
        nodes+=1
        if nodes>MAX_NODES or depth>MAX_DEPTH:
            raise ValueError("Bounded exact mathematical graph")
        if type(x) is Q:
            return {QTAG:(_hex(x.numerator),_hex(x.denominator))}
        if type(x) is int and abs(x).bit_length()>4096:
            return {ITAG:_hex(x)}
        if type(x) is float and not math.isfinite(x):
            raise ValueError("Finite exact-stage float metadata")
        if x is None or type(x) in (str,bool,int,bytes,float):return x
        if type(x) is tuple:return tuple(walk(y,depth+1) for y in x)
        if type(x) is list:return [walk(y,depth+1) for y in x]
        if type(x) is dict and all(type(k) is str for k in x):
            if QTAG in x or ITAG in x:raise ValueError("Reserved exact transport tags")
            return {k:walk(y,depth+1) for k,y in x.items()}
        raise TypeError("Original exact-proposal data only")
    return walk(value,0)

def decode(value):
    nodes=0
    def number(s,positive=False):
        if type(s) is not str or len(s)>(MAX_RETURN_BITS+3)//4+1:
            raise ValueError("Bounded hexadecimal integer")
        if (POS if positive else HEX).fullmatch(s) is None:
            raise ValueError("Canonical hexadecimal integer")
        x=int(s,16)
        if _hex(x)!=s or (positive and x<=0):raise ValueError("Hex integer domain")
        return x
    def walk(x,depth):
        nonlocal nodes
        nodes+=1
        if nodes>MAX_NODES or depth>MAX_DEPTH:
            raise ValueError("Bounded exact mathematical graph")
        if type(x) is dict and set(x)=={QTAG}:
            row=x[QTAG]
            if type(row) not in (tuple,list) or len(row)!=2:
                raise ValueError("Complete exact numerator/denominator")
            n,d=number(row[0]),number(row[1],True)
            q=Q(n,d)
            if q.numerator!=n or q.denominator!=d:
                raise ValueError("Reduced canonical Fraction required")
            return q
        if type(x) is dict and set(x)=={ITAG}:
            n=number(x[ITAG])
            if abs(n).bit_length()<=4096:raise ValueError("Small integer must use the original scalar encoding")
            return n
        if type(x) is int and abs(x).bit_length()>4096:
            raise ValueError("Large integer requires the declared bounded hexadecimal tag")
        if type(x) is float and not math.isfinite(x):
            raise ValueError("Finite exact-stage float metadata")
        if x is None or type(x) in (str,bool,int,bytes,float):return x
        if type(x) is tuple:return tuple(walk(y,depth+1) for y in x)
        if type(x) is list:return [walk(y,depth+1) for y in x]
        if type(x) is dict and all(type(k) is str for k in x):
            if QTAG in x or ITAG in x:raise ValueError("Ambiguous exact tag")
            return {k:walk(y,depth+1) for k,y in x.items()}
        raise TypeError("Declared exact transport graph")
    return walk(value,0)
