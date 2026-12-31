"""Typed-field transport cases; canonical bytes come only from frozen Rust/HIA."""
from dataclasses import dataclass
import itertools
import random
import struct

U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
ONE = 1 << 32
CHUNK = 1024


@dataclass(frozen=True)
class Case:
    label: str
    frames: tuple[bytes, ...]
    companion: bytes = b""


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def word(source, at):
    return struct.unpack_from("<Q", source, at)[0]


def header(operation, total=0, cursor=0):
    return words(1, operation, total, cursor)


def identifier(length=1, seed=0):
    alphabet = b"aZ09._-:"
    raw = bytes(alphabet[(seed + index) % len(alphabet)] for index in range(length))
    return words(length) + raw + bytes(128 - length)


def digest(seed):
    return bytes((seed + index * 17) % 256 for index in range(32))


def candidate_frame(count, length, seed=0, operation=0, reverse=False, duplicates=False):
    rows = []
    for index in range(count):
        index = 0 if duplicates else index + seed
        row = identifier(length, index)
        if operation == 0:
            signed = (0, 1, (1 << 63) - 1, 1 << 63, U64)[index % 5]
            probabilities = (0, 1, ONE - 1, ONE)
            row += words(index % 2, (index // 2) % 2, signed,
                         probabilities[index % 4], probabilities[(index + 1) % 4],
                         probabilities[(index + 2) % 4]) + digest(index)
        rows.append(row)
    return header(operation, count) + b"".join(reversed(rows) if reverse else rows)


def request_frame(count, length, risk, assignment, seed=0):
    wide = (0, 1, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64)
    w = lambda index: wide[(seed + index) % len(wide)]
    p = lambda index: (0, 1, ONE - 1, ONE)[(seed + index) % 4]
    u = lambda index: (0, 1, 1_000_000, U32)[(seed + index) % 4]
    numbers = [w(0), w(1), p(0), u(0), u(1), risk, u(2), u(3),
               w(2), w(3), w(4), u(0), w(5), w(6), w(0), p(1), u(1),
               assignment, p(2) if assignment == 2002 else 0,
               p(3) if assignment == 2002 else 0, 0]
    digests = [digest(seed + index) for index in range(21)]
    digests[4] = bytes(32)  # Rebound only by the frozen candidate-set helper.
    if assignment == 2001:
        digests[20] = bytes(32)
    return header(2, count) + identifier(length, seed) + words(*numbers) + b"".join(digests)


def disposition(tag, reason, length, seed=0):
    return words(tag, reason) + (identifier(length, seed) if tag == 10001 else bytes(136))


def receipt_case(label, count, length, risk, variant, seed=0, production=False, rule=13001):
    tag, reason = variant
    if production:
        prefix = header(8, count) + b"".join(digest(seed + index) for index in range(3))
        prefix += words(risk, rule) + disposition(tag, reason, length, seed)
    else:
        prefix = header(3, count) + identifier(length, seed)
        prefix += words(U64 if seed % 2 else 0, seed, ONE, U32, seed % (U32 + 1), risk)
        prefix += disposition(tag, reason, length, seed)
        prefix += b"".join(digest(seed + index) for index in range(7))
    frames = [prefix]
    for cursor in range(0, count, CHUNK):
        rows = min(CHUNK, count - cursor)
        # Repeated identifiers and unnormalised sums are legal for this helper.
        items = b"".join(identifier(length, seed) + words((0, 1, ONE - 1, ONE)[(seed + i) % 4])
                         for i in range(cursor, cursor + rows))
        frames.append(header(4, count, cursor) + items)
    frames.append(header(5, count, count) + words(ONE if seed % 2 else 0, ONE))
    return Case(label, tuple(frames))


def cases():
    for count, length, operation, reverse, duplicates in itertools.product(
            (1, 2, 3, 127, 128), (1, 2, 127, 128), (0, 1), (False, True), (False, True)):
        label = f"candidates/{operation}/{count}/{length}/{reverse}/{duplicates}"
        yield Case(label, (candidate_frame(count, length, operation=operation,
                                          reverse=reverse, duplicates=duplicates),))
    for count, length, risk, assignment, seed in itertools.product(
            (1, 128), (1, 128), (1001, 1002, 1003), (2001, 2002), range(7)):
        source = request_frame(count, length, risk, assignment, seed)
        yield Case(f"request/{count}/{length}/{risk}/{assignment}/{seed}", (source,),
                   candidate_frame(count, length, seed, reverse=bool(seed % 2)))
    for seed in range(32):
        yield Case(f"wrapper/v2/{seed}", (header(6) + digest(seed) + digest(seed + 1),))
        for forced in (0, 1):
            yield Case(f"wrapper/v3/{seed}/{forced}",
                       (header(7) + digest(seed) + digest(seed + 1) + digest(seed + 2) + words(forced),))
    legacy_variants = [(10001, 0), *((10002, x) for x in range(11001, 11005)),
                       (10003, 12001), (10003, 12002)]
    production_variants = [(10001, 0), *((10002, x) for x in range(14001, 14006)),
                           (10003, 12001), (10003, 12002)]
    for length, risk, variant, count in itertools.product(
            (1, 128), (1001, 1002, 1003), legacy_variants, (0, 1, 129)):
        label = f"receipt/v1/{length}/{risk}/{variant}/{count}"
        yield receipt_case(label, count, length, risk, variant, seed=count)
    for length, risk, rule, variant in itertools.product(
            (1, 128), (1001, 1002, 1003), (13001, 13002, 13003), production_variants):
        label = f"receipt/v4/{length}/{risk}/{rule}/{variant}"
        yield receipt_case(label, 3, length, risk, variant, production=True, rule=rule)
    for count in (128, 1023, 1024, 1025, 2049, 65_536):
        for production in (False, True):
            yield receipt_case(f"stream/{production}/{count}", count, 128, 1003,
                               (10001, 0), seed=3, production=production, rule=13003)
    rng = random.Random(0x494E54554954494F)
    for index in range(256):
        count, length = rng.randrange(1, 129), rng.randrange(1, 129)
        seed = rng.randrange(256)
        if index % 2:
            source = request_frame(count, length, 1001 + index % 3, 2001 + index % 2, seed)
            yield Case(f"deterministic-random/request/{index}", (source,), candidate_frame(count, length, seed))
        else:
            yield Case(f"deterministic-random/candidate/{index}", (candidate_frame(count, length, seed),))


def pack_blob(raw):
    return words(len(raw)) + raw


def pack_case(case):
    return words(len(case.frames)) + b"".join(pack_blob(frame) for frame in case.frames) + pack_blob(case.companion)


def unpack_case(raw):
    count, cursor, frames = word(raw, 0), 8, []
    for _ in range(count):
        size = word(raw, cursor)
        cursor += 8
        frame = raw[cursor:cursor + size]
        if len(frame) != size:
            raise ValueError("truncated oracle frame")
        frames.append(frame)
        cursor += size
    size = word(raw, cursor)
    cursor += 8
    companion = raw[cursor:cursor + size]
    if len(companion) != size or cursor + size != len(raw):
        raise ValueError("oracle companion or trailing bytes differ")
    return tuple(frames), companion


def records(path):
    with path.open("rb") as stream:
        while raw := stream.read(8):
            if len(raw) != 8:
                raise ValueError("partial record length")
            size, = struct.unpack("<Q", raw)
            if size > 134_217_728:
                raise ValueError("record exceeds original byte budget")
            body = stream.read(size)
            if len(body) != size:
                raise ValueError("partial record body")
            yield body
