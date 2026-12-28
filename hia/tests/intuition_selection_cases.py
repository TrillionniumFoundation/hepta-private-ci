"""Bounded canonical Intuition selection frames; answers come from original Rust."""
from dataclasses import dataclass
import random
import struct

ONE = 1 << 32
U64 = (1 << 64) - 1
MIN_I64, MAX_I64 = -(1 << 63), (1 << 63) - 1


@dataclass(frozen=True)
class Entry:
    utility: int = 0
    confidence: int = ONE
    probability: int = 0
    eligible: bool = True


@dataclass(frozen=True)
class Case:
    entries: tuple[Entry, ...] = (Entry(),)
    mode: int = 0
    draw: int = 0

    def source(self):
        assert 1 <= len(self.entries) <= 128 and self.mode in (0, 1)
        assert (self.mode == 0 and self.draw == 0) or (self.mode == 1 and 0 <= self.draw <= ONE)
        header = (1, self.mode, len(self.entries), self.draw,
                  sum(entry.eligible for entry in self.entries), 0, 0, 0)
        rows = []
        for entry in self.entries:
            assert MIN_I64 <= entry.utility <= MAX_I64
            assert 0 <= entry.confidence <= ONE and 0 <= entry.probability <= ONE
            assert type(entry.eligible) is bool
            rows.extend((entry.utility & U64, entry.confidence, entry.probability, int(entry.eligible)))
        return struct.pack("<" + "Q" * (8 + len(rows)), *header, *rows)


GOLDENS = {
    "negative-signed-order": (0, 1),
    "signed-extremes": (0, 2),
    "confidence-breaks-tie": (0, 1),
    "stable-id-breaks-tie": (0, 0),
    "ineligible-higher-utility": (0, 1),
    "deterministic-empty": (2, U64),
    "counter-empty": (1, U64),
    "counter-exact-boundary": (0, 1),
    "counter-abstain-boundary": (1, U64),
    "counter-one-raw": (0, 1),
    "counter-ineligible-raw": (0, 0),
}


