"""Complete typed profiles; these records contain transport, never oracle bytes."""
from dataclasses import dataclass
import struct

U32, U64, ONE = (1 << 32) - 1, (1 << 64) - 1, 1 << 32

@dataclass(frozen=True)
class Case:
    label: str
    source: bytes

def word(source, offset):
    return struct.unpack_from("<Q", source, offset)[0]

def changed_word(source, offset, value):
    raw = bytearray(source)
    struct.pack_into("<Q", raw, offset, value)
    return bytes(raw)

def pack_blob(raw):
    return struct.pack("<Q", len(raw)) + raw

def records(path):
    with path.open("rb") as stream:
        while header := stream.read(8):
            if len(header) != 8:
                raise ValueError("partial record length")
            length = struct.unpack("<Q", header)[0]
            if length > 1_048_576:
                raise ValueError("record exceeds original buffer bound")
            raw = stream.read(length)
            if len(raw) != length:
                raise ValueError("partial original record")
            yield raw

def profile(seed):
    lengths = (1, 2, 7, 63, 127, 128)
    alphabet = b"Az09._-:"
    length = lengths[seed % len(lengths)]
    identifier = bytes(alphabet[(index + seed) % len(alphabet)] for index in range(length))
    raw = bytearray(struct.pack("<4Q", 1, 0, 0, 0))
    raw += struct.pack("<Q", length) + identifier + bytes(128 - length)
    for index in range(11):
        digest = bytearray((seed + 19 * index + position) % 256 for position in range(32))
        digest[0] = index + 1
        raw += digest
    generations = (1, 1 << 32, 1 << 63, U64)
    windows = ((0, 0), (0, U64), (1 << 63, U64), (U64, U64))
    start, end = windows[(seed // 3) % len(windows)]
    probabilities = (0, 1, ONE - 1, ONE)
    ppm = (0, 1, 1_000_000, 1_000_001, U32)
    raw += struct.pack("<8Q", generations[(seed // 5) % len(generations)], start, end,
                       probabilities[seed % len(probabilities)], ppm[seed % len(ppm)],
                       ppm[(seed // 7) % len(ppm)], probabilities[(seed // 11) % len(probabilities)],
                       13001 + seed % 3)
    if len(raw) != 584:
        raise ValueError("profile transport layout")
    return bytes(raw)

def operations(label, source):
    yield Case(label + "/profile", source)
    yield Case(label + "/qualification", changed_word(source, 8, 1) + bytes(32))

def cases():
    for seed in range(384):
        yield from operations(f"valid/{seed:04}", profile(seed))
    for first in range(11):
        for second in range(first, 11):
            raw = bytearray(profile(first * 11 + second))
            for index in (first, second):
                raw[168 + index * 32:200 + index * 32] = bytes(32)
            raw = changed_word(changed_word(changed_word(raw, 520, 0), 528, U64), 536, 0)
            yield from operations(f"first-error/digests-{first}-{second}", raw)
    raw = changed_word(changed_word(changed_word(profile(0), 520, 0), 528, 1), 536, 0)
    yield from operations("first-error/generation-before-window", raw)
    yield from operations("first-error/window", changed_word(raw, 520, U64))
