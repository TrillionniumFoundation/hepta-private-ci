"""Deterministic original-helper inputs; no canonical byte encoder lives here."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import random
import struct

U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
LIMIT = 134_217_728
CAPACITY = 1 << 20
ROWS_PER_CALL = 1024
ALPHABET = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-:"
ROW_WIDTHS = {1: 504, 3: 312, 5: 312, 7: 272}
DOMAINS = {
    0: b"hepta.prompt-optimizer.local-shadow-candidates.v2",
    2: b"hepta.prompt-optimizer.local-shadow-interactions.v2",
    4: b"hepta.prompt-optimizer.local-shadow-hard-constraints.v2",
    6: b"hepta.prompt-optimizer.local-shadow-proposal.v2",
}
VALUES = (0, 1, (1 << 31) - 1, 1 << 31, U32, 1 << 32,
          (1 << 63) - 1, 1 << 63, U64 - 1, U64)


@dataclass(frozen=True)
class Case:
    label: str
    frames: tuple[bytes, ...]


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def word(raw, offset):
    return struct.unpack_from("<Q", raw, offset)[0]


def identifier(value):
    assert 1 <= len(value) <= 128 and all(c in ALPHABET for c in value)
    return words(len(value)) + value + bytes(128 - len(value))


def name(index, length):
    return bytes(ALPHABET[(index * 7 + position) % len(ALPHABET)] for position in range(length))


def digest(seed):
    return bytes((seed + index * 11) % 256 for index in range(32))


def header(op, total, cursor=0, count=0, width=0):
    return words(1, op, total, cursor, count, width, 0, 0)


def row(operation, index, length=8, random_source=None):
    if random_source is None:
        ids = [name(index + shift, length) for shift in range(3)]
        gain = VALUES[index % len(VALUES)]
        cost = VALUES[(index + 3) % len(VALUES)]
        first, second = digest(index), digest(index + 131)
        admitted, legal, tag = index % 2, (index // 2) % 2, index % 2
    else:
        rng = random_source
        ids = [bytes(rng.choice(ALPHABET) for _ in range(length)) for _ in range(3)]
        gain, cost = rng.getrandbits(64), rng.getrandbits(64)
        first, second = rng.randbytes(32), rng.randbytes(32)
        admitted, legal, tag = rng.randrange(2), rng.randrange(2), rng.randrange(2)
    if operation == 1:
        raw = (b"".join(identifier(value) for value in ids) + words(admitted, legal, gain, cost)
               + first + second)
    elif operation == 3:
        raw = identifier(ids[0]) + identifier(ids[1]) + words(gain) + first
    elif operation == 5:
        raw = words(tag) + identifier(ids[0]) + identifier(ids[1]) + first
    elif operation == 7:
        raw = identifier(ids[0]) + identifier(ids[1])
    else:
        raise ValueError("row operation")
    assert len(raw) == ROW_WIDTHS[operation]
    return raw


def stream(label, op, supplied_rows, *, length=8, seed=0, batch=ROWS_PER_CALL, empty_chunks=False):
    assert op in DOMAINS and 1 <= batch <= ROWS_PER_CALL
    total = len(supplied_rows)
    first = header(op, total)
    if op == 0:
        first += words((total + seed) & U32) + identifier(name(seed + 3, length))
        first += digest(seed) + digest(seed + 1)
    elif op == 6:
        first += identifier(name(seed + 5, length))
        first += digest(seed + 2) + digest(seed + 3) + digest(seed + 4)
        first += words(VALUES[seed % len(VALUES)], VALUES[(seed + 7) % len(VALUES)])
        first += identifier(name(seed + 11, length)) + words((total + seed) & U32)
        first += digest(seed + 5) + digest(seed + 6) + digest(seed + 7)
    frames = [first]
    row_op, width = op + 1, ROW_WIDTHS[op + 1]
    if empty_chunks:
        frames.append(header(row_op, total, 0, 0, width))
    for cursor in range(0, total, batch):
        part = supplied_rows[cursor:cursor + batch]
        assert all(len(item) == width for item in part)
        frames.append(header(row_op, total, cursor, len(part), width) + b"".join(part))
        if empty_chunks:
            frames.append(header(row_op, total, cursor + len(part), 0, width))
    if op == 6:
        frames.append(header(8, total, total) + words(VALUES[(seed + 1) % len(VALUES)],
                                                     VALUES[(seed + 2) % len(VALUES)],
                                                     VALUES[(seed + 3) % len(VALUES)]))
    assert all(len(frame) <= 516_160 for frame in frames)
    return Case(label, tuple(frames))


def changed(case, label, frame_index, offset, value):
    frames = list(case.frames)
    raw = bytearray(frames[frame_index])
    raw[offset:offset + len(value)] = value
    frames[frame_index] = bytes(raw)
    return Case(label, tuple(frames))


def cases():
    counts = (0, 1, 2, 15, 16, 17, 126, 127, 128, 129, 511, 512, 513,
              1023, 1024, 1025, 2048, 2049)
    for op in DOMAINS:
        for count in counts:
            for length in (1, 128):
                yield stream(f"length/{op}/{count}/{length}", op,
                             [row(op + 1, index, length) for index in range(count)],
                             length=length, seed=count)
        for length in range(2, 128):
            yield stream(f"id-length/{op}/{length}", op, [row(op + 1, length, length)],
                         length=length, seed=length)
        values = [row(op + 1, index, 17) for index in range(3)]
        for order, items in (("forward", values), ("reverse", list(reversed(values))),
                             ("duplicate", [values[0]] * 3)):
            yield stream(f"order/{op}/{order}", op, items, length=17)
        for batch in (1, 7, 1023, 1024):
            yield stream(f"partition/{op}/{batch}", op,
                         [row(op + 1, index, 8) for index in range(1025)], batch=batch)
        yield stream(f"empty-segments/{op}", op,
                     [row(op + 1, index, 8) for index in range(3)], batch=1, empty_chunks=True)
        yield stream(f"empty-stream-segment/{op}", op, [], empty_chunks=True)
    for character in ALPHABET:
        original = stream(f"grammar/{character}", 0, [row(1, 0, 1)], length=1)
        current = changed(original, original.label, 0, 72, identifier(bytes([character])))
        for at in (64, 200, 336):
            current = changed(current, current.label, 1, at, identifier(bytes([character])))
        yield current
    numeric_fields = {0: ((1, 488), (1, 496)), 2: ((1, 336),),
                      6: ((0, 296), (0, 304), (-1, 64), (-1, 72), (-1, 80))}
    for op, fields in numeric_fields.items():
        original = stream("numeric", op, [row(op + 1, 1)], seed=1)
        for index, offset in fields:
            for value in VALUES:
                yield changed(original, f"numeric/{op}/{index}/{offset}/{value}", index, offset, words(value))
    for op, offset in ((0, 64), (6, 448)):
        original = stream("u32", op, [row(op + 1, 1)])
        for value in (0, 1, (1 << 31) - 1, 1 << 31, U32):
            yield changed(original, f"u32/{op}/{value}", 0, offset, words(value))
    original = stream("bool", 0, [row(1, 1)])
    for admitted in range(2):
        for legal in range(2):
            current = changed(original, f"bool/{admitted}/{legal}", 1, 472, words(admitted, legal))
            yield current
    digest_fields = {0: ((0, 208), (0, 240), (1, 504), (1, 536)),
                     2: ((1, 344),), 4: ((1, 344),),
                     6: tuple((0, at) for at in (200, 232, 264, 456, 488, 520))}
    for op, fields in digest_fields.items():
        original = stream("digest", op, [row(op + 1, 1)])
        for index, offset in fields:
            yield changed(original, f"zero-digest/{op}/{index}/{offset}", index, offset, bytes(32))
            for at in range(32):
                value = bytearray(32)
                value[at] = 1 << (at % 8)
                yield changed(original, f"digest-byte/{op}/{index}/{offset}/{at}", index, offset, value)
    rng = random.Random(0x4C4F43414C534844)
    for index in range(128):
        op = (index % 4) * 2
        count, length = rng.randrange(65), rng.randrange(1, 129)
        yield stream(f"random/{index}/{op}/{count}/{length}", op,
                     [row(op + 1, at, length, rng) for at in range(count)],
                     seed=rng.randrange(1 << 32), length=length, batch=rng.randrange(1, 1025))


def pack_blob(raw):
    return words(len(raw)) + raw


def pack_case(case):
    return words(len(case.frames)) + b"".join(pack_blob(frame) for frame in case.frames)


def records(path):
    with Path(path).open("rb") as stream:
        seen = 0
        while True:
            header_bytes = stream.read(8)
            if not header_bytes:
                return
            if len(header_bytes) != 8:
                raise ValueError("truncated record size")
            length = word(header_bytes, 0)
            seen += 8 + length
            if seen > LIMIT or length > LIMIT:
                raise ValueError("original corpus byte limit")
            value = stream.read(length)
            if len(value) != length:
                raise ValueError("truncated record")
            yield value


def payload_length(raw):
    """Only lengths for splitting the original preimage, never canonical bytes."""
    op = word(raw, 8)
    if op == 0:
        return len(DOMAINS[0]) + 4 + 1 + 4 + word(raw, 72) + 64 + 4
    if op in (2, 4):
        return len(DOMAINS[op]) + 4
    if op == 6:
        return len(DOMAINS[6]) + 4 + word(raw, 64) + 96 + 16 + 4 + word(raw, 312) + 4 + 1 + 96 + 2 + 4
    if op == 8:
        return 25
    width = ROW_WIDTHS[op]
    total = 0
    for at in range(64, len(raw), width):
        if op == 1:
            total += 1 + 12 + sum(word(raw, at + delta) for delta in (0, 136, 272)) + 2 + 16 + 64
        elif op == 3:
            total += 8 + word(raw, at) + word(raw, at + 136) + 8 + 32
        elif op == 5:
            total += 1 + 8 + word(raw, at + 8) + word(raw, at + 144) + 32
        elif op == 7:
            total += 8 + word(raw, at) + word(raw, at + 136)
    return total


def inventory():
    labels, total_bytes, frames, maximum_source, maximum_reply = [], 0, 0, 0, 0
    digest_state = hashlib.sha256()
    for case in cases():
        labels.append(case.label)
        packed = pack_blob(pack_case(case))
        total_bytes += len(packed)
        digest_state.update(packed)
        frames += len(case.frames)
        for raw in case.frames:
            maximum_source = max(maximum_source, len(raw))
            maximum_reply = max(maximum_reply, 64 + len(raw) + payload_length(raw))
    assert len(set(labels)) == len(labels) and total_bytes <= LIMIT
    assert maximum_source == 516_160 and maximum_reply == 1_006_720
    return {"cases": len(labels), "frames": frames, "bytes": total_bytes,
            "sha256": digest_state.hexdigest(), "labels": labels,
            "maximum_source": maximum_source, "maximum_reply": maximum_reply}


if __name__ == "__main__":
    import json
    result = inventory()
    labels = result.pop("labels")
    result["labels_sha256"] = hashlib.sha256(json.dumps(labels, separators=(",", ":")).encode()).hexdigest()
    print(json.dumps(result))
