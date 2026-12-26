"""Bounded JSON projection; full returned objects remain in the typed frame log."""
from fractions import Fraction
import math
import n4_fraction

def plain(value):
    if type(value) is Fraction:return n4_fraction.encode(value)
    if value is None or type(value) in (str,int,bool):return value
    if type(value) is float:
        if not math.isfinite(value):raise ValueError("Finite result metadata required")
        return value
    if type(value) in (tuple,list):return [plain(v) for v in value]
    if type(value) is dict:
        if any(type(k) is not str for k in value):raise TypeError("Explicit string result keys")
        return {k:plain(v) for k,v in value.items()}
    raise TypeError("Unexpected result type: "+str(type(value)))
