"""Deterministic input coverage and wire encoding; no domain-result model."""

import itertools
import random
import struct

U64 = (1 << 64) - 1
INVALID = (1 << 32) - 1
SHORT = INVALID - 1
CASE_COUNT = 19_840
SYMBOL_COUNTS = {
    "oracle": CASE_COUNT,
    "short": 160,
    "tail": 3,
    "malformed": 464,
    "workspace": 12,
    "concurrent": 256,
}
SYMBOL_CALLS = sum(SYMBOL_COUNTS.values())
SYMBOLS = (
    ("agent_run_context.so", "f0"),
    ("libcodex_hia_agent_run_context.so", "codex_hia_agent_run_context"),
)


def cases():
    rows = []
    revisions = [(0, 0), (1, 1), (1, 2), (U64 - 1, U64 - 1), (U64, U64), (U64, 0)]
    deadlines = [(1, 0), (1, 1), (1, 2), (U64, U64 - 1), (U64, U64)]
    masks = [255, 0, 254, 253, 251, 247, 239, 223, 191, 127]
    flags = list(itertools.product(range(2), repeat=2))
    for phase, (revision, expected), (deadline, now), mask, (context, receipt) in itertools.product(
        range(8), revisions, deadlines, masks, flags
    ):
        rows.append((1, phase, revision, expected, deadline, now, mask, context, receipt, 0, 0, 0))
    # Every equality mask is separately exercised for every phase and both flags.
    for phase, mask, (context, receipt) in itertools.product(range(8), range(256), flags):
        rows.append((1, phase, 1, 1, 2, 0, mask, context, receipt, 0, 0, 0))
    rng = random.Random(0x4147454E54435458)
    for _ in range(2048):
        revision, now = rng.getrandbits(64), rng.getrandbits(64)
        expected = rng.choice([revision, 0, U64, rng.getrandbits(64)])
        deadline = rng.choice([1, max(1, now), min(U64, now + 1), U64])
        rows.append((1, rng.randrange(8), revision, expected, deadline, now,
                     rng.randrange(256), rng.randrange(2), rng.randrange(2), 0, 0, 0))
    if len(rows) != CASE_COUNT:
        raise ValueError("fixed input coverage changed")
    return rows


def encode(words):
    return struct.pack("<12Q", *words)


def original_input(rows):
    return "".join(" ".join(map(str, row)) + "\n" for row in rows).encode("ascii")


def parse_original_output(raw, count):
    lines = raw.decode("ascii").splitlines()
    if len(lines) != count:
        raise ValueError("original answer count changed")
    answers = []
    for line in lines:
        fields = line.split(" ")
        if len(fields) != 9 or any(not field.isascii() or not field.isdigit() for field in fields):
            raise ValueError("original result is not nine unsigned decimal fields")
        answer = tuple(map(int, fields))
        if (answer[0] > 6 or answer[1] > 7 or answer[2] > U64
                or any(value not in (0, 1) for value in answer[3:6])
                or answer[6:] != (1, 1, 1)):
            raise ValueError("original state or untouched-field evidence differs")
        answers.append(answer)
    return answers


def result_bytes(raw, answer):
    """Encode observed original state, never recalculate its transition."""
    status, phase, revision, replace = answer[:4]
    flags = struct.unpack("<12Q", raw)[7:9]
    if answer[4:6] != ((1, 1) if replace else flags):
        raise ValueError("original context fields cannot be represented by this ABI")
    return struct.pack("<8Q", 1, status, phase, revision, replace, 0, 0, 0) + raw


def schedule(rows):
    """Return exact unique call labels; result values come only from Rust stdout."""
    raws = [encode(row) for row in rows]
    sample = rows.index((1, 0, 1, 1, 1, 0, 255, 0, 0, 0, 0, 0))
    calls = []
    for index, raw in enumerate(raws):
        calls.append((f"oracle/{index}", raw, 160, b"", 160, index))
    for capacity in range(160):
        calls.append((f"short/{capacity}", raws[sample], capacity, b"", SHORT, None))
    for capacity in (161, 192, 257):
        calls.append((f"tail/{capacity}", raws[sample], capacity, b"", 160, sample))
    malformed = [(f"length-{n}", raws[sample][:n] + bytes(max(0, n - 96)))
                 for n in list(range(96)) + [97, 104, 160]]
    for index, values in ((0, [0, 2, U64]), (1, [8, U64]), (6, [256, U64]),
                          (7, [2, U64]), (8, [2, U64]), (9, [1, U64]),
                          (10, [1, U64]), (11, [1, U64])):
        for value in values:
            words = list(rows[sample])
            words[index] = value
            malformed.append((f"word-{index}-{value}", encode(words)))
    for label, raw in malformed:
        for capacity in (0, 159, 160, 191):
            calls.append((f"malformed/{label}-{capacity}", raw, capacity, b"", INVALID, None))
    for size in (1, 8, 33):
        for capacity in (0, 159, 160, 191):
            calls.append((f"workspace/{size}-{capacity}", raws[sample], capacity,
                          bytes([0x57]) * size, INVALID, None))
    for index in range(256):
        chosen = index * 71 % len(rows)
        calls.append((f"concurrent/{index}", raws[chosen], 160, b"", 160, chosen))
    if len(calls) != SYMBOL_CALLS or len({row[0] for row in calls}) != SYMBOL_CALLS:
        raise ValueError("fixed native schedule changed")
    return calls
