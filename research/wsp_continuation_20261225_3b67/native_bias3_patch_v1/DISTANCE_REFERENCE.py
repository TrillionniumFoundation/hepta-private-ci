"""Independent exact rational old/new oracle; no limb algorithm or work on import."""
from fractions import Fraction as F
import hashlib

FUNCTION = "exact_bias3_distance_ball"
INPUT_BYTES = 56
WORKSPACE_BYTES = 3168
OUTPUT_BYTES = 8
LIMBS = 132


def finite_value(word):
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
        raise ValueError("registered bias3 entry required")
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
    scaled = value * (1 << 2148)
    if scaled.denominator != 1 or scaled < 0 or scaled.numerator.bit_length() > 4224:
        raise ValueError("exact distance lattice capacity")
    integer = scaled.numerator
    # Direct unbounded-integer division, independent of native carry/borrow loops.
    return b"".join(((integer // (1 << (32 * i))) % (1 << 32)).to_bytes(8, "little")
                    for i in range(LIMBS))


def expected(case):
    raw, workspace, output = arguments(case)
    status = 0
    if (len(raw), len(workspace), len(output)) != (INPUT_BYTES, WORKSPACE_BYTES, OUTPUT_BYTES):
        status = 3
    else:
        words = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, INPUT_BYTES, 8)]
        values = [finite_value(word) for word in words]
        if any(value is None for value in values):
            status = 1
        elif words[-1] >> 63:
            # Unlike old/new zero signs, the radius spelling is canonical nonnegative.
            status = 4
        else:
            pairs = [(values[2 * i], values[2 * i + 1]) for i in range(3)]
            distance = sum(((new - old) ** 2 for old, new in pairs), F())
            negative = sum((2 * max(old * new, F()) for old, new in pairs), F())
            radius2 = values[-1] ** 2
            workspace = array_bytes(distance) + array_bytes(negative) + array_bytes(radius2)
            output = int(distance <= radius2).to_bytes(8, "little")
    return {"status": status, "workspace_hex": workspace.hex(), "output_hex": output.hex()}


def observation(case, result):
    raw, initial_workspace, initial_output = arguments(case)
    if type(result) is not dict or set(result) != {"status", "workspace_hex", "output_hex"}:
        raise ValueError("complete independent result required")
    if type(result["status"]) is not int or result["status"] not in (0, 1, 3, 4):
        raise ValueError("internal invariant failure is not a valid-input oracle outcome")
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
