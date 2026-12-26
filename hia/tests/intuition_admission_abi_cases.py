"""Structural cases for the separate calibrated-admission borrowed-buffer ABI."""
import struct

MASK = (1 << 64) - 1


def word(raw, index, value):
    changed = bytearray(raw)
    struct.pack_into('<Q', changed, index * 8, value)
    return bytes(changed)


def malformed(valid):
    count = struct.unpack_from('<Q', valid, 8)[0]
    assert 1 <= count <= 128 and len(valid) == 800 + 168 * count
    for length in range(800):
        yield f'header-prefix-{length}', valid[:length]
    for length in [800, 801, len(valid) - 1]:
        yield f'missing-row-{length}', valid[:length]
    for extra in [1, 8, 168]:
        yield f'extra-tail-{extra}', valid + bytes(extra)
    for schema in [0, 2, MASK]:
        yield f'schema-{schema}', word(valid, 0, schema)
    for reserved in [1, MASK]:
        yield f'reserved-{reserved}', word(valid, 15, reserved)
    for index in [2, 8, 12, 13, 14]:
        for value in [1 << 32, MASK]:
            yield f'u32-slot-{index}-{value}', word(valid, index, value)
    for count in [0, 129, MASK]:
        yield f'invalid-count-with-row-{count}', word(valid, 1, count)
    for index in range(struct.unpack_from('<Q', valid, 8)[0]):
        start = 800 + 168 * index
        for length in [0, 129, MASK]:
            changed = bytearray(valid)
            struct.pack_into('<Q', changed, start, length)
            yield f'id-length-{index}-{length}', bytes(changed)
        length = struct.unpack_from('<Q', valid, start)[0]
        if length < 128:
            for padding_index in sorted({start + 8 + length, start + 135}):
                changed = bytearray(valid)
                changed[padding_index] = 1
                yield f'id-padding-{index}-{padding_index}', bytes(changed)


def raw_boundary_cases(valid):
    """ABI-only count and byte-domain cases; no complete typed-oracle claim."""
    for count in [0, 129, (1 << 32) - 1, 1 << 32, MASK]:
        header = word(valid[:800], 1, count)
        yield f'count-{count}', header, struct.pack('<3Q', 1, count, 1)
        # Required digests cannot outrank the invalid actual count.
        cleared = header[:128] + bytes(672)
        yield f'count-before-zero-digests-{count}', cleared, struct.pack('<3Q', 1, count, 1)
    support = valid[936:968]
    assert len(support) == 32 and any(support)
    for index, (left, right) in enumerate([
        (b'\0', b'\xff'), (b'\xff', b'\0'), (b'\x80', b'\x7f'),
        (b'\x80', b'\x80\0'), (b'\x01' * 127, b'\x01' * 128),
    ]):
        header = word(word(valid[:800], 1, 2), 2, 2)
        rows = b''.join(struct.pack('<Q', len(name)) + name.ljust(128, b'\0') + support
                        for name in [left, right])
        # These exercise only the documented opaque-byte ABI. The supplied
        # digest operands remain equal; this is not a complete typed request.
        status = 0 if left < right else 513
        yield f'opaque-byte-order-{index}', header + rows, struct.pack('<3Q', 1, 2, status)
