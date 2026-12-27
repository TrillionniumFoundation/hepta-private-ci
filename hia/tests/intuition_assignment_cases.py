"""Bounded original assignment inputs; expected decisions come from original Rust."""
from dataclasses import dataclass
import itertools
import random
import struct

ONE = 1 << 32
U64 = (1 << 64) - 1

@dataclass(frozen=True)
class Case:
    mode: int
    draw: int
    abstain: int
    stream: bytes
    rows: tuple

    def source(self):
        assert self.mode in (0, 1) and 1 <= len(self.rows) <= 128
        assert 0 <= self.draw <= ONE and 0 <= self.abstain <= ONE
        assert len(self.stream) == 32
        assert all(0 <= p <= ONE and flag in (0, 1) for p, flag in self.rows)
        if self.mode == 0:
            assert self.draw == self.abstain == 0 and self.stream == bytes(32)
        return (struct.pack("<8Q", 1, self.mode, len(self.rows), self.draw, self.abstain,
                            sum(flag for _, flag in self.rows), 0, 0)
                + self.stream + b"".join(struct.pack("<2Q", *row) for row in self.rows))

GOLDENS = {
    "golden/deterministic-ignores-probability": (0, U64),
    "golden/stream-before-draw-and-ineligible": (1, U64),
    "golden/draw-before-ineligible-and-sum": (2, U64),
    "golden/first-ineligible": (3, 0),
    "golden/later-ineligible-before-normalization": (3, 1),
    "golden/non-normalized-zero": (4, U64),
    "golden/normalized-abstain-only": (0, U64),
    "golden/normalized-one-candidate": (0, U64),
    "golden/maximum-sum": (4, U64),
    "golden/maximum-last-ineligible": (3, 127),
}

