"""Fixed 16 observed-score backoffs and the unchanged same-mu quality gate.
Pure saved-value arithmetic. No fit, exp, model, RNG, filesystem or Owner API.
"""
from fractions import Fraction
import hashlib
import json

MENU = ((8, 4), (6, 6), (4, 8))
EPS = Fraction(1, 512)
THRESHOLDS = (Fraction(0), Fraction(1, 32), Fraction(1, 8), None)
RULES = tuple((a, b) for a in range(4) for b in range(4))
BASELINE = 2
MAX_VERTICES = 2304
MAX_COEFFICIENT_TERMS = 6912
MAX_ERROR_TERMS = 4608

def need(ok, why):
    if not ok:
        raise ValueError(why)

def exact(value):
    if type(value) is Fraction:
        return dict(numerator=str(value.numerator), denominator=str(value.denominator))
    if type(value) is dict:
        return {k:exact(v) for k,v in value.items()}
    if type(value) in (list,tuple):
        return [exact(v) for v in value]
    return value

def canonical(value):
    return (json.dumps(exact(value), sort_keys=True, separators=(",",":"),
                       allow_nan=False)+"\n").encode()

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
