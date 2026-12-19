"""Canonical typed scalar cases; expected decisions come only from original Rust."""
from dataclasses import dataclass, replace
from itertools import product
import random
import struct
from typing import Optional

WORD_MAX = (1 << 64) - 1
SIGNED_MIN = -(1 << 63)
SIGNED_MAX = (1 << 63) - 1
ZERO = bytes(32)
NONZERO = bytes([1]) + bytes(31)


@dataclass(frozen=True)
class Case:
    operation: int = 1
    start: Optional[int] = None
    end: Optional[int] = None
    now: int = 0
    fact: bytes = NONZERO
    validity: bytes = NONZERO
    maximum: Optional[int] = None
    used: int = 0
    amount: int = 0
    seeds: int = 0
    relations: int = 0

    def source(self):
        words = [1, self.operation] + [0] * 14
        if self.operation in (1, 2):
            words[2:7] = [int(self.start is not None), (self.start or 0) & WORD_MAX,
                          int(self.end is not None), (self.end or 0) & WORD_MAX,
                          self.now & WORD_MAX]
            if self.operation == 1:
                words[8:12] = struct.unpack("<4Q", self.fact)
                words[12:16] = struct.unpack("<4Q", self.validity)
        elif self.operation in (3, 4):
            words[2:4] = [int(self.maximum is not None), self.maximum or 0]
            if self.operation == 4:
                words[4:6] = [self.used, self.amount]
        elif self.operation == 5:
            words[2:4] = [self.seeds, self.relations]
        else:
            raise AssertionError("unknown typed case operation")
        return struct.pack("<16Q", *words)


def cases():
    values, seen = [], set()

    def add(label, value):
        raw = value.source()
        if raw not in seen:
            seen.add(raw)
            values.append((label, value))

    signed = [SIGNED_MIN, SIGNED_MIN + 1, -(1 << 32), -1, 0, 1,
              1 << 32, SIGNED_MAX - 1, SIGNED_MAX]
    options = [None] + signed
    digests = [ZERO, NONZERO, bytes(31) + bytes([128]), bytes([255]) * 32]
    for start, end, fact, validity in product(options, options, digests, digests):
        add("support/order-and-signed-boundary", Case(start=start, end=end, fact=fact, validity=validity))
    for start, end, now in product(options, options, signed):
        add("visibility/inclusive-exclusive-signed", Case(operation=2, start=start, end=end, now=now))
    for byte, bit, invalid_window in product(range(32), range(8), (False, True)):
        digest = bytearray(32)
        digest[byte] = 1 << bit
        for field in ("fact", "validity"):
            value = Case(start=0 if invalid_window else None, end=0 if invalid_window else None)
            add(f"digest/{field}-{byte}-{bit}-{invalid_window}", replace(value, **{field: bytes(digest)}))
    unsigned = [0, 1, 2, 65_535, 65_536, 65_537, 262_143, 262_144, 262_145,
                999_999, 1_000_000, 1_000_001, (1 << 32) - 1, 1 << 32,
                (1 << 63) - 1, 1 << 63, WORD_MAX - 1, WORD_MAX]
    for maximum in [None] + unsigned:
        add("external/default-and-full-u64", Case(operation=3, maximum=maximum))
    for maximum, used, amount in product([None] + unsigned, unsigned, unsigned):
        add("charge/none-bounds-saturation", Case(operation=4, maximum=maximum, used=used, amount=amount))
    for seeds, relations in product(unsigned, unsigned):
        add("shape/logical-usize-boundary", Case(operation=5, seeds=seeds, relations=relations))
    rng = random.Random(0x4B475155455259)
    for index in range(256):
        start = rng.getrandbits(64) - (1 << 63)
        end = rng.getrandbits(64) - (1 << 63)
        fact = rng.getrandbits(256).to_bytes(32, "little")
        validity = rng.getrandbits(256).to_bytes(32, "little")
        add(f"generated/support-{index}", Case(start=start, end=end, fact=fact, validity=validity))
        add(f"generated/visible-{index}", Case(operation=2, start=start, end=end,
                                               now=rng.getrandbits(64) - (1 << 63)))
        add(f"generated/charge-{index}", Case(operation=4, maximum=rng.getrandbits(64),
                                              used=rng.getrandbits(64), amount=rng.getrandbits(64)))
    return values


def malformed_sources():
    result = []

    def altered(label, source, word, value):
        raw = bytearray(source)
        struct.pack_into("<Q", raw, word * 8, value)
        result.append((label, bytes(raw)))

    for operation in range(1, 6):
        source = Case(operation=operation).source()
        for value in (0, 2, WORD_MAX):
            altered(f"version-{operation}-{value}", source, 0, value)
        for value in (0, 6, WORD_MAX):
            altered(f"operation-{operation}-{value}", source, 1, value)
        flags = (2, 4) if operation in (1, 2) else ((2,) if operation in (3, 4) else ())
        for word in flags:
            for value in (2, WORD_MAX):
                altered(f"flag-{operation}-{word}-{value}", source, word, value)
            for value in (1, WORD_MAX):
                altered(f"absent-value-{operation}-{word}-{value}", source, word + 1, value)
        reserved = {1: [6, 7], 2: [7] + list(range(8, 16)),
                    3: list(range(4, 16)), 4: list(range(6, 16)), 5: list(range(4, 16))}[operation]
        for word in reserved:
            for value in (1, WORD_MAX):
                altered(f"reserved-{operation}-{word}-{value}", source, word, value)
    return result
