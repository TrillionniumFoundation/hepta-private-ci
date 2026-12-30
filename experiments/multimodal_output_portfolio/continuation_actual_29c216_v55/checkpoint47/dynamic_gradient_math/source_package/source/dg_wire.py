"""Canonical finite rational transport. This is not the project's typed codec."""
from fractions import Fraction as F
from hashlib import sha256
import json
import dg_interval as I

MAX_BYTES = 32 * 1024 * 1024
MAX_ITEMS = 1500000


def encode(value):
    count = [0]
    def walk(x, depth):
        count[0] += 1
        I.need(depth <= 32 and count[0] <= MAX_ITEMS, 'Finite exact transport')
        if type(x) is F:
            return {'$r': I.pair(x)}
        if type(x) is tuple:
            return {'$t': [walk(y, depth+1) for y in x]}
        if type(x) is list:
            return [walk(y, depth+1) for y in x]
        if type(x) is dict:
            I.need(all(type(k) is str and len(k) <= 1024 and not k.startswith('$') for k in x),
                   'Exact string keys, no reserved tag impersonation')
            return {k: walk(v, depth+1) for k,v in x.items()}
        I.need(x is None or type(x) in (bool,str,int), 'No floats, arrays, or implicit numeric conversions')
        if type(x) is int:
            I.need(x.bit_length() <= 63, 'Plain metadata integer cap; exact arithmetic uses rational tag')
        if type(x) is str:
            I.need(len(x) <= 16384, 'Bounded metadata string')
        return x
    raw = (json.dumps(walk(value,0), sort_keys=True, separators=(',',':'), allow_nan=False)+'\n').encode()
    I.need(len(raw) <= MAX_BYTES, 'Complete logical JSON byte cap')
    return raw


def fingerprint(value):
    raw = encode(value)
    return {'bytes':len(raw), 'sha256':sha256(raw).hexdigest()}


def decode(raw):
    I.need(type(raw) is bytes and len(raw) <= MAX_BYTES, 'Whole bounded raw input')
    def pairs(items):
        d = {}
        for k,v in items:
            I.need(k not in d, 'Duplicate JSON key')
            d[k] = v
        return d
    def no_number(value):
        raise ValueError('No float or nonfinite JSON numeric token: '+value[:32])
    parsed = json.loads(raw, object_pairs_hook=pairs, parse_float=no_number, parse_constant=no_number)
    count = [0]
    def walk(x, depth):
        count[0] += 1
        I.need(depth <= 32 and count[0] <= MAX_ITEMS, 'Finite decoded exact transport')
        if type(x) is dict:
            if set(x) == {'$r'}:
                return I.rat(x['$r'])
            if set(x) == {'$t'}:
                I.need(type(x['$t']) is list, 'Tuple tag requires list payload')
                return tuple(walk(y,depth+1) for y in x['$t'])
            I.need(all(type(k) is str and not k.startswith('$') for k in x), 'No mixed/unknown tags')
            return {k:walk(v,depth+1) for k,v in x.items()}
        if type(x) is list:
            return [walk(y,depth+1) for y in x]
        return x
    result = walk(parsed,0)
    I.need(encode(result) == raw, 'Canonical whole input bytes and EOF')
    return result
