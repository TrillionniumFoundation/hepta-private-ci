"""Fixed finite-law profile; no target, reward, critic training or RNG claim."""
from fractions import Fraction
import hashlib
import json
import re

PROFILE = 'ndu.input-only.categorical-u128.q192.v1'
KEY = 'ndu-input-only-categorical-fixed-eight-29c21622-v1'
RANDOM_BITS = 128
M = 1 << RANDOM_BITS
ASCII = tuple(range(33, 127))
ACTIONS = ('stop', 'T', 'I', 'A', 'V')
EVENTS = ('minus', 'plus')
CONTEXT_KEYS = ('packet_identity', 'node_identity', 'owner_identity',
                'source_manifest_sha256', 'observation_identity')
MAX_LABELS = 94
MAX_MATH_OPS = 100000
MAX_RECORD_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 16 * 1024**2
MAX_RECORDS = 600
COUNTS = {'exp_intervals': 94, 'exp_points': 188, 'log_intervals': 1,
          'log_points': 2, 'ln2_series': 1}


def encoded(value):
    def check(x):
        if x is None or type(x) in (str, bool):
            return
        if type(x) is int and -(1 << 53) < x < (1 << 53):
            return
        if type(x) is list:
            for v in x: check(v)
            return
        if type(x) is dict and all(type(k) is str for k in x):
            for v in x.values(): check(v)
            return
        raise TypeError('Exact JSON metadata only; large integers use canonical strings')
    check(value)
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('ascii')


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def sha(value):
    if type(value) is not str or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise ValueError('Complete SHA256 word')
    return value


def context(value):
    if type(value) is not dict or set(value) != set(CONTEXT_KEYS):
        raise ValueError('Exact visible-state/source binding; no reward fields')
    return {k: sha(value[k]) for k in CONTEXT_KEYS}


def frac(value):
    if type(value) is not Fraction:
        raise TypeError('Exact Fraction')
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > 4096:
        raise ValueError('Fixed rational bit budget')
    return [str(value.numerator), str(value.denominator)]


def unfrac(value):
    if type(value) is not list or len(value) != 2 or any(type(x) is not str for x in value):
        raise TypeError('Two exact decimal strings')
    if any(len(x) > 1235 for x in value): raise ValueError('Fixed integer string cap')
    n, d = map(int, value)
    if d <= 0 or str(n) != value[0] or str(d) != value[1]:
        raise ValueError('Canonical signed numerator and positive denominator')
    out = Fraction(n, d)
    if frac(out) != value: raise ValueError('Reduced fraction required')
    return out


def keep(retain, label, value):
    if not callable(retain): raise TypeError('Explicit durable JSON sink')
    raw = encoded(value)
    if len(raw) > MAX_RECORD_BYTES: raise ValueError('Complete record exceeds fixed byte cap')
    receipt = retain(label, value)
    if (type(receipt) is not dict or receipt.get('durable') is not True
            or receipt.get('value_sha256') != hashlib.sha256(raw).hexdigest()
            or receipt.get('value_bytes') != len(raw)):
        raise ValueError('Complete byte-bound durable sink acknowledgement')
    return receipt
