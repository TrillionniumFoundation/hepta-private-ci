import hashlib
import json
import struct

TARGET = "affine159_q96"
INPUT_SIZE, OUTPUT_SIZE, FRACTION_BITS = 3496, 232, 96
LABELS = ("teacher_support_direct__both_budgets", "teacher_support_direct", "teacher_support_adam")
PARAMETER_PINS = dict(zip(LABELS, (
    "f551e8adf2e77ac69a79dd2c6c7d7066984feded3ce1728d534d3bbaa7382e89",
    "9aab1f9033f564c9d0b20fd856cb4d0b7614604b4ee92e5eb809d1d32347b142",
    "202a5653541a1bb23b5ac4234527ba4ae71117348f06b7382321f16f0d829d3d")))

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

class TransportRefused(ValueError):
    def __init__(self, code, index):
        self.code, self.index = code, index
        super().__init__(code)

def integer_word(word, index):
    exponent, significand = (word >> 52) & 2047, word & ((1 << 52) - 1)
    if exponent == 2047:
        raise TransportRefused("NONFINITE", index)
    if exponent:
        significand |= 1 << 52
    shift = (exponent if exponent else 1) - 979
    if shift < 0:
        if significand % (1 << -shift):
            raise TransportRefused("Q96_UNREPRESENTABLE", index)
        numerator = significand >> -shift
    else:
        numerator = significand << shift
    if numerator > 1 << 101:
        raise TransportRefused("ABS_VALUE_OVER_32", index)
    return -numerator if word >> 63 else numerator

def pack(parameters, features, parent_scores, tick, mask):
    if (len(parameters), len(features), len(parent_scores)) != (1272, 424, 48):
        raise ValueError("complete 159/53/6 F64LE words required")
    if type(tick) is not int or type(mask) is not int or not 0 <= tick <= 255 or not 0 <= mask <= 255:
        raise ValueError("typed tick and complete mask required")
    words = struct.unpack("<218Q", parameters + features + parent_scores)
    payload = b"".join(integer_word(word, index).to_bytes(16, "little", signed=True) for index, word in enumerate(words))
    return b"A1" + bytes((tick, mask)) + bytes(4) + payload

def decode(output):
    if len(output) != OUTPUT_SIZE or output[2:8] != bytes(6):
        raise ValueError("invalid native output extent or reserved bytes")
    return output[0], output[1], [int.from_bytes(output[8 + action * 32:40 + action * 32], "little", signed=True) for action in range(6)]
