"""Retrieval inputs only; all expected decisions are emitted by retained Rust."""

from itertools import product
import random
import struct

from learning_ledger_append_cases import Case, control, replace_word

ONE = 1 << 32
MAXIMUM = (1 << 64) - 1


def source(count, legal, selected, delivered, assignment=ONE, delivery=ONE,
           exposed=False, published=False):
    words = (count, len(legal), len(selected), len(delivered), assignment, delivery,
             int(exposed), int(published), *legal, *selected, *delivered)
    return struct.pack("<" + "Q" * len(words), *words)


def cases():
    subsets = [tuple(i for i in range(3) if mask & (1 << i)) for mask in range(8)]
    for (li, legal), (si, selected), (di, delivered) in product(enumerate(subsets), repeat=3):
        for exposed, published in product((False, True), repeat=2):
            yield Case(f"subsets/{li}/{si}/{di}/{int(exposed)}/{int(published)}",
                       "original_decision", source(3, legal, selected, delivered,
                                                   exposed=exposed, published=published), control(0))

    # Combine every independently active error condition; Rust establishes priority.
    for bits in range(128):
        count = 513 if bits & 1 else 3
        legal = [0] if bits & 16 else [0, 1, 2]
        selected = [1]
        delivered = [2] if bits & 32 else [1]
        if bits & 8:
            legal.append(0xFFFFFFFF)
        yield Case(f"priority/{bits}", "original_decision",
                   source(count, legal, selected, delivered,
                          0 if bits & 2 else ONE, 0 if bits & 4 else ONE,
                          exposed=not bool(bits & 64), published=True), control(0))

    for count in (0, 1, 2, 511, 512, 513):
        for length in (0, 1, 15, 16, 17):
            for assignment, delivery in product((0, 1, ONE - 1, ONE), repeat=2):
                values = tuple(range(length))
                yield Case(f"boundaries/{count}/{length}/{assignment}/{delivery}",
                           "original_decision", source(count, values, values, values,
                                                       assignment, delivery, bool(values), bool(values)), control(0))

    vectors = ((), (0,), (1,), (2,), (0, 0), (2, 1, 0), (1, 0, 1), (0xFFFFFFFF,))
    rng = random.Random(0x5E7A1)
    for index in range(192):
        legal, selected, delivered = (rng.choice(vectors) for _ in range(3))
        yield Case(f"order-and-duplicates/{index}", "original_decision",
                   source(rng.randrange(4), legal, selected, delivered,
                          rng.choice((0, 1, ONE)), rng.choice((0, 1, ONE)),
                          bool(rng.getrandbits(1)), bool(rng.getrandbits(1))), control(0))
    for length in (512, 513, 1025, (1048576 - 64) // 8):
        yield Case(f"legal-length-without-new-semantic-limit/{length}", "original_decision",
                   source(1, (0,) * length, (), ()), control(0))

    representatives = (
        source(3, (0, 1, 2), (0, 2), (2,), exposed=True, published=True),
        source(513, (), (), ()),
        source(3, (0,), (0,), (), assignment=0),
        source(3, (0,), (0,), (), delivery=0),
        source(3, (3,), (), ()),
        source(3, (0,), (1,), ()),
        source(3, (0, 1), (0,), (1,), exposed=True, published=True),
        source(3, (), (), (), exposed=True),
    )
    for index, data in enumerate(representatives):
        for capacity in (*range(8), 9, 16, 128):
            yield Case(f"capacity/{index}/{capacity}",
                       "capacity_refusal" if capacity < 8 else "original_decision",
                       data, control(0), capacity)
    valid = representatives[0]
    for length in (*range(len(valid)), len(valid) + 1, len(valid) + 8):
        yield Case(f"source-length/{length}", "abi_refusal",
                   valid[:length].ljust(length, b"\0"), control(0))
    for length in (*range(32), 33, 64, 128):
        yield Case(f"control-length/{length}", "abi_refusal", valid,
                   control(0)[:length].ljust(length, b"\0"))
    for offset, values in ((0, (0, 2, MAXIMUM)), (8, (1, MAXIMUM)),
                           (16, (1, MAXIMUM)), (24, (1, MAXIMUM))):
        for value in values:
            yield Case(f"control-word/{offset}/{value}", "abi_refusal", valid,
                       replace_word(control(0), offset, value))
    for offset, values in ((8, (MAXIMUM,)), (16, (MAXIMUM,)), (24, (MAXIMUM,)),
                           (32, (ONE + 1, MAXIMUM)), (40, (ONE + 1, MAXIMUM)),
                           (48, (2, MAXIMUM)), (56, (2, MAXIMUM)),
                           (64, (ONE, MAXIMUM))):
        for value in values:
            for capacity in (0, 8):
                yield Case(f"source-word/{offset}/{value}/capacity={capacity}", "abi_refusal",
                           replace_word(valid, offset, value), control(0), capacity)
    yield Case("source-over-profile", "abi_refusal", valid.ljust(1048577, b"\0"), control(0))
    yield Case("output-over-profile", "abi_refusal", valid, control(0), 1048577)
