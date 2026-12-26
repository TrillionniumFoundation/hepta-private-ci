"""Independent whole-frame signed integer semantics; never imported by emitter."""

import struct

Q = 16777216
B = 67108864
REJECT = 4294967295


def transition(source, output, workspace):
    if (len(source), len(output), len(workspace)) != (128, 64, 0):
        return REJECT, output
    version, *encoded = struct.unpack("<16Q", source)
    v = [word - B for word in encoded]
    limits = (Q // 2, Q // 4, Q // 2, Q, Q, Q, Q) + (B,) * 8
    if version != 1 or any(abs(x) > limit for x, limit in zip(v, limits, strict=True)):
        return REJECT, output
    a, c, d, t0, t1, u0, u1, x0, x1, e00, e01, e10, e11, z0, z1 = v
    numerators = (a * x0 + t0 * u0, c * x0 + d * x1 + t1 * u1,
                  a * e00 + Q * u0, a * e01, c * e00 + d * e10,
                  c * e01 + d * e11 + Q * u1, a * z0 + Q * u0, d * z1 + Q * u1)
    result = tuple(n // Q for n in numerators)
    if any(abs(value) > B for value in result):
        return REJECT, output
    return 64, struct.pack("<8Q", *(value + B for value in result))
