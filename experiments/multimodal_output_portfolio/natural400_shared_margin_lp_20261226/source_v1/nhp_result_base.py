"""Public JSON summary of retained complete typed pilot results."""
from fractions import Fraction
from hashlib import sha256
import math
from n4_fraction import encode
from nhp_contract import PROFILE
from nhp_owner import inventory

def plain(value):
    if type(value) is Fraction: return encode(value)
    if type(value) is bytes:
        return {"bytes": len(value), "hex": value.hex(), "sha256": sha256(value).hexdigest()}
    if value is None or type(value) in (str, bool, int): return value
    if type(value) is float:
        if not math.isfinite(value): raise ValueError("Finite result metadata")
        return value
    if type(value) in (tuple, list): return [plain(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: plain(v) for k,v in value.items()}
    raise TypeError("Only declared summary metadata; full objects stay in retained frames")

