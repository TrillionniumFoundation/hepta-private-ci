"""Independent bounded-transport model, not a HIA interpreter or writer."""
import struct

REQUEST = 192
REPLY = 200
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
SCALARS = (1, 6, 7, 8)
BYTES = (2, 3, 4, 5, 10, 11)
VALUES = (0, 1, 63, 64, 65, (1 << 32) - 1, (1 << 64) - 2, (1 << 64) - 1)


def frame(field, kind, left, right, present=0, offset=0, count=0, actual=b"", expected=b""):
    assert len(actual) <= 64 and len(expected) <= 64
    return struct.pack("<8Q", 1, field, kind, left, right, present, offset, count) + actual.ljust(64, b"\0") + expected.ljust(64, b"\0")


def expected(source, capacity):
    if len(source) != REQUEST:
        return INVALID, b""
    abi, field, kind, left, right, present, offset, count = struct.unpack("<8Q", source[:64])
    if abi != 1 or (field, kind) not in tuple((field, 0) for field in SCALARS) + tuple((field, 1) for field in BYTES) + ((9, 2),):
        return INVALID, b""
    if kind == 0:
        valid = present == offset == count == 0 and not any(source[64:])
        action = 1 if left == right else 16
    elif kind == 2:
        valid = present in (0, 1) and (present == 1 or left == 0) and offset == count == 0 and not any(source[64:])
        action = 1 if present == 0 or left < right else 16
    else:
        if left != right:
            valid = present == offset == count == 0 and not any(source[64:])
            action = 16
        else:
            valid = present == 0 and (offset < left or offset == left == 0)
            valid = valid and count == min(64, left - offset)
            valid = valid and not any(source[64 + count:128]) and not any(source[128 + count:192])
            action = (1 if offset + count == left else 2) if source[64:128] == source[128:192] else 16
    if not valid:
        return INVALID, b""
    if capacity < REPLY:
        return SHORT, b""
    return REPLY, source + struct.pack("<Q", action)


def well_formed_cases():
    for field in SCALARS:
        for left in VALUES:
            for right in VALUES:
                yield "complete-u64-scalar", frame(field, 0, left, right), REPLY
    for generation in VALUES:
        yield "absent-inherited-source", frame(9, 2, 0, generation), REPLY
        for source in VALUES:
            yield "complete-inherited-order", frame(9, 2, source, generation, present=1), REPLY
    for field in BYTES:
        for length in (*VALUES, 127, 128, 129, 512, 1_048_593):
            offsets = sorted({0, 64 if length > 64 else 0, max(0, length - 64)})
            for offset in offsets:
                count = min(64, length - offset)
                original = bytes((index + offset) % 251 for index in range(count))
                yield "complete-byte-piece", frame(field, 1, length, length, offset=offset, count=count, actual=original, expected=original), REPLY + 17
                if count:
                    for changed_at in sorted({0, count // 2, count - 1}):
                        changed = bytearray(original)
                        changed[changed_at] ^= 1
                        yield "byte-piece-mismatch", frame(field, 1, length, length, offset=offset, count=count, actual=original, expected=bytes(changed)), REPLY
            for other in (0, 1, (1 << 64) - 1):
                if other != length:
                    yield "different-full-byte-lengths", frame(field, 1, length, other), REPLY


def cases():
    yield from well_formed_cases()
    good = frame(1, 0, 7, 7)
    for length in range(REQUEST):
        yield "short-input-before-output-capacity", good[:length], 0
    for length in range(1, 10):
        yield "trailing-input", good + b"\0" * length, REPLY
    for capacity in range(REPLY):
        yield "short-output-untouched", good, capacity
    for index, value in ((0, 0), (0, 2), (1, 0), (1, 12), (2, 1), (2, 3), (5, 1), (6, 1), (7, 1)):
        changed = bytearray(good)
        changed[index * 8:(index + 1) * 8] = struct.pack("<Q", value)
        yield "malformed-domain-before-capacity", bytes(changed), 0
    for invalid in (
        frame(9, 2, 1, 7), frame(9, 2, 0, 7, present=2),
        frame(2, 1, 0, 0, offset=1), frame(2, 1, 63, 63, offset=64),
        frame(2, 1, 64, 64, offset=64), frame(2, 1, (1 << 64) - 1, (1 << 64) - 1, offset=(1 << 64) - 1),
        frame(2, 1, 63, 63, count=64), frame(2, 1, 65, 65, count=63),
        frame(2, 1, 65, 66, count=1), frame(2, 1, 0, 1, offset=1),
        frame(2, 1, 0, 0, present=1), frame(2, 1, 1, 1, count=(1 << 64) - 1),
    ):
        yield "malformed-byte-or-inherited-shape", invalid, REPLY
    for base in (good, frame(9, 2, 0, 7), frame(2, 1, 0, 0), frame(2, 1, 0, 1)):
        for index in range(64, REQUEST):
            changed = bytearray(base)
            changed[index] = 1
            yield "noncanonical-padding", bytes(changed), REPLY
    for count in (1, 31, 63):
        base = frame(5, 1, count, count, count=count)
        for index in (64 + count, 127, 128 + count, 191):
            changed = bytearray(base)
            changed[index] = 1
            yield "noncanonical-final-piece-padding", bytes(changed), REPLY
