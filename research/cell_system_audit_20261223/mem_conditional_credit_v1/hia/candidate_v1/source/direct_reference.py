"""Independent literal byte specification; imports no generator, emitter or wire."""
from fractions import Fraction

def evaluate(raw, *, output_capacity=128, workspace_length=0):
    if type(raw) is not bytes or len(raw) != 128 or workspace_length != 0:
        return 0xffffffff, None
    if output_capacity < 128:
        return 0xfffffffe, None
    values = [int.from_bytes(raw[i:i + 8], "little") for i in range(0, 128, 8)]
    if (raw[:8] != b"HPMDWI01" or values[1] != 1
        or any(values[i] != 0 for i in (3, 12, 13, 14, 15))
        or raw[32:64] == bytes(32) or raw[64:96] == bytes(32)):
        return 0xffffffff, None
    theta = int.from_bytes(raw[16:24], "little", signed=True)
    if not -(1 << 24) <= theta <= (1 << 24) or theta % 4:
        return 0xfffffffd, None
    exact = Fraction(theta, 4)
    if exact.denominator != 1:
        raise ArithmeticError("admitted grid is not exact")
    result = bytearray(raw)
    result[:8] = b"HPMDWO01"
    result[24:32] = exact.numerator.to_bytes(8, "little", signed=True)
    return 128, bytes(result)
