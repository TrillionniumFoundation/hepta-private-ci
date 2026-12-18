"""Pure host Fraction oracle for the terminal ABI; never invokes native code."""

from fractions import Fraction as F
import struct

Q, LIMIT, SIZE = 1 << 24, 8 << 24, 200
MAGIC = int.from_bytes(b"HICU24V1", "little")
MATRIX = [[F(1, 2), F(3, 8)], [F(-3, 8), F(1, 2)]]
FAMILIES = ("impulse_first", "impulse_second", "constant_opposed", "quarter_turn")
PARAMETERS = ((Q, 0), (0, Q), (Q, -Q))
TARGETS = (0, Q // 2, -Q // 2)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    return value


def frame(theta, target, state, horizon):
    return struct.pack("<4Q10q", MAGIC, 1, horizon, 0, *theta, target, 0, *state) + struct.pack("<11Q", *([0xA5A5A5A5A5A5A5A5] * 11))


def reference(raw):
    if len(raw) != SIZE:
        return None
    magic, version, horizon, reserved = struct.unpack_from("<4Q", raw)
    fields = struct.unpack_from("<10q", raw, 32)
    if (magic != MAGIC or version != 1 or not 1 <= horizon <= 32 or reserved or fields[3]
            or any(abs(value) > Q for value in fields[:3])
            or any(abs(value) > LIMIT for value in fields[4:])):
        return None
    theta = fields[:2]
    error = fields[5] - fields[2]
    squared = error * error
    gradient = [round(F(error * value, Q)) for value in fields[8:10]]
    step = [-round(F(value, 4)) for value in gradient]
    proposed = [theta[i] + step[i] for i in range(2)]
    descent, decision = 0, 0
    if any(abs(value) > Q for value in proposed):
        reason = 1
    elif not any(step):
        reason = 2
    else:
        require(all(abs(value) <= 2 * Q for value in step), "step box proof failed")
        terms = [9 * sum(a * b for a, b in zip(gradient, step)),
                 621 * sum(map(abs, step)), 32 * sum(value * value for value in step)]
        require(sum(map(abs, terms)) < 1 << 60, "sufficient-descent width proof failed")
        descent = sum(terms)
        decision, reason = (1, 0) if descent < 0 else (0, 3)
    require(squared <= 81 * Q * Q and all(abs(v) <= 72 * Q for v in gradient), "terminal bound failed")
    values = [round(F(squared, 2 * Q)), squared, *gradient, *step, *proposed, descent, decision, reason]
    expected = bytearray(raw)
    struct.pack_into("<9q2Q", expected, 112, *values)
    return bytes(expected), {"loss_q24": values[0], "squared_error_q48": squared,
        "gradient_q24": gradient, "step_q24": step, "proposed_theta_q24": proposed,
        "descent_check": descent, "decision": decision, "reason": reason}


def development_cases():
    return (("accept", "impulse_first", 2, (Q, 0), 0, 0),
            ("box_no_update", "impulse_first", 2, (Q, 0), -Q // 2, 1),
            ("small_no_update", "impulse_second", 1, (0, 3), 0, 3),
            ("late_reject", "impulse_first", 2, (Q, 0), 0, None))


def invalid_cases():
    original = frame((0, 0), 0, (0,) * 6, 1)
    yield "short", original[:-1]
    yield "oversized", original + b"x"
    for name, offset, value, form in (("magic", 0, 0, "<Q"), ("horizon", 16, 0, "<Q"),
            ("theta", 32, Q + 1, "<q"), ("target", 48, -Q - 1, "<q"),
            ("late_sensitivity", 104, LIMIT + 1, "<q"), ("reserved", 56, 1, "<q")):
        raw = bytearray(original)
        struct.pack_into(form, raw, offset, value)
        yield name, bytes(raw)
