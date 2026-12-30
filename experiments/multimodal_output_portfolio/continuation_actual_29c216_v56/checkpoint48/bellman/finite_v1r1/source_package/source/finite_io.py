"""Inert exact JSON transport, preserving tuples and graph insertion order."""
from fractions import Fraction as F
import json


def encode(value):
    if type(value) is F:
        return {'fraction':[str(value.numerator),str(value.denominator)]}
    if type(value) is tuple:
        return {'tuple':[encode(x) for x in value]}
    if type(value) is list:
        return [encode(x) for x in value]
    if type(value) is dict:
        if not all(type(k) is str for k in value) or set(value) in ({'fraction'},{'tuple'}):
            raise ValueError('Reserved or non-string mapping key')
        return {k:encode(v) for k,v in value.items()}
    if value is None or type(value) in (str,bool,int):
        return value
    raise ValueError('Unsupported or floating transport value')


def decode(value):
    if type(value) is dict:
        if set(value)=={'fraction'}:
            x=value['fraction']
            if type(x) is not list or len(x)!=2 or any(type(s) is not str or len(s)>2500 for s in x):
                raise ValueError('Malformed rational')
            n,d=int(x[0]),int(x[1]);v=F(n,d)
            if [str(v.numerator),str(v.denominator)]!=x:
                raise ValueError('Noncanonical rational')
            return v
        if set(value)=={'tuple'}:
            if type(value['tuple']) is not list:
                raise ValueError('Malformed tuple')
            return tuple(decode(x) for x in value['tuple'])
        return {k:decode(v) for k,v in value.items()}
    if type(value) is list:
        return [decode(x) for x in value]
    if value is None or type(value) in (str,bool,int):
        return value
    raise ValueError('Unsupported decoded type')


def pairs(values):
    out={}
    for k,v in values:
        if k in out:
            raise ValueError('Duplicate JSON key')
        out[k]=v
    return out


def reject(value):
    raise ValueError('Floating or nonfinite JSON input')


def dumps(value):
    return (json.dumps(encode(value),ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()


def loads(raw):
    if type(raw) is not bytes or len(raw)>4<<20 or not raw.endswith(b'\n'):
        raise ValueError('Bounded complete JSON bytes required')
    return decode(json.loads(raw,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject))
