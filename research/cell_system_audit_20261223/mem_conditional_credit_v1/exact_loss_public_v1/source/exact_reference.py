"""Independent expanded-polynomial byte specification; no emitter/native import."""
from fractions import Fraction


def evaluate(raw, *, output_capacity=192, workspace_length=0):
    if type(raw) is not bytes or len(raw) != 192 or workspace_length != 0 or output_capacity < 192:
        return 0, None
    words = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, 192, 8)]
    if (raw[:8] != b"HPMCLI01" or words[1] != 1
            or raw[48:80] == bytes(32) or raw[80:112] == bytes(32)
            or any(words[i] != 0 for i in range(14, 24))):
        return 0, None
    n = words[2]
    old, new, targets = (int.from_bytes(raw[i:i + 8], "little", signed=True)
                         for i in (24, 32, 40))
    q = 16777216
    if (not 1 <= n <= 256 or not -q <= old <= q or not -q <= new <= q
            or old % 4 or new % 4):
        return 0, None
    if not -(n * (q // 4)) <= targets <= n * (q // 4):
        return 0, None
    # Expand the two sums of squares; their identical sum(y_i**2) cancels.
    before = n * Fraction(old, 4) ** 2 - 2 * Fraction(old, 4) * targets
    after = n * Fraction(new, 4) ** 2 - 2 * Fraction(new, 4) * targets
    exact = after - before
    if exact.denominator != 1 or not -(1 << 54) <= exact.numerator <= (1 << 54):
        raise ArithmeticError("admitted exact loss bound")
    result = bytearray(raw)
    result[:8] = b"HPMCLO01"
    result[112:120] = exact.numerator.to_bytes(8, "little", signed=True)
    relation = 1 if exact < 0 else 2 if exact > 0 else 0
    result[120:128] = relation.to_bytes(8, "little")
    return 192, bytes(result)