def cases():
    result, seen = [], set()

    def add(label, value):
        frame = value.source()
        if frame not in seen:
            seen.add(frame)
            result.append((label, value))

    add("negative-signed-order", Case((Entry(MIN_I64), Entry(-1), Entry(-ONE))))
    add("signed-extremes", Case((Entry(MIN_I64), Entry(0), Entry(MAX_I64))))
    add("confidence-breaks-tie", Case((Entry(7, 0), Entry(7, ONE), Entry(7, ONE - 1))))
    add("stable-id-breaks-tie", Case((Entry(7), Entry(7), Entry(7))))
    add("ineligible-higher-utility", Case((Entry(MAX_I64, eligible=False), Entry(MIN_I64))))
    add("deterministic-empty", Case((Entry(eligible=False),)))
    add("counter-empty", Case((Entry(eligible=False),), 1, 0))
    add("counter-exact-boundary", Case((Entry(probability=ONE // 4), Entry(probability=ONE // 4)), 1, ONE // 4))
    add("counter-abstain-boundary", Case((Entry(probability=ONE // 4), Entry(probability=ONE // 4)), 1, ONE // 2))
    add("counter-one-raw", Case((Entry(probability=ONE), Entry(probability=ONE)), 1, ONE))
    add("counter-ineligible-raw", Case((Entry(probability=ONE, eligible=False),), 1, 0))
    values = (MIN_I64, MIN_I64 + 1, -ONE - 1, -ONE, -1, 0, 1, ONE, MAX_I64)
    confidences = (0, 1, ONE - 1, ONE)
    for a in values:
        for b in values:
            for confidence in confidences:
                add(f"signed-pair/{a}/{b}/{confidence}",
                    Case((Entry(a, confidence), Entry(b, ONE - confidence))))
    for mask in range(8):
        for mode in (0, 1):
            for draw in ((0,) if mode == 0 else (0, 1, ONE // 2, ONE - 1, ONE)):
                add(f"eligibility/{mask}/{mode}/{draw}",
                    Case(tuple(Entry(index - 1, ONE - index, ONE // 4,
                                     bool(mask & (1 << index))) for index in range(3)), mode, draw))
    weights = (0, 1, ONE // 2, ONE - 1, ONE)
    for a in weights:
        for b in weights:
            draws = {0, 1, ONE - 1, ONE}
            for cumulative in (a, a + b):
                draws.update(value for value in (cumulative - 1, cumulative, cumulative + 1)
                             if 0 <= value <= ONE)
            for draw in sorted(draws):
                add(f"counter-pair/{a}/{b}/{draw}",
                    Case((Entry(-1, probability=a), Entry(1, probability=b)), 1, draw))
    for count in (1, 2, 3, 7, 16, 64, 127, 128):
        for pattern in ("ascending", "descending", "tied", "inactive"):
            entries = tuple(Entry(
                index if pattern == "ascending" else -index if pattern == "descending" else -7,
                ONE if pattern != "tied" else 0, 0, pattern != "inactive"
            ) for index in range(count))
            add(f"count/{count}/{pattern}", Case(entries))
        for mode in (0, 1):
            add(f"full-weights/{count}/{mode}",
                Case(tuple(Entry(index, ONE, ONE) for index in range(count)), mode, 0))
        if count == 128:
            for selected in range(count):
                entries = tuple(Entry(index, ONE, ONE if index == selected else 0)
                                for index in range(count))
                for draw in (0, ONE - 1):
                    add(f"counter-position/{selected}/{draw}", Case(entries, 1, draw))
    rng = random.Random(0x1A71_175E)
    for index in range(512):
        count = rng.choice((1, 2, 3, 7, 16, 64, 127, 128))
        mode = index % 2
        entries = tuple(Entry(
            rng.choice(values) if rng.randrange(2) else rng.randrange(MIN_I64, MAX_I64 + 1),
            rng.choice(confidences), rng.choice(weights), bool(rng.randrange(2))
        ) for _ in range(count))
        add(f"seeded/{index}", Case(entries, mode, rng.randrange(ONE + 1) if mode else 0))
    assert len(result) == len(seen)
    assert set(GOLDENS) <= {label for label, _ in result}
    return result


def malformed_sources():
    valid = Case((Entry(-1, ONE, 1), Entry(1, 0, ONE - 1), Entry(0, 1, 0))).source()
    counter = Case((Entry(probability=1), Entry(probability=ONE - 1)), 1, 0).source()
    maximum = Case(tuple(Entry(index) for index in range(128))).source()
    result, seen = [], set()

    def add(label, raw):
        if raw not in seen:
            seen.add(raw)
            result.append((label, raw))

    def word(raw, index, value):
        changed = bytearray(raw)
        struct.pack_into("<Q", changed, index * 8, value)
        return bytes(changed)

    for index, values in ((0, (0, 2, U64)), (1, (2, U64)), (2, (0, 1, 4, 129, U64)),
                          (3, (1, ONE, U64)), (4, (0, 1, 2, 4, U64))):
        for value in values:
            add(f"header/{index}/{value}", word(valid, index, value))
    for value in (ONE + 1, U64):
        add(f"draw/{value}", word(counter, 3, value))
    for index in (5, 6, 7):
        for bit in range(64):
            add(f"reserved/{index}/{bit}", word(valid, index, 1 << bit))
    for frame_name, raw, count in (("small", valid, 3), ("maximum", maximum, 128)):
        for index in (0, count - 1):
            for field in (1, 2):
                for value in (ONE + 1, U64):
                    add(f"entry/{frame_name}/{index}/{field}/{value}",
                        word(raw, 8 + index * 4 + field, value))
            for value in (2, U64):
                add(f"eligible/{frame_name}/{index}/{value}", word(raw, 8 + index * 4 + 3, value))
    for size in range(len(valid)):
        add(f"truncated/{size}", valid[:size])
    for size in (1, 8, 32, 64, 4096):
        add(f"trailing/{size}", valid + bytes(size))
    add("maximum/truncated", maximum[:-1])
    add("maximum/trailing", maximum + b"\0")
    return result
