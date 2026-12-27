"""Independent two-phase wire contract derived from the original Rust method.

This module never reads the authored Core or invokes a HIA implementation.
It does not supply a fallback for a production caller.
"""
import struct

REQUEST = 104
REPLY = 112
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
U64_MAX = (1 << 64) - 1


def agent_frame(actual, expected):
    assert len(actual) == len(expected) == 36
    return struct.pack("<4Q", 1, 1, 0, 0) + actual + expected


def expiry_frame(now, expiry):
    return struct.pack("<4Q", 1, 2, now, expiry) + bytes(72)


def expected(source, capacity):
    if len(source) != REQUEST:
        return INVALID, b""
    version, phase, now, expiry = struct.unpack("<4Q", source[:32])
    if version != 1:
        return INVALID, b""
    if phase == 1:
        if now != 0 or expiry != 0:
            return INVALID, b""
        action = 1 if source[32:68] == source[68:104] else 16
    elif phase == 2:
        if any(source[32:]):
            return INVALID, b""
        action = 17 if now >= expiry else 2
    else:
        return INVALID, b""
    if capacity < REPLY:
        return SHORT, b""
    return REPLY, source + struct.pack("<Q", action)


def well_formed_cases():
    canonical = b"00000000-0000-4000-8000-000000000000"
    for base in (canonical, bytes(36), bytes([255]) * 36, bytes(range(36))):
        yield "complete-agent-equality", agent_frame(base, base), REPLY + 17
        for index in range(36):
            for bit in (1, 128):
                altered = bytearray(base)
                altered[index] ^= bit
                yield "every-agent-byte-mismatch", agent_frame(base, bytes(altered)), REPLY
                yield "every-agent-byte-reversed-mismatch", agent_frame(bytes(altered), base), REPLY
    times = (0, 1, 2, 255, 256, (1 << 32) - 1, 1 << 32,
             (1 << 63) - 1, 1 << 63, U64_MAX - 1, U64_MAX)
    for now in times:
        for expiry in times:
            yield "full-u64-expiry-boundary", expiry_frame(now, expiry), REPLY + 3
    for bit in range(64):
        value = 1 << bit
        for now, expiry in ((value - 1, value), (value, value), (value, value - 1)):
            yield "every-expiry-bit-and-equality", expiry_frame(now, expiry), REPLY


def cases():
    yield from well_formed_cases()
    good = agent_frame(bytes(36), bytes(36))
    for length in range(REQUEST):
        yield "short-input-before-capacity", good[:length], 0
    for extra in range(1, 10):
        yield "trailing-input", good + bytes(extra), REPLY
    for capacity in range(REPLY):
        yield "short-output-unchanged", good, capacity
    for base in (good, expiry_frame(U64_MAX, U64_MAX)):
        for version in (0, 2, U64_MAX):
            altered = bytearray(base)
            altered[:8] = struct.pack("<Q", version)
            yield "bad-version-before-capacity", bytes(altered), 0
        for phase in (0, 3, U64_MAX):
            altered = bytearray(base)
            altered[8:16] = struct.pack("<Q", phase)
            yield "unknown-phase-before-capacity", bytes(altered), 0
    for offset in (16, 24):
        for bit in range(64):
            altered = bytearray(good)
            altered[offset:offset + 8] = struct.pack("<Q", 1 << bit)
            yield "agent-phase-time-must-be-zero", bytes(altered), REPLY
    for offset in range(32, REQUEST):
        for byte in (1, 255):
            altered = bytearray(expiry_frame(0, U64_MAX))
            altered[offset] = byte
            yield "expiry-phase-identity-must-be-zero", bytes(altered), REPLY
