"""Full UTF-8 original-input cases; no Python behavioral oracle."""
from dataclasses import dataclass
from itertools import product
import struct
SOURCE_BYTES = 296
REPLY_BYTES = 328
WORD_MAX = (1 << 64) - 1

@dataclass(frozen=True)
class Case:
    event: int = 0
    state: int = 1
    has_rejection: bool = False
    has_turn: bool = False
    has_observation: bool = False
    cancel_requested: bool = False
    retry_safe: bool = False
    rejection_status: int = 0
    reason: str = "bounded reason"
    turn_id: str = "turn-1"
    digest: str = "a" * 64

    def scalar_words(self):
        return (self.event, self.state, int(self.has_rejection), int(self.has_turn),
                int(self.has_observation), int(self.cancel_requested),
                int(self.retry_safe), self.rejection_status)

    def original_input(self):
        raw = bytearray(struct.pack("<8Q", *self.scalar_words()))
        for value in (self.reason, self.turn_id, self.digest):
            data = value.encode("utf-8")
            raw.extend(struct.pack("<Q", len(data)))
            raw.extend(data)
        return bytes(raw)

    def source(self):
        reason, turn, digest = (x.encode("utf-8") for x in (self.reason, self.turn_id, self.digest))
        raw = bytearray(SOURCE_BYTES)
        struct.pack_into("<12Q", raw, 0, 1, 0, *self.scalar_words(), len(reason), len(turn))
        raw[96:96 + min(128, len(turn))] = turn[:128]
        struct.pack_into("<Q", raw, 224, len(digest))
        raw[232:232 + min(64, len(digest))] = digest[:64]
        return bytes(raw)

def cases():
    values, seen = [], set()
    def add(label, value):
        raw = value.original_input()
        if raw not in seen:
            seen.add(raw)
            values.append((label, value))
    for event, state, bits, status in product(range(5), range(6), range(32), range(3)):
        flags = tuple(bool(bits & (1 << index)) for index in range(5))
        add(f"scalar-{event}-{state}-{bits}-{status}", Case(event, state, *flags, status))
    reasons = ["", "x", "x" * 4095, "x" * 4096, "x" * 4097,
               "中" * 1365, "中" * 1366, "🙂" * 1024, "🙂" * 1025,
               "\0" * 4096, "\n\t\r", "é" * 2048, "é" * 2049]
    for event, state, index in product(range(5), range(6), range(len(reasons))):
        add(f"reason-{event}-{state}-{index}", Case(event=event, state=state, reason=reasons[index]))
    turns = ["", "t", "t" * 127, "t" * 128, "t" * 129, "é" * 64, "🙂" * 32,
             "a.b_c:d-e", "中", "A" * 1000]
    turns += [chr(value) for value in range(256)]
    turns += ["A" * offset + chr(value) + "A" * (127 - offset)
              for offset in (0, 63, 127) for value in range(128)]
    for index, turn in enumerate(turns):
        add(f"turn-valid-state-{index}", Case(turn_id=turn))
        add(f"turn-prior-transition-{index}", Case(state=0, turn_id=turn))
    digests = ["", "0" * 64, "a" * 63, "a" * 65, "A" * 64, "é" * 32, "🙂" * 16]
    digests += ["a" * offset + char + "a" * (63 - offset)
                for offset in range(64) for char in ("g", "A", "-", "\0", "é")]
    digests += ["0" * offset + "f" + "0" * (63 - offset) for offset in range(64)]
    for index, digest in enumerate(digests):
        add(f"digest-{index}", Case(event=1, digest=digest))
        add(f"digest-before-unsafe-retry-{index}", Case(event=1, retry_safe=True, digest=digest))
        add(f"transition-before-digest-{index}", Case(event=1, state=0, retry_safe=True, digest=digest))
    for event, state, bits in product(range(5), range(6), range(32)):
        flags = tuple(bool(bits & (1 << index)) for index in range(5))
        for reason, turn, digest in [("", "", ""), ("x" * 4097, "t" * 129, "0" * 64)]:
            add(f"priority-{event}-{state}-{bits}-{len(reason)}",
                Case(event, state, *flags, 0, reason, turn, digest))
    return values

def raw_supplements():
    result = []
    # Lengths unreachable as host Strings are separate raw ABI supplements.
    for offset, accepted_event, rejected_event, failure in [
        (80, 2, 4, 1), (88, 2, 0, 2), (224, 2, 1, 3)
    ]:
        for event, expected in [(accepted_event, 0), (rejected_event, failure)]:
            value = bytearray(Case(event=event).source())
            struct.pack_into("<Q", value, offset, WORD_MAX)
            result.append((f"u64-length-{offset}-event-{event}", bytes(value), expected))
    value = bytearray(Case(turn_id="t").source())
    value[97:224] = b"\xff" * 127
    value[232:296] = b"\xff" * 64
    struct.pack_into("<Q", value, 224, WORD_MAX)
    result.append(("ignored-digest-and-turn-padding", bytes(value), 0))
    for event in (2, 3, 4):
        value = bytearray(Case(event=event, state=0 if event == 3 else 1).source())
        value[96:224], value[232:296] = b"\xff" * 128, b"\xff" * 64
        struct.pack_into("<Q", value, 88, WORD_MAX)
        struct.pack_into("<Q", value, 224, WORD_MAX)
        result.append((f"ignored-text-{event}", bytes(value), 0))
    return result

def malformed_sources():
    source, values = Case().source(), []
    for offset, invalid in [(0, 0), (0, 2), (8, 1), (8, WORD_MAX),
                            (16, 5), (16, WORD_MAX), (24, 6), (24, WORD_MAX),
                            (72, 3), (72, WORD_MAX)]:
        value = bytearray(source)
        struct.pack_into("<Q", value, offset, invalid)
        values.append((f"malformed-word-{offset}-{invalid}", bytes(value)))
    for offset in (32, 40, 48, 56, 64):
        for invalid in (2, WORD_MAX):
            value = bytearray(source)
            struct.pack_into("<Q", value, offset, invalid)
            values.append((f"malformed-flag-{offset}-{invalid}", bytes(value)))
    return values