def cases():
    out, seen = [], set()
    def add(label, rows, *, mode=1, draw=0, abstain=0, stream=None):
        if stream is None:
            stream = b"\x01" + bytes(31)
        if mode == 0:
            stream, draw, abstain = bytes(32), 0, 0
        case = Case(mode, draw, abstain, bytes(stream), tuple(rows))
        raw = case.source()
        if raw not in seen:
            seen.add(raw)
            out.append((label, case))
    add("golden/deterministic-ignores-probability", [(ONE, 0), (ONE, 0)], mode=0)
    add("golden/stream-before-draw-and-ineligible", [(ONE, 0)], draw=ONE, stream=bytes(32))
    add("golden/draw-before-ineligible-and-sum", [(ONE, 0)], draw=ONE, abstain=ONE)
    add("golden/first-ineligible", [(1, 0), (ONE, 0)], abstain=ONE)
    add("golden/later-ineligible-before-normalization", [(ONE, 1), (1, 0)], abstain=ONE)
    add("golden/non-normalized-zero", [(0, 1)])
    add("golden/normalized-abstain-only", [(0, 0)], abstain=ONE)
    add("golden/normalized-one-candidate", [(ONE, 1)])
    add("golden/maximum-sum", [(ONE, 1)] * 128, abstain=ONE)
    add("golden/maximum-last-ineligible", [(0, 1)] * 127 + [(ONE, 0)])
    edge = (0, 1, ONE // 2, ONE - 1, ONE)
    streams = (bytes(32), b"\x01" + bytes(31), bytes(31) + b"\x80")
    for p, flag, draw, abstain, stream in itertools.product(edge, (0, 1), edge, edge, streams):
        add(f"scalar/{p}-{flag}-{draw}-{abstain}-{stream.hex()}",
            [(p, flag)], draw=draw, abstain=abstain, stream=stream)
    for byte in range(32):
        for bit in range(8):
            value = bytearray(32)
            value[byte] = 1 << bit
            add(f"digest-bit/{byte}-{bit}", [(ONE, 1)], stream=value)
            add(f"digest-priority/{byte}-{bit}", [(1, 0)], draw=ONE, stream=value)
    for n in (1, 2, 3, 31, 64, 127, 128):
        for flag, p in itertools.product((0, 1), edge):
            add(f"deterministic/{n}-{flag}-{p}", [(p, flag)] * n, mode=0)
        add(f"abstain-only/{n}", [(0, 0)] * n, abstain=ONE)
        for index in range(n):
            rows = [(0, 1)] * n
            rows[index] = (ONE, 1)
            add(f"normalized-index/{n}-{index}", rows, draw=ONE - 1)
            rows[index] = (ONE, 0)
            add(f"ineligible-index/{n}-{index}", rows)
    for left, right, lf, rf in itertools.product(edge, edge, (0, 1), (0, 1)):
        add(f"pair/{left}-{right}-{lf}-{rf}", [(left, lf), (right, rf)], abstain=1)
    for p in edge:
        add(f"exact-total/{p}", [(p, 1), (ONE - p, 1)])
        add(f"exact-total-with-abstain/{p}", [(p, 1), (0, 0)], abstain=ONE - p)
    rng = random.Random(0x494E54554954494F)
    for index in range(256):
        n = rng.choice((1, 2, 3, 7, 64, 128))
        rows = [(rng.choice(edge), rng.randrange(2)) for _ in range(n)]
        stream = bytes(rng.getrandbits(8) for _ in range(32))
        add(f"bounded-random/{index}", rows, draw=rng.choice(edge),
            abstain=rng.choice(edge), stream=stream)
    assert set(GOLDENS).issubset(label for label, _ in out)
    assert len(out) <= 4096
    return out


def malformed_sources():
    out, seen = [], set()
    def add(label, source):
        source = bytes(source)
        if source not in seen:
            seen.add(source)
            out.append((label, source))
    def change(source, slot, value):
        raw = bytearray(source)
        struct.pack_into("<Q", raw, slot * 8, value)
        return raw
    small = Case(0, 0, 0, bytes(32), ((0, 1),)).source()
    counter = Case(1, 0, 0, b"\x01" + bytes(31), ((ONE, 1),)).source()
    maximum = Case(1, 0, ONE, b"\x01" + bytes(31), ((ONE, 1),) * 128).source()
    for tag, source in (("deterministic", small), ("counter", counter), ("maximum", maximum)):
        count = (len(source) - 96) // 16
        for slot, values in (
            (0, (0, 2, U64)), (1, (2, U64)), (2, (0, 129, U64)),
            (3, (ONE + 1, U64)), (4, (ONE + 1, U64)),
            (5, (0, count + 1, U64)), (6, (1, U64)), (7, (1, U64)),
        ):
            for value in values:
                add(f"header/{tag}/{slot}/{value}", change(source, slot, value))
        for index in sorted({0, count // 2, count - 1}):
            for slot, values in ((12 + index * 2, (ONE + 1, U64)),
                                 (13 + index * 2, (2, U64))):
                for value in values:
                    add(f"row/{tag}/{index}/{slot}/{value}", change(source, slot, value))
        cuts = (range(len(source)) if len(source) <= 112 else
                sorted({0, 1, 7, 63, 64, 95, 96, 111, 112, len(source) - 17,
                        len(source) - 16, len(source) - 9, len(source) - 8, len(source) - 1}))
        for length in cuts:
            add(f"truncated/{tag}/{length}", source[:length])
        for extra in (1, 8, 16):
            add(f"trailing/{tag}/{extra}", source + bytes(extra))
    for slot in (3, 4):
        for value in (1, ONE):
            add(f"deterministic/field/{slot}/{value}", change(small, slot, value))
    for index in range(32):
        raw = bytearray(small)
        raw[64 + index] = 0x80
        add(f"deterministic/digest/{index}", raw)
    # Earlier flags are all one: reject the full-width flag before any summation.
    for index in (1, 2, 127):
        add(f"seen-before-full-width-flag/{index}", change(maximum, 13 + index * 2, U64))
    too_many = bytearray(maximum + struct.pack("<2Q", ONE, 1))
    struct.pack_into("<Q", too_many, 16, 129)
    struct.pack_into("<Q", too_many, 40, 129)
    add("count/129-with-exact-physical-rows", too_many)
    assert out and len(out) == len(seen)
    return out
