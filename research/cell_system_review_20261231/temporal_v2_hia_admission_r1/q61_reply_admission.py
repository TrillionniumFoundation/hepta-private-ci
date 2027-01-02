"""Numeric admission for the frozen 64/112-byte Temporal V2 HIA scalar ABI.

This verifies a returned value. It does not execute HIA, compute a replacement
transition quotient, admit an owner, or price local work. The caller still owns
the full typed checkpoint, sequence, time, definition, and action bindings.
"""

import struct

F = 1 << 37
H = 1 << 27
LIMIT = 1 << 64
U64_MAX = LIMIT - 1
MAX_TAU = 86_400_000_000
I128_MIN = -(1 << 127)
I128_MAX = (1 << 127) - 1


class Rejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Rejected(message)


def bounded_integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def checked_i128(value):
    require(I128_MIN <= value <= I128_MAX, "checked i128 arithmetic")
    return value


def admits_transition(tau, dt, old, drive, state):
    """Check whole-value trunc0 using only bounded products and inequalities."""
    if not all((
        bounded_integer(tau, 1, MAX_TAU),
        bounded_integer(dt, 1, U64_MAX),
        bounded_integer(old, -LIMIT, LIMIT),
        bounded_integer(drive, -H, H),
        bounded_integer(state, -LIMIT, LIMIT),
    )):
        return False
    target = drive * F
    denominator = tau + dt
    numerator = tau * (old - target)
    try:
        product = checked_i128(denominator * (state - target))
        residual = checked_i128(numerator - product)
    except Rejected:
        return False
    if state > 0:
        return 0 <= residual < denominator
    if state < 0:
        return -denominator < residual <= 0
    return -denominator < residual < denominator


def decode_request(source):
    require(type(source) is bytes and len(source) == 64, "exact source shape")
    version, previous, tau, dt = struct.unpack_from("<4Q", source)
    old = int.from_bytes(source[32:48], "little", signed=True)
    drive, prediction = struct.unpack_from("<2q", source, 48)
    require(version == 2 and previous in (0, 1), "version or previous flag")
    require(1 <= tau <= MAX_TAU, "time constant")
    require(-LIMIT <= old <= LIMIT, "old state domain")
    require(-H <= drive <= H and -H <= prediction <= H, "readout domain")
    require((previous == 1 and dt > 0) or
            (previous == 0 and dt == 0 and old == 0), "initial state or interval")
    return previous, tau, dt, old, drive, prediction


def admit_reply(source, reply, written):
    """Return admitted scalar fields; every byte of the ABI has a bound/check."""
    previous, tau, dt, old, drive, prediction = decode_request(source)
    require(type(reply) is bytes and len(reply) == 112, "exact reply shape")
    require(type(written) is int and written == 112, "exact native write length")
    require(reply[:64] == source, "complete original request echo")
    state = int.from_bytes(reply[64:80], "little", signed=True)
    require(-LIMIT <= state <= LIMIT, "new state domain")
    if previous:
        require(admits_transition(tau, dt, old, drive, state), "transition residual")
    else:
        require(state == drive * F, "initial transition")
    projection = abs(state) >> 37
    if state < 0:
        projection = -projection
    activation, error, active, rounds = struct.unpack_from("<q3Q", reply, 80)
    require(activation == projection, "Q24 projection")
    require(error == abs(activation - prediction), "prediction error")
    require(active == int(activation > 0), "active flag")
    require(rounds == (102 if previous else 0), "frozen division-round profile")
    return {"state_q61": state, "activation_q24": activation,
            "prediction_error_q24": error, "active": active,
            "division_rounds": rounds}
