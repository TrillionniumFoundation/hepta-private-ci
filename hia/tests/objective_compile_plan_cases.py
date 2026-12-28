"""Deterministic original-domain inputs for the Objective compile-plan ABI."""
import itertools
import random
import struct

LIMITS = (256, 128, 128, 128, 64)
WIDTHS = (280, 272, 136, 136, 136)
U64 = (1 << 64) - 1


def fixed_id(value):
    raw = value.encode("ascii")
    assert 1 <= len(raw) <= 128
    return struct.pack("<Q", len(raw)) + raw + bytes(128 - len(raw))


def frame(groups):
    constraints, predicates, actions, forbidden, preferences = groups
    result = bytearray(struct.pack("<8Q", 1, *(len(group) for group in groups), 0, 0))
    for authority, name, axis in constraints:
        result.extend(struct.pack("<Q", authority) + fixed_id(name) + fixed_id(axis))
    for name, axis in predicates:
        result.extend(fixed_id(name) + fixed_id(axis))
    for group in (actions, forbidden, preferences):
        for name in group:
            result.extend(fixed_id(name))
    result.extend(fixed_id("abstain"))
    assert len(result) <= 150216
    return bytes(result)


def fixture(counts, *, explicit=False, long=False):
    def name(prefix, index):
        suffix = f"-{index:03}"
        return prefix + suffix if not long else prefix + "Z" * (128 - len(prefix) - len(suffix)) + suffix

    constraints = [(index % 4, name("C", index), name("axis", index % 17))
                   for index in range(counts[0])]
    predicates = [(name("P", index), name("axis", index % 11))
                  for index in range(counts[1])]
    actions = [name("action", index) for index in range(counts[2] - int(explicit))]
    if explicit:
        actions.append("abstain")
    forbidden = [name("action", index // 2) for index in range(counts[3])]
    preferences = [name("dimension", index) for index in range(counts[4])]
    return [constraints, predicates, actions, forbidden, preferences]


def cases():
    yield "empty", frame([[], [], [], [], []])
    for count in (0, 1, 2, 7, 127):
        for explicit in (False, True):
            groups = fixture((0, 0, count + int(explicit), 0, 0), explicit=explicit)
            yield f"action-capacity-{count}-{explicit}", frame(groups)
    for actions in [[], ["abstain"], ["A", "z"], ["aa", "a", "abstai", "abstain0", "abstaio"],
                    ["_", "-", ":", ".", "A", "Z", "a", "z"], ["abstain", "A", "z"]]:
        for forbidden in [[], ["A"], ["z", "A", "z", "a"], ["aa", "aa", "abstaio"]]:
            yield "lexical-and-overlaps", frame([[], [], actions, forbidden, []])
    for group in range(5):
        for order in itertools.permutations(range(4)):
            groups = fixture((4, 4, 4, 4, 4))
            groups[group] = [groups[group][index] for index in order]
            yield f"permutations-{group}", frame(groups)
    rng = random.Random(0x4F424A504C414E)
    for case in range(512):
        counts = [rng.randrange(17) for _ in LIMITS]
        explicit = case % 3 == 0
        if explicit:
            counts[2] = max(1, counts[2])
        groups = fixture(counts, explicit=explicit, long=case % 11 == 0)
        for group in groups:
            rng.shuffle(group)
        yield f"generated-{case}", frame(groups)
    for long in (False, True):
        for explicit in (False, True):
            counts = (256, 128, 128 if explicit else 127, 128, 64)
            groups = fixture(counts, explicit=explicit, long=long)
            for order in ("ascending", "reverse", "rotated"):
                if order == "reverse":
                    groups = [list(reversed(group)) for group in groups]
                elif order == "rotated":
                    groups = [group[1:] + group[:1] for group in groups]
                yield f"full-capacity-{long}-{explicit}-{order}", frame(groups)


def invalid_cases(valid):
    for length in (0, 1, 7, 8, 63, 64, len(valid) - 1, len(valid) + 1):
        yield f"source-length-{length}", valid[:length] + bytes(max(0, length - len(valid))), b""
    for word, values in [(0, (0, 2, U64)), *[(i + 1, (limit + 1, U64))
                                           for i, limit in enumerate(LIMITS)],
                         (6, (1, U64)), (7, (1, U64))]:
        for value in values:
            mutated = bytearray(valid)
            struct.pack_into("<Q", mutated, 8 * word, value)
            yield f"header-{word}-{value}", bytes(mutated), b""
    for workspace in (b"\0", b"x", bytes(8), bytes(64)):
        yield "nonempty-workspace", valid, workspace
    counts = struct.unpack_from("<5Q", valid, 8)
    at = 64
    ids = []
    for group, (count, width) in enumerate(zip(counts, WIDTHS)):
        for index in range(count):
            row = at + index * width
            ids.append(row + 8 if group == 0 else row)
            if group < 2:
                ids.append(row + (144 if group == 0 else 136))
            if group == 0:
                for value in (4, U64):
                    mutated = bytearray(valid)
                    struct.pack_into("<Q", mutated, row, value)
                    yield "constraint-class", bytes(mutated), b""
        at += count * width
    ids.append(at)
    for offset in ids:
        for length in (0, 129, U64):
            mutated = bytearray(valid)
            struct.pack_into("<Q", mutated, offset, length)
            yield f"id-length-{offset}-{length}", bytes(mutated), b""
        for byte in (0, 32, 47, 127, 128, 255):
            mutated = bytearray(valid)
            mutated[offset + 8] = byte
            yield f"id-grammar-{offset}-{byte}", bytes(mutated), b""
        length, = struct.unpack_from("<Q", valid, offset)
        if length < 128:
            mutated = bytearray(valid)
            mutated[offset + 8 + length] = 1
            yield "nonzero-padding", bytes(mutated), b""
    mutated = bytearray(valid)
    mutated[at + 8] = ord("A")
    yield "wrong-intrinsic-literal", bytes(mutated), b""
    yield "missing-reserved-abstain-slot", frame(fixture((0, 0, 128, 0, 0))), b""
