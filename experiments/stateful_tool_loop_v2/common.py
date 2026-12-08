"""Pure public arithmetic and serialization; no owner, environment or database access."""

import hashlib
import json
import re


FUNCTIONS = ("increment", "decrement", "double", "negate", "square", "floor_half", "mod_five", "add_seven")
I64_MAX = 2**63-1
PROFILE = "hepta.closed-eight-integer-transforms.stage-cas.v2"
TOOL_PROFILE = "hepta.sqlite-tools.stage-cas.v2"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fields(value, wanted):
    if type(value) is not dict or set(value) != set(wanted):
        raise ValueError("exact public object fields required")


def name(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("bounded public identifier required")


def nonce(value):
    if type(value) is not str or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("opaque 256-bit public identifier required")


def integer(value, minimum=-1000000, maximum=1000000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("bounded exact integer required")


def function_values(x):
    integer(x)
    return dict(zip(FUNCTIONS, (x+1, x-1, 2*x, -x, x*x, x//2, x % 5, x+7), strict=True))
