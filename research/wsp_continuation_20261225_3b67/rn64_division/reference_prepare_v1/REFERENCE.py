"""Independent division oracle over the unchanged Fraction-lattice RN64 base.

Import binds and compiles original source bytes but never rounds a value.
No restoring quotient, HIA execution, host float division or case generation.
The division-only status registry explicitly adds DIVISION_BY_ZERO=4.
"""
from pathlib import Path
import hashlib
import types

_BASE_PATH = Path(__file__).with_name("BASE_REFERENCE.py")
_BASE_RAW = _BASE_PATH.read_bytes()
if len(_BASE_RAW) != 5761 or hashlib.sha256(_BASE_RAW).hexdigest() != "8c8da0c1fac31c952adc2b2b52902e55dfbc2a728a15f1103826db5485ed890a":
    raise ValueError("unchanged RN64 Fraction-lattice source required")
_base = types.ModuleType("_bound_rn64_fraction_lattice")
_base.__file__ = str(_BASE_PATH)
exec(compile(_BASE_RAW, str(_BASE_PATH), "exec"), _base.__dict__)

SIGN = 1 << 63
MAGNITUDE = SIGN - 1
INVALID = 0x7ff8000000000001
OVERFLOW = 0x7ff8000000000002
BAD_EXTENT = 0x7ff8000000000003
DIVISION_BY_ZERO = 0x7ff8000000000004
STATUS_WORDS = {INVALID: 1, OVERFLOW: 2, BAD_EXTENT: 3, DIVISION_BY_ZERO: 4}


def div_words(numerator, denominator):
    if not _base.finite(numerator) or not _base.finite(denominator):
        return INVALID
    numerator_zero = (numerator & MAGNITUDE) == 0
    denominator_zero = (denominator & MAGNITUDE) == 0
    if denominator_zero:
        return INVALID if numerator_zero else DIVISION_BY_ZERO
    zero_sign = (numerator ^ denominator) >> 63
    if numerator_zero:
        return zero_sign << 63
    quotient = _base.exact_value(numerator) / _base.exact_value(denominator)
    return _base.round_exact(quotient, zero_sign)


def result_status(result):
    _base.require_word(result)
    if result in STATUS_WORDS:
        return STATUS_WORDS[result]
    if not _base.finite(result):
        raise ValueError("unregistered nonfinite oracle result")
    return 0


def buffers(case):
    arguments = case["arguments"]
    if type(arguments) is not list or len(arguments) != 2:
        raise ValueError("borrowed readbuf and mutbuf pair required")
    if any(type(arg) is not dict or set(arg) != {"bytes_hex"} or
           type(arg["bytes_hex"]) is not str for arg in arguments):
        raise ValueError("exact byte-hex arguments required")
    return tuple(bytes.fromhex(arg["bytes_hex"]) for arg in arguments)


def expected(case, *, dot_trace=None):
    if case["function"] != "f64_div_rne" or dot_trace is not None:
        raise ValueError("division-only frozen entry; no dot trace")
    raw, initial = buffers(case)
    if len(raw) != 16 or len(initial) != 8:
        return BAD_EXTENT
    numerator = int.from_bytes(raw[:8], "little")
    denominator = int.from_bytes(raw[8:], "little")
    return div_words(numerator, denominator)


def observation(case, result):
    raw, initial = buffers(case)
    status = result_status(result)
    output = initial if status else result.to_bytes(8, "little")
    def buffer(index, kind, data):
        return {"argument": index, "kind": kind, "byte_length": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    return {"status": "returned", "values": [status],
            "buffers": [buffer(0, "readbuf", raw), buffer(1, "mutbuf", output)]}
