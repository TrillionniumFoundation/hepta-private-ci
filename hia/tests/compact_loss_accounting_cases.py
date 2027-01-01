"""Whole compaction reports; expected Results come from the exact frozen Rust."""
from dataclasses import dataclass
import hashlib
import random
import struct

U64 = (1 << 64) - 1
EDGES = (0, 1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1, 1 << 63, U64 - 1, U64)

@dataclass(frozen=True)
class Case:
    label: str
    profile: int
    counts: tuple
    tamper_digest: int
    def frame(self):
        assert self.profile in (0, 1) and len(self.counts) == 14
        assert all(type(v) is int and 0 <= v <= U64 for v in self.counts)
        assert self.profile == 1 or self.counts[8:] == (0,) * 6
        return struct.pack("<16Q", 1, self.profile, *self.counts)
    def record(self):
        assert self.tamper_digest in (0, 1)
        return self.frame() + struct.pack("<Q", self.tamper_digest)

def cases():
    result, seen = [], set()
    def add(label, profile, counts):
        values = tuple(counts) if profile else tuple(counts[:8]) + (0,) * 6
        assert len(values) == 14 and all(0 <= v <= U64 for v in values)
        for tamper in (0, 1):
            key = (profile, values, tamper)
            if key not in seen:
                seen.add(key)
                result.append(Case(label + ("-digest-changed" if tamper else "-digest-exact"),
                                   profile, values, tamper))
    for profile in (0, 1):
        zero = [0] * 14
        maximum = [U64, U64, U64, 0, 0, U64, U64, 0, U64, U64, 0, U64, U64, 0]
        add("empty", profile, zero)
        add("maximum", profile, maximum)
        add("protected-above-live-within-source", profile,
            [9, 0, 0, 0, 9, 7, 7, 2, U64, U64 - 1, 1, U64, 0, U64])
        for field in range(14 if profile else 8):
            for value in EDGES:
                for name, base in (("zero", zero), ("maximum", maximum)):
                    row = base.copy()
                    row[field] = value
                    add(f"{name}-field-{field}-value-{value}", profile, row)
        faults = (
            ("source-overflow", [0, U64, 0, U64, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
            ("retained-overflow", [0, 0, U64, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
            ("protected-overflow", [U64, U64, U64, 0, 0, U64, U64, 1, 0, 0, 0, 0, 0, 0]),
            ("protected-over-source", [0, 0, 0, 0, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0]),
            ("protected-mismatch", [U64, U64, U64, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]),
            ("bytes-overflow", [0, 0, 0, 0, 0, 0, 0, 0, 0, U64, 1, 0, 0, 0]),
            ("tokens-overflow", [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, U64, 1]),
        )
        for label, row in faults:
            if not profile and label in ("bytes-overflow", "tokens-overflow"):
                continue
            add(label, profile, row)
            both = row.copy()
            both[6] = (both[5] + 1) & U64
            add(label + "-plus-protected-mismatch", profile, both)
        rng = random.Random(0x434F4D504143544C + profile)
        for index in range(256):
            source = rng.getrandbits(64)
            live = rng.randrange(source + 1)
            retained = rng.randrange(live + 1)
            protected = rng.randrange(source + 1)
            protected_deleted = rng.randrange(source - protected + 1)
            byte_total = rng.getrandbits(64)
            byte_retained = rng.randrange(byte_total + 1)
            token_total = rng.getrandbits(64)
            token_retained = rng.randrange(token_total + 1)
            row = [source, live, retained, live - retained, source - live,
                   protected, protected, protected_deleted,
                   byte_total, byte_retained, byte_total - byte_retained,
                   token_total, token_retained, token_total - token_retained]
            add(f"full-u64-partition-{index}", profile, row)
            changed = row.copy()
            field = index % (14 if profile else 8)
            changed[field] = (changed[field] + 1) & U64
            add(f"full-u64-partition-{index}-one-counter", profile, changed)
        for index in range(128):
            add(f"independent-u64-{index}", profile, [rng.getrandbits(64) for _ in range(14)])
    assert len({(v.profile, v.label) for v in result}) == len(result)
    return result

def corpus():
    return b"".join(v.record() for v in cases())

def inventory():
    return [dict(index=i, label=v.label, profile=v.profile, digest_changed=bool(v.tamper_digest),
                 specification_sha256=hashlib.sha256(v.record()).hexdigest())
            for i, v in enumerate(cases())]
