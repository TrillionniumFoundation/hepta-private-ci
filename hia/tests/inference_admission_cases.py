"""Inputs for the frozen legacy validator; this module does not compute answers."""
import itertools
import random
import struct

U64 = (1 << 64) - 1
U32 = (1 << 32) - 1
BOOLS = (1, 2, 6, 8, 10, 11, 12, 13, 14, 16)


def request():
    return [1, 0, 0, 128, 1000, 2000, 0, 1500, 0, 1500, 1, 1, 1, 1, 1, 128, 0]


def invalidate(words, check):
    if check == 1:
        words[1] = 1
    elif check == 2:
        words[2] = 1
    elif check == 3:
        words[3] = 1_000_001
    elif check == 4:
        words[5] = words[4]
    elif check == 5:
        words[6] = 1
    elif check == 6:
        words[7] = words[4]
    elif check == 7:
        words[8] = 1
    elif check == 8:
        words[9] = words[4]
    elif 9 <= check <= 13:
        words[check + 1] = 0
    elif check == 14:
        words[15] = 0
    elif check == 15:
        words[16] = 1
    else:
        raise AssertionError(check)


def cases():
    frames = {}

    def add(words):
        frames.setdefault(struct.pack("<17Q", *words), None)

    valid = struct.pack("<17Q", *request())
    add(request())
    for chosen in [(i,) for i in range(1, 16)] + list(itertools.combinations(range(1, 16), 2)):
        words = request()
        for check in chosen:
            invalidate(words, check)
        add(words)
    for first in range(1, 16):
        words = request()
        for check in range(first, 16):
            invalidate(words, check)
        add(words)
    for flags in itertools.product((0, 1), repeat=len(BOOLS)):
        words = request()
        for index, value in zip(BOOLS, flags):
            words[index] = value
        add(words)
    tokens = (0, 1, 127, 128, 999_999, 1_000_000, 1_000_001, U32)
    for maximum, reserved in itertools.product(tokens, repeat=2):
        words = request()
        words[3], words[15] = maximum, reserved
        add(words)
    clocks = (0, 1, 2, 999, 1000, 1001, U32, U32 + 1, (1 << 63) - 1, 1 << 63, U64 - 1, U64)
    for now, until, field in itertools.product(clocks, clocks, (5, 7, 9)):
        words = request()
        words[4] = now
        words[5] = words[7] = words[9] = U64
        words[field] = until
        add(words)
    generator = random.Random(0x494E46455241444D)
    for _ in range(512):
        words = request()
        for index in BOOLS:
            words[index] = generator.randrange(2)
        for index in (3, 15):
            words[index] = generator.getrandbits(32)
        for index in (4, 5, 7, 9):
            words[index] = generator.getrandbits(64)
        add(words)
    return list(frames), valid


def malformed(valid):
    for length in (0, 1, 8, 63, 128, 135):
        yield f"short-{length}", valid[:length]
    for length in (1, 8, 4096):
        yield f"extra-{length}", valid + bytes(length)
    for schema in (0, 2, U64):
        words = list(struct.unpack("<17Q", valid))
        words[0] = schema
        yield f"schema-{schema}", struct.pack("<17Q", *words)
    for field, value in itertools.product(BOOLS, (2, 1 << 32, U64)):
        words = list(struct.unpack("<17Q", valid))
        words[field] = value
        yield f"boolean-{field}-{value}", struct.pack("<17Q", *words)
    for field, value in itertools.product((3, 15), (1 << 32, 1 << 63, U64)):
        words = list(struct.unpack("<17Q", valid))
        words[field] = value
        yield f"u32-{field}-{value}", struct.pack("<17Q", *words)
