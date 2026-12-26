"""Fixed fit-only stop-conditioned readouts and a nine-target risk critic.
No filesystem, model, native Owner, RNG, exp or log. F64 is a proposal profile.
The old paid point/head work is neither replaced nor discounted here.
"""
import hashlib
import math
import struct
import numpy as np

MODEL_SHA = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
CONTRACT_SHA = "98ad135805ef847217c1343af8138694aa6c438fb91f610b13d4ee4fff319479"
STOPS = (4, 6, 8)
MENU = ((8, 4), (6, 6), (4, 8))
STOP_INDEX = ((2, 0), (1, 1), (0, 2))
HEAD_MAGIC, HEAD_BYTES = b"PNPSH001", 14168
RISK_MAGIC, RISK_BYTES = b"PNPSR001", 17104
FLOOR = 1e-6
CAPS = dict(feature_calls=5376, feature_F32_divisions=129024,
    feature_F32_to_F64=258048, head_predictions=3840, head_prediction_returns=3840,
    head_standardization_subtractions=184320, head_standardization_divisions=184320,
    head_multiplies=1843200, head_additions=1843200, head_class_comparisons=34560,
    risk_predictions=384, risk_prediction_returns=384, risk_F32_to_F64=73728,
    risk_standardization_subtractions=73728,
    risk_standardization_divisions=73728, risk_multiplies=663552,
    risk_additions=663552, controller_calls=384,
    controller_clip_bound_checks=6912, controller_risk_comparisons=2304,
    controller_moment_comparisons=768)

def need(ok, name):
    if not ok:
        raise ValueError(name)

def fresh_work():
    return {k: 0 for k in CAPS}

def charge(work, key, count):
    """Reserve before arithmetic; successful predictions have separate return counts.
    Clip checks reserve two comparison slots even when a branch uses only one.
    """
    need(type(work) is dict and key in CAPS and
         type(count) is int and count >= 0 and
         type(work.get(key)) is int and 0 <= work[key] <= CAPS[key]-count,
         "bounded_readout_arithmetic:"+key)
    work[key] += count

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def digest(value):
