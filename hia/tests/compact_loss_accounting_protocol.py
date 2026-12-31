"""Lossless complete-report transport and raw ABI framing; no numeric oracle."""
import struct

SOURCE = 128
REPLY = 160
WORK = 0
MAXIMUM = 1048576
INVALID = (1 << 32) - 1
SHORT = INVALID - 1

def word(data, at):
    return struct.unpack_from("<Q", data, at)[0]

def put(data, at, value):
    assert 0 <= value < (1 << 64)
    struct.pack_into("<Q", data, at, value)

def records(values):
    values = list(values)
    return struct.pack("<Q", len(values)) + b"".join(struct.pack("<Q", len(v)) + v for v in values)

def split_records(raw):
    assert len(raw) >= 8
    count = word(raw, 0)
    assert count <= (len(raw) - 8) // 8
    at, values = 8, []
    for _ in range(count):
        assert at + 8 <= len(raw)
        size = word(raw, at)
        at += 8
        assert size <= len(raw) - at
        values.append(raw[at:at + size])
        at += size
    assert at == len(raw)
    return values
