"""Deterministic real UTF-8 requests and separate raw numeric-domain boundaries."""
import itertools
import struct

MAX = (1 << 64) - 1


def valid():
    return dict(request_id="request._:-AZ09", principal_id="principal._:-az09",
                payload_digest="a" * 64, model="model", generation=1, limit=1)


def header(value):
    return struct.pack("<8Q", 1, *(len(value[key].encode()) for key in
                       ("request_id", "principal_id", "payload_digest", "model")),
                       value["generation"], value["limit"], 0)


def frame(value):
    body = b"".join(value[key].encode()[:capacity].ljust(capacity, b"\0")
                    for key, capacity in (("request_id", 128), ("principal_id", 128),
                                          ("payload_digest", 64)))
    result = header(value) + body
    assert len(result) == 384
    return result


def original_inputs(values):
    return b"".join(header(value) + b"".join(value[key].encode() for key in
                   ("request_id", "principal_id", "payload_digest", "model"))
                   for value in values)


def cases():
    values = [valid()]

    def add(**fields):
        value = valid()
        value.update(fields)
        values.append(value)

    for field in ("request_id", "principal_id"):
        for text in ["", "x", "x" * 127, "x" * 128, "x" * 129, "x" * 4096,
                     "._:-", "AZaz09", "é" * 64, "é" * 64 + "x", "中", "x\0y"]:
            add(**{field: text})
        for byte in range(128):
            add(**{field: chr(byte)})
    for text in ["", "a" * 63, "a" * 64, "a" * 65, "a" * 4096, "0" * 64,
                 "0" * 63 + "1", "0123456789abcdef" * 4, "A" * 64, "g" * 64,
                 "a" * 63 + "\0", "a" * 62 + "é"]:
        add(payload_digest=text)
    for position in range(64):
        for byte in ("0", "f", "A", "g", "\0"):
            add(payload_digest="a" * position + byte + "a" * (63 - position))
    for generation, model, limit in itertools.product(
            [0, 1, MAX],
            ["", "x", "x" * 255, "x" * 256, "x" * 257,
             "é" * 128, "é" * 128 + "x", "\0", "\0" * 256],
            [0, 1, 256, 257, MAX]):
        add(generation=generation, model=model, limit=limit)
    invalid = [dict(request_id=""), dict(principal_id=""),
               dict(payload_digest="0" * 64), dict(generation=0), dict(limit=0)]
    for first in range(5):
        for second in range(first, 5):
            value = valid()
            value.update(invalid[first])
            value.update(invalid[second])
            values.append(value)
    unique = {}
    for value in values:
        unique.setdefault(tuple(value.items()), value)
    return list(unique.values())


def malformed(valid_frame):
    for size in [0, 1, 7, 8, 63, 64, 127, 128, 319, 320, 383]:
        yield f"source-short-{size}", valid_frame[:size]
    yield "source-long", valid_frame + b"x"
    for index, values in [(0, [0, 2, MAX]), (7, [1, MAX])]:
        for value in values:
            bad = bytearray(valid_frame)
            struct.pack_into("<Q", bad, index * 8, value)
            yield f"header-{index}-{value}", bytes(bad)


def numeric_domain(valid_frame):
    # These full-width raw lengths are not allocated as Rust strings. The exact
    # original Rust comparisons establish their oversize equivalence class.
    for word, status in [(1, 1), (2, 2), (3, 3), (4, 4), (6, 5)]:
        data = bytearray(valid_frame)
        struct.pack_into("<Q", data, word * 8, MAX)
        yield f"u64-max-word-{word}", bytes(data), status
    # Unused identity padding is ignored semantically but remains reply-bound.
    for position in [191, 319]:
        data = bytearray(valid_frame)
        data[position] = 255
        yield f"unused-padding-{position}", bytes(data), 0
