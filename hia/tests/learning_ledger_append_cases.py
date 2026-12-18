"""Deterministic inputs only. Expected decisions come from the original Rust CLI."""

from dataclasses import dataclass
import struct

MAXIMUM = (1 << 64) - 1
RECORD_LIMIT = 1_000_000


@dataclass(frozen=True)
class Case:
    label: str
    category: str
    source: bytes
    control: bytes
    capacity: int = 8

    def request(self):
        # The batch header repeats the control operation; it is not a native argument.
        operation = struct.unpack_from("<Q", self.control, 8)[0] if len(self.control) >= 16 else 0
        return (struct.pack("<QQQQ", operation, len(self.source), len(self.control), self.capacity)
                + self.source + self.control)


def control(operation):
    return struct.pack("<QQQQ", 1, operation, 0, 0)


def prepare(count, incoming, existing=None):
    if existing is None:
        return struct.pack("<QQQQ", count, RECORD_LIMIT, 0, 0) + incoming + bytes(32)
    digest, position = existing
    return struct.pack("<QQQQ", count, RECORD_LIMIT, 1, position) + incoming + digest


def apply(count, disposition, sequence, head, predecessor):
    return struct.pack("<QQQ", disposition, count, sequence) + head + predecessor


def replace_word(data, offset, value):
    changed = bytearray(data)
    struct.pack_into("<Q", changed, offset, value)
    return bytes(changed)


def cases():
    digest = bytes((index * 17 + 3) & 255 for index in range(32))
    for count in (0, 1, 2, RECORD_LIMIT - 1, RECORD_LIMIT, RECORD_LIMIT + 1, MAXIMUM - 1, MAXIMUM):
        yield Case(f"prepare/no-id/count={count}", "original_decision",
                   prepare(count, digest), control(0))
        for position in sorted({0, 1, max(0, count - 1), count, MAXIMUM}):
            for changed in (-1, *range(32)):
                other = bytearray(digest)
                if changed >= 0:
                    other[changed] ^= 1
                yield Case(f"prepare/count={count}/position={position}/changed-byte={changed}",
                           "original_decision", prepare(count, digest, (bytes(other), position)), control(0))

    for count in (0, 1, 2, RECORD_LIMIT - 1, RECORD_LIMIT, MAXIMUM - 1):
        head = digest if count else bytes(32)
        for sequence in sorted({1, max(1, count), count + 1, MAXIMUM}):
            for disposition in (0, 1):
                for changed in (-1, *range(32)):
                    predecessor = bytearray(head)
                    if changed >= 0:
                        predecessor[changed] ^= 1
                    yield Case(f"apply/count={count}/sequence={sequence}/disposition={disposition}/changed-byte={changed}",
                               "original_decision", apply(count, disposition, sequence, head, bytes(predecessor)), control(1))
    # Replay never evaluates count+1; this is still an original-decision fixture.
    yield Case("apply/replay/count=max", "original_decision",
               apply(MAXIMUM, 1, 1, digest, bytes(32)), control(1))

    valid = (
        ("prepare-fresh", prepare(0, digest), control(0)),
        ("prepare-replay-at-limit", prepare(RECORD_LIMIT, digest, (digest, 0)), control(0)),
        ("prepare-conflict-before-position", prepare(RECORD_LIMIT, digest, (bytes(32), MAXIMUM)), control(0)),
        ("prepare-bad-position", prepare(RECORD_LIMIT, digest, (digest, RECORD_LIMIT)), control(0)),
        ("prepare-capacity", prepare(RECORD_LIMIT, digest), control(0)),
        ("apply-fresh", apply(0, 0, 1, bytes(32), bytes(32)), control(1)),
        ("apply-replay", apply(2, 1, 1, digest, bytes(32)), control(1)),
        ("apply-invariant", apply(2, 0, MAXIMUM, digest, digest), control(1)),
    )
    for name, source, workspace in valid:
        for capacity in (*range(8), 9, 16, 128):
            category = "capacity_refusal" if capacity < 8 else "original_decision"
            yield Case(f"capacity/{name}/{capacity}", category, source, workspace, capacity)
        for length in (*range(len(source)), len(source) + 1, 128):
            malformed = source[:length].ljust(length, b"\0")
            yield Case(f"source-length/{name}/{length}", "abi_refusal", malformed, workspace)

    base = prepare(1, digest, (digest, 0))
    for length in (*range(32), 33, 64, 128):
        workspace = control(0)[:length].ljust(length, b"\0")
        yield Case(f"control-length/{length}", "abi_refusal", base, workspace)
    for offset, values in ((0, (0, 2, MAXIMUM)), (8, (2, MAXIMUM)),
                           (16, (1, MAXIMUM)), (24, (1, MAXIMUM))):
        for value in values:
            yield Case(f"control-word/{offset}/{value}", "abi_refusal", base,
                       replace_word(control(0), offset, value))
    for offset, values in ((8, (0, RECORD_LIMIT - 1, RECORD_LIMIT + 1, MAXIMUM)),
                           (16, (2, MAXIMUM))):
        for value in values:
            yield Case(f"prepare-word/{offset}/{value}", "abi_refusal",
                       replace_word(base, offset, value), control(0))
    absent = prepare(0, digest)
    for position in (1, MAXIMUM):
        yield Case(f"absent-position/{position}", "abi_refusal", replace_word(absent, 24, position), control(0))
    for offset in range(64, 96):
        changed = bytearray(absent)
        changed[offset] = 1
        yield Case(f"absent-digest/{offset}", "abi_refusal", bytes(changed), control(0))

    base_apply = apply(0, 0, 1, bytes(32), bytes(32))
    for offset, value in ((0, 2), (0, MAXIMUM), (8, MAXIMUM), (16, 0), (24, 1)):
        for capacity in (0, 8):
            yield Case(f"apply-word/{offset}/{value}/capacity={capacity}", "abi_refusal",
                       replace_word(base_apply, offset, value), control(1), capacity)
