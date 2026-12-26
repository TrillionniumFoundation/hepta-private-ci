"""Independent symbolic oracle for the twelve frozen LDL packet identities.

This is not an LDL implementation or a generic linear-solve oracle.
It uses exact rational formulae for the prescribed inputs and closed-form
last-block scratch/output states. No fixture or expected buffer is generated at import time.
"""
from fractions import Fraction
import hashlib

N = 53
INPUT_BYTES = 68696
WORKSPACE_BYTES = 13144
OUTPUT_BYTES = 1272
FUNCTION = "ldl159_rne"
SIGN = 1 << 63
ONE = 0x3ff0000000000000
TWO = 0x4000000000000000
HALF = 0x3fe0000000000000
EIGHT = 0x4020000000000000
ONE_OVER_64 = 0x3f90000000000000
THREE_OVER_128 = 0x3f98000000000000
R_NUMERATOR = 708199901541993
R_WORD = (1022 << 52) | ((R_NUMERATOR << 3) - (1 << 52))
MARKER = bytes.fromhex("a55ac33c969669a5")
REGISTRY = {
    "mixed_interior": 0,
    "active_common_lambda": 0,
    "zero_rhs": 0,
    "late_pivot_refusal": 7,
    "input_short": 3,
    "workspace_short": 3,
    "output_short": 3,
    "nonfinite_input": 1,
    "negative_lambda": 5,
    "asymmetric_gram": 6,
    "first_zero_pivot": 7,
    "first_add_overflow": 2,
}


def encode_exact(value):
    """Encode only an exact normal dyadic; no nearest rounding is performed."""
    value = Fraction(value)
    if not value:
        return 0
    sign = SIGN if value < 0 else 0
    value = abs(value)
    n, d = value.numerator, value.denominator
    if d & (d - 1):
        raise ValueError("symbolic fixture must be dyadic")
    nbits = n.bit_length()
    exponent = nbits - d.bit_length()
    if nbits > 53 or not -1022 <= exponent <= 1023:
        raise ValueError("symbolic fixture must be exact and normal")
    return sign | ((exponent + 1023) << 52) | ((n << (53 - nbits)) - (1 << 52))


def pack(words):
    return b"".join(word.to_bytes(8, "little") for word in words)


def prescribed_input(name):
    """Formula reconstruction independent of CASES.py and of any LDL kernel."""
    active = name == "active_common_lambda"
    zero = name == "zero_rhs"
    late = name == "late_pivot_refusal"
    words = []
    for block in range(3):
        for i in range(N):
            for j in range(N):
                if active:
                    value = (1, 3, 7)[block] if i == j else 0
                elif block == 0:
                    value = (1 << (i % 4)) if i == j else 0
                elif block == 1:
                    value = min(i, j) + 1
                elif late:
                    value = 1 if i == j else 0
                elif i < 2 and j < 2:
                    value = ((Fraction(2), Fraction(1)),
                             (Fraction(1), Fraction(5, 2)))[i][j]
                else:
                    value = 1 if i == j else 0
                word = encode_exact(value)
                if not active and block == 0 and (i, j) == (0, 1):
                    word = SIGN
                if late and (block, i, j) == (2, 0, 0):
                    word = SIGN
                if name == "asymmetric_gram" and (block, i, j) == (2, 52, 51):
                    word = ONE
                if name == "first_zero_pivot" and (block, i, j) == (0, 0, 0):
                    word = 0
                if name == "first_add_overflow" and (block, i, j) == (0, 0, 0):
                    word = 0x7fefffffffffffff
                words.append(word)
    for block in range(3):
        for i in range(N):
            if active:
                value = Fraction(R_NUMERATOR, 1 << 49) if block == i == 0 else 0
            elif zero or (late and block == 2):
                value = 0
            elif block == 0:
                value = Fraction(1 << (i % 4), 64)
            elif block == 1:
                # Sum of the first i+1 integers, then the constant suffix.
                value = Fraction(sum(range(1, i + 2)) + (52 - i) * (i + 1), 64)
            elif i == 0:
                value = Fraction(3, 64)
            elif i == 1:
                value = Fraction(7, 128)
            else:
                value = Fraction(1, 64)
            word = encode_exact(value)
            if name == "nonfinite_input" and (block, i) == (2, 52):
                word = 0x7ff8000000000001
            words.append(word)
    multiplier = ONE if active else 0
    if name == "negative_lambda":
        multiplier = SIGN | ONE
    if name == "first_add_overflow":
        multiplier = 0x7fefffffffffffff
    words.append(multiplier)
    raw = pack(words)
    if len(raw) != INPUT_BYTES:
        raise ValueError("independent input reconstruction extent")
    return raw[:-1] if name == "input_short" else raw


