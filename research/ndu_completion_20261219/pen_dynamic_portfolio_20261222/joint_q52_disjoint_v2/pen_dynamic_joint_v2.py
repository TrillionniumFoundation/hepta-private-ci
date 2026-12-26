"""Unexecuted V2 scientific core. Saved B-only data; no I/O, model, Owner,
RNG, exp/log or native execution. Three permanent domains, one candidate.
The caller must verify source/runtime/input identity and supply durable freeze.
This wire version is deliberately incompatible with PNPDS001 / PNPDY001.
"""
import hashlib
import math
import struct
from fractions import Fraction
import numpy as np
import pen_stop_readout as parent
from pen_constrained_backoff import gate

CONTRACT_SHA = "bae8472683abdc87c982daa567adc42b10c2b6abeaf640e32d6e310d2d386685"
MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
HEAD_SHA = "6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27"
DATA_SHA = "8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85"
TARGET_WORDS = ("000000000000f03f","25f494c08503b53f","76530de03f997b3f")
ATOMS = tuple(Fraction.from_float(struct.unpack("<d",bytes.fromhex(w))[0])
              for w in TARGET_WORDS)
Q = 1 << 52
STAGES = (44,64,46)
PARAMETERS, STAGE_BYTES, BUNDLE_BYTES = 2248, 18152, 54112
INPUT_PINS = {
    "features": {
        "44": {"bytes":458752,"sha256":"8df5e6743f3172722db8a18b4580ce80ffccfbbeae46a5d30a5fb0c8c0272851"},
        "46": {"bytes":458752,"sha256":"aa5fc63b9c619b4a2be496a42b0cd91d5a7f9b3564bef3b7182bb84975f24b4f"},
        "64": {"bytes":458752,"sha256":"365dc16f7309be6d0a36fd7395edce68a948783fd4116199cbb7f73073bea71e"}},
    "train_classes":{"bytes":1152,"sha256":"13ce9c876a202c796c50b3937cc1bdc482ded51e9b96e7281be9f68e253264ef"},
    "train_labels":{"bytes":384,"sha256":"1e6e5c187cd3c86554ebc2cfc3f9b2b99e7d3cb24891f94582c877196b0bcd49"},
    "validation_classes":{"bytes":384,"sha256":"064a2180c3ed6c7cfdbfa0fb28d5acf9954021ede7caacfc120df86cebcf28fd"},
    "validation_labels":{"bytes":128,"sha256":"e883f5cd113c52325494b8d936788bd2460dc105729680e3ce3d6bc676b6e1f4"}}
CAPS = dict(predictions=512, prediction_returns=512,
    subtractions=114688, divisions=114688, multiplies=917504, additions=917504,
    simplex_attempts=1024, simplex_returns=1024, fraction_conversions=4096,
    fraction_ops=100000, fraction_comparisons=80000, q52_assignments=4096,
    integer_increments=3072, stage_loads=24, parameter_words_checked=53952,
    artifact_bytes_checked=500000, decision_calls=512)
need = parent.need

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def fresh_work():
    out={k:0 for k in CAPS}
    out.update(prediction_prefix=None,projection_prefix=None)
    return out

def charge(work,key,n=1):
    need(type(n) is int and n>=0 and key in CAPS and
         type(work.get(key)) is int and 0<=work[key]<=CAPS[key]-n,
         "joint_v2_operation_cap:"+key)
    work[key]+=n

def bounded(x):
    need(type(x) is Fraction and x.denominator>0 and
         abs(x.numerator).bit_length()<=1200 and x.denominator.bit_length()<=1200,
         "joint_v2_exact_fraction_bits")
