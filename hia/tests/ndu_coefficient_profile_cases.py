"""Fixed coefficient-admission field corpus; expected semantics come from Rust."""
import sys

if sys.flags.optimize:
    raise RuntimeError("NDU qualification requires non-optimized Python")

from dataclasses import dataclass
import struct

U32 = (1 << 32) - 1
U64 = (1 << 64) - 1
SOURCE_BYTES = 392
REPLY_BYTES = 705
DRIVERS = (0, 1, 2, 31, 32, 33, (1 << 32) - 1, 1 << 32, 1 << 63, U64)
UTILITIES = (0, 1, 7, 8, 9, 1 << 32, 1 << 63, U64)
EXPIRIES = (1, 255, 256, 1 << 63, U64)


@dataclass(frozen=True)
class Case:
    label: str
    source: bytes


def word(source, offset):
    return struct.unpack_from("<Q", source, offset)[0]


def changed_word(source, offset, value):
    result = bytearray(source)
    struct.pack_into("<Q", result, offset, value)
    return bytes(result)


def base():
    source = bytearray(SOURCE_BYTES)
    struct.pack_into("<Q", source, 0, 1)
    for index in range(6):
        source[16 + index * 32:48 + index * 32] = bytes(
            (index * 37 + octet * 13 + 1) % 256 for octet in range(32))
    source[208:240] = source[112:144]
    source[240:272] = source[144:176]
    source[272:304] = source[176:208]
    source[304:336] = source[176:208]
    struct.pack_into("<7Q", source, 336, 2, 1, 10_000, 2, 1, 2, 1)
    return bytes(source)


def cases():
    original = base()
    yield Case("accepted/base", original)
    for driver in DRIVERS:
        for utility in UTILITIES:
            for expiry in EXPIRIES:
                source = bytearray(original)
                struct.pack_into("<7Q", source, 336, driver, utility, expiry,
                                 driver, utility, driver, utility)
                yield Case(f"accepted/widths-{driver}-{utility}-{expiry}", bytes(source))
    for index in range(6):
        for octet in range(32):
            source = bytearray(original)
            source[16 + index * 32 + octet] ^= 0x80
            if index == 3:
                source[208:240] = source[112:144]
            elif index == 4:
                source[240:272] = source[144:176]
            elif index == 5:
                source[272:304] = source[176:208]
                source[304:336] = source[176:208]
            yield Case(f"accepted/digest-{index}-{octet}", bytes(source))
    for index in range(6):
        source = bytearray(original)
        source[16 + index * 32:48 + index * 32] = bytes(32)
        yield Case(f"missing/digest-{index}", bytes(source))
    for offset in (208, 240, 272, 304):
        for octet in range(32):
            source = bytearray(original)
            source[offset + octet] ^= 0x80
            yield Case(f"mismatch/peer-{offset}-{octet}", bytes(source))
    for offset in (336, 344, 360, 368, 376, 384):
        for value in DRIVERS:
            if value != word(original, offset):
                yield Case(f"dimension/{offset}-{value}", changed_word(original, offset, value))
    yield Case("expiry/zero", changed_word(original, 352, 0))
    for mask in range(16):
        source = bytearray(original)
        if mask & 1:
            source[16:48] = bytes(32)
        if mask & 2:
            source[208] ^= 0x80
        if mask & 4:
            struct.pack_into("<Q", source, 336, 3)
        if mask & 8:
            struct.pack_into("<Q", source, 352, 0)
        yield Case(f"precedence/{mask}", bytes(source))


def pack_blob(raw):
    return struct.pack("<Q", len(raw)) + raw


def records(path):
    with path.open("rb") as stream:
        while header := stream.read(8):
            if len(header) != 8:
                raise ValueError("partial record length")
            length = struct.unpack("<Q", header)[0]
            if length > 1_048_576:
                raise ValueError("record exceeds the fixed byte limit")
            body = stream.read(length)
            if len(body) != length:
                raise ValueError("partial record body")
            yield body


def malformed_frames(source):
    for offset, value in ((0, 0), (0, 2), (0, U64), (8, 1), (8, U64)):
        yield f"header-{offset}-{value}", changed_word(source, offset, value)
    for length in (0, 1, 7, 8, 15, 16, SOURCE_BYTES - 1, SOURCE_BYTES + 1, 400, 1_048_577):
        yield f"length-{length}", source[:length] + bytes(max(0, length - len(source)))