def buffers(case):
    if case.get("function") != FUNCTION or type(case.get("id")) is not str:
        raise ValueError("frozen LDL entry required")
    prefix = FUNCTION + ":"
    if not case["id"].startswith(prefix):
        raise ValueError("case identity prefix")
    name = case["id"][len(prefix):]
    if name not in REGISTRY:
        raise ValueError("not a registered symbolic fixture")
    arguments = case.get("arguments")
    if type(arguments) is not list or len(arguments) != 3:
        raise ValueError("one input and two independent mutable buffers required")
    decoded = []
    for argument in arguments:
        if type(argument) is not dict or set(argument) != {"bytes_hex"}:
            raise ValueError("frozen byte descriptor required")
        spelling = argument["bytes_hex"]
        if type(spelling) is not str:
            raise ValueError("byte hex must be text")
        raw = bytes.fromhex(spelling)
        if raw.hex() != spelling:
            raise ValueError("canonical lowercase byte hex required")
        decoded.append(raw)
    return name, tuple(decoded)


def expected(case):
    name, (raw, initial_workspace, initial_output) = buffers(case)
    if case.get("contract_expected_status") != REGISTRY[name]:
        raise ValueError("status declaration differs from fixed symbolic identity")
    prescribed_workspace = bytes([0xa5]) * (WORKSPACE_BYTES - (name == "workspace_short"))
    prescribed_output = MARKER * 159
    if name == "output_short":
        prescribed_output = prescribed_output[:-1]
    if raw != prescribed_input(name):
        raise ValueError("input is not the frozen symbolic packet")
    if initial_workspace != prescribed_workspace or initial_output != prescribed_output:
        raise ValueError("initial workspace/output identity mismatch")
    workspace, output = initial_workspace, initial_output
    if name in ("mixed_interior", "zero_rhs"):
        lower = [HALF] + [0] * 1377
        diagonal = [TWO, TWO] + [ONE] * 51
        if name == "mixed_interior":
            divided_rhs = [THREE_OVER_128] + [ONE_OVER_64] * 52
            solution = [ONE_OVER_64] * 159
        else:
            divided_rhs = [0] * 53
            solution = [0] * 159
        workspace = pack(lower + diagonal + divided_rhs + solution)
        output = pack(solution)
    elif name == "active_common_lambda":
        solution = [R_WORD] + [0] * 158
        workspace = pack([0] * 1378 + [EIGHT] * 53 + [0] * 53 + solution)
        output = pack(solution)
    elif name == "late_pivot_refusal":
        divided_rhs = [encode_exact(Fraction(53 - i, 64)) for i in range(53)]
        prefix = pack([ONE] * 1378 + [ONE] * 53 + divided_rhs +
                      [ONE_OVER_64] * 106)
        workspace = prefix + initial_workspace[len(prefix):]
    if len(workspace) != len(initial_workspace) or len(output) != len(initial_output):
        raise ValueError("symbolic expectation changed an extent")
    return {"status": REGISTRY[name], "workspace_hex": workspace.hex(),
            "output_hex": output.hex()}


def observation(case, result):
    name, (raw, initial_workspace, initial_output) = buffers(case)
    if set(result) != {"status", "workspace_hex", "output_hex"}:
        raise ValueError("complete symbolic result required")
    if result["status"] != REGISTRY[name]:
        raise ValueError("unregistered result status")
    workspace = bytes.fromhex(result["workspace_hex"])
    output = bytes.fromhex(result["output_hex"])
    if len(workspace) != len(initial_workspace) or len(output) != len(initial_output):
        raise ValueError("symbolic buffer extent mismatch")
    def buffer(index, kind, data):
        return {"argument": index, "kind": kind, "byte_length": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
    return {
        "status": "returned",
        "values": [result["status"]],
        "buffers": [
            buffer(0, "readbuf", raw),
            buffer(1, "mutbuf", workspace),
            buffer(2, "mutbuf", output),
        ],
    }
