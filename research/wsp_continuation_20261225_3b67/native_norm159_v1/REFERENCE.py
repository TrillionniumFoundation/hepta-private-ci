"""Independent Fraction norm oracle; never runs HIA or the limb algorithm.

Importing this module constructs no fixture and computes no norm.
"""
from fractions import Fraction as F
import hashlib

FUNCTION = "exact_norm159_ball"
INPUT_BYTES = 1280
WORKSPACE_BYTES = 2112
OUTPUT_BYTES = 8
LIMBS = 132


def finite_value(word):
    """Decode the IEEE rational, independently of native shifted-square digits."""
    sign = -1 if word >> 63 else 1
    exponent = (word >> 52) & 2047
    fraction = word & ((1 << 52) - 1)
    if exponent == 2047:
        return None
    if exponent == 0:
        return sign * F(fraction, 1 << 1074)
    significand = F(1) + F(fraction, 1 << 52)
    power = exponent - 1023
    return sign * significand * (F(1 << power) if power >= 0 else F(1, 1 << -power))


def arguments(case):
    if type(case) is not dict or case.get("function") != FUNCTION:
        raise ValueError("registered norm entry required")
    entries = case.get("arguments")
    if type(entries) is not list or len(entries) != 3:
        raise ValueError("three separate buffers required")
    result = []
    for entry in entries:
        if type(entry) is not dict or set(entry) != {"bytes_hex"}:
            raise ValueError("exact byte descriptor required")
        spelling = entry["bytes_hex"]
        if type(spelling) is not str:
            raise ValueError("hex text required")
        raw = bytes.fromhex(spelling)
        if raw.hex() != spelling:
            raise ValueError("canonical byte spelling")
        result.append(raw)
    return tuple(result)


def array_bytes(value):
    """Serialize an exact rational square sum; no native carry recurrence."""
    scaled = value * (1 << 2148)
    if scaled.denominator != 1 or scaled < 0:
        raise ValueError("binary64 square lattice")
    integer = scaled.numerator
    if integer.bit_length() > 4224:
        raise ValueError("fixed exact-norm extent")
    digits = [(integer // (1 << (32 * i))) % (1 << 32) for i in range(LIMBS)]
    return b"".join(digit.to_bytes(8, "little") for digit in digits)


def expected(case):
    raw, workspace, output = arguments(case)
    status = 0
    if (len(raw), len(workspace), len(output)) != (INPUT_BYTES, WORKSPACE_BYTES, OUTPUT_BYTES):
        status = 3
    else:
        values = [finite_value(int.from_bytes(raw[i:i + 8], "little"))
                  for i in range(0, INPUT_BYTES, 8)]
        if any(value is None for value in values):
            status = 1
        elif values[-1] <= 0:
            status = 4
        else:
            norm2 = sum((value * value for value in values[:-1]), F())
            radius2 = values[-1] * values[-1]
            workspace = array_bytes(norm2) + array_bytes(radius2)
            output = int(norm2 <= radius2).to_bytes(8, "little")
    return {"status": status, "workspace_hex": workspace.hex(), "output_hex": output.hex()}


def observation(case, result):
    raw, initial_workspace, initial_output = arguments(case)
    if type(result) is not dict or set(result) != {"status", "workspace_hex", "output_hex"}:
        raise ValueError("complete independent result required")
    if type(result["status"]) is not int or result["status"] not in (0, 1, 3, 4):
        raise ValueError("internal carry failure is not a valid-input oracle outcome")
    workspace = bytes.fromhex(result["workspace_hex"])
    output = bytes.fromhex(result["output_hex"])
    if len(workspace) != len(initial_workspace) or len(output) != len(initial_output):
        raise ValueError("buffer extent changed")
    def record(index, kind, data):
        return {"argument": index, "kind": kind, "byte_length": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    return {"status": "returned", "values": [result["status"]],
            "buffers": [record(0, "readbuf", raw), record(1, "mutbuf", workspace),
                        record(2, "mutbuf", output)]}
