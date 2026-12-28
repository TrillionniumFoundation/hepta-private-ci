"""Independent bounded transport contract, not a HIA interpreter or verifier."""
import struct

REQUEST = 192
REPLY = 200
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
U64_MAX = (1 << 64) - 1


def frame(field, left, right, *, offset=0, count=0, expected=b"", actual=b""):
    assert len(expected) <= 64 and len(actual) <= 64
    words = (1, field, 1, left, right, 0, offset, count)
    return struct.pack("<8Q", *words) + expected.ljust(64, b"\0") + actual.ljust(64, b"\0")


def expected(source, capacity):
    if len(source) != REQUEST:
        return INVALID, b""
    version, field, kind, left, right, present, offset, count = struct.unpack("<8Q", source[:64])
    if version != 1 or field not in (1, 2, 3, 4, 5) or kind != 1 or present != 0:
        return INVALID, b""
    if field in (3, 4, 5) and (left != 32 or right != 32):
        return INVALID, b""
    if left != right:
        valid = offset == count == 0 and not any(source[64:])
        action = 16
    else:
        valid = offset < left or offset == left == 0
        valid = valid and count == min(64, left - offset)
        valid = valid and not any(source[64 + count:128]) and not any(source[128 + count:192])
        action = (1 if offset + count == left else 2) if source[64:128] == source[128:192] else 16
    if not valid:
        return INVALID, b""
    if capacity < REPLY:
        return SHORT, b""
    return REPLY, source + struct.pack("<Q", action)


def well_formed_cases():
    lengths = (0, 1, 31, 32, 63, 64, 65, 127, 128, 129, 193, 1_048_593, (1 << 32) - 1, U64_MAX)
    for field in (1, 2):
        for length in lengths:
            offsets = sorted({0, 64 if length > 64 else 0, max(0, length - 64)})
            for offset in offsets:
                count = min(64, length - offset)
                value = bytes((index + offset) % 251 for index in range(count))
                yield "complete-string-piece", frame(field, length, length, offset=offset, count=count, expected=value, actual=value), REPLY + 17
                if count:
                    for index in sorted({0, count // 2, count - 1}):
                        altered = bytearray(value)
                        altered[index] ^= 1
                        yield "complete-string-piece-mismatch", frame(field, length, length, offset=offset, count=count, expected=value, actual=bytes(altered)), REPLY
            for other in (0, 1, U64_MAX):
                if other != length:
                    yield "complete-string-length-mismatch", frame(field, length, other), REPLY
    for field in (3, 4, 5):
        for seed in (0, 1, 127, 255):
            value = bytes((seed + index) % 256 for index in range(32))
            yield "complete-decoded-digest", frame(field, 32, 32, count=32, expected=value, actual=value), REPLY
            for index in range(32):
                altered = bytearray(value)
                altered[index] ^= 1
                yield "each-decoded-digest-byte", frame(field, 32, 32, count=32, expected=value, actual=bytes(altered)), REPLY


def cases():
    yield from well_formed_cases()
    good = frame(3, 32, 32, count=32)
    for length in range(REQUEST):
        yield "short-input-before-capacity", good[:length], 0
    for extra in range(1, 10):
        yield "trailing-input", good + bytes(extra), REPLY
    for capacity in range(REPLY):
        yield "short-output-unchanged", good, capacity
    for index, value in ((0, 0), (0, 2), (1, 0), (1, 6), (1, U64_MAX), (2, 0), (2, 2), (5, 1), (5, U64_MAX)):
        changed = bytearray(good)
        changed[index * 8:(index + 1) * 8] = struct.pack("<Q", value)
        yield "malformed-header-before-capacity", bytes(changed), 0
    for field in (3, 4, 5):
        for left, right in ((0, 0), (31, 31), (33, 33), (32, 31), (31, 32), (U64_MAX, U64_MAX)):
            yield "digest-length-not-original-array", frame(field, left, right), REPLY
    for malformed in (
        frame(1, 0, 0, offset=1),
        frame(2, 63, 63, offset=64),
        frame(2, 64, 64, offset=64),
        frame(2, U64_MAX, U64_MAX, offset=U64_MAX),
        frame(2, 63, 63, count=64),
        frame(2, 65, 65, count=63),
        frame(2, 65, 66, count=1),
        frame(2, 0, 1, offset=1),
        frame(1, 1, 1, count=U64_MAX),
    ):
        yield "malformed-piece-extent", malformed, REPLY
    for base in (frame(1, 0, 0), frame(2, 0, 1)):
        for index in range(64, REQUEST):
            changed = bytearray(base)
            changed[index] = 1
            yield "empty-or-unequal-length-noncanonical-padding", bytes(changed), REPLY
    for count in (1, 31, 63):
        base = frame(2, count, count, count=count)
        for index in (64 + count, 127, 128 + count, 191):
            changed = bytearray(base)
            changed[index] = 1
            yield "final-piece-noncanonical-padding", bytes(changed), REPLY
    for index in range(96, 128):
        for physical in (index, index + 64):
            changed = bytearray(good)
            changed[physical] = 1
            yield "digest-tail-noncanonical-padding", bytes(changed), REPLY
