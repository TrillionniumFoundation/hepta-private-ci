"""Predeclared bounded ABI cases; rejection expectations are explicit."""

import struct
from reference import (EXHAUSTED, HOLD, INVALID, LIMIT, MAX, OCCUPIED, READ,
                       RESET, STALE, WRITE, checkpoint, command)


def word(raw, index, value):
    return raw[:8 * index] + struct.pack("<Q", value) + raw[8 * (index + 1):]


def cases():
    empty = checkpoint([0, 0, 0])
    filled = checkpoint([LIMIT, -LIMIT, 1], revision=1, sequence=1, present=1)
    output = bytes([0x6D]) * 104
    records = []

    def add(label, source, workspace, expected, dest=output):
        records.append(dict(label=label, source=source, output=dest, workspace=workspace, expected=expected))

    for label, source, op in (("read-empty", empty, READ), ("hold-empty", empty, HOLD),
                               ("write-first", empty, WRITE), ("hold-exact", filled, HOLD),
                               ("read-exact", filled, READ), ("reset", filled, RESET)):
        add(label, source, command(source, op, 2, values=[LIMIT, -LIMIT, 1] if op == WRITE else None), 104)
    reset = checkpoint([0, 0, 0], epoch=2, revision=2, sequence=2)
    add("write-new-epoch", reset, command(reset, WRITE, 3, values=[-1, 1, 0]), 104)
    wide = checkpoint([0] * 64)
    add("maximum-width", wide, command(wide, WRITE, 1, values=[LIMIT if i % 2 else -LIMIT for i in range(64)]), 592, bytes([0x6D]) * 592)
    last = checkpoint([LIMIT, -LIMIT, 1], revision=MAX - 1, sequence=MAX - 1, present=1)
    add("last-accepted-revision", last, command(last, HOLD, MAX), 104)
    hold = command(filled, HOLD, 2)
    for label, source, workspace, dest in (
        ("short-source", filled[:63], hold, output),
        ("short-command", filled, hold[:63], output),
        ("source-trailer", filled + b"x", hold, output),
        ("command-trailer", filled, hold + b"x", output),
        ("short-output", filled, hold, output[:-1]),
    ):
        add(label, source, workspace, INVALID, dest)
    for label, index, value in (("state-schema", 0, 2), ("width-zero", 1, 0), ("width-over", 1, 65),
                                 ("generation-zero", 2, 0), ("epoch-zero", 3, 0), ("epoch-before-history", 3, 3),
                                 ("revision-over", 4, MAX + 1), ("sequence-behind", 5, 0),
                                 ("present-invalid", 6, 2), ("state-reserved", 7, 1), ("empty-nonzero", 6, 0)):
        add(label, word(filled, index, value), hold, INVALID)
    for label, index, value, status in (("command-schema", 0, 2, INVALID), ("opcode-zero", 1, 0, INVALID),
                                        ("opcode-over", 1, 5, INVALID), ("command-generation-zero", 2, 0, INVALID),
                                        ("stale-generation", 2, 2, STALE), ("stale-epoch", 3, 2, STALE),
                                        ("stale-revision", 4, 0, STALE), ("same-sequence", 5, 1, STALE),
                                        ("zero-sequence", 5, 0, INVALID), ("sequence-over", 5, MAX + 1, INVALID),
                                        ("wrong-target", 6, 2, INVALID), ("command-reserved", 7, 1, INVALID)):
        add(label, filled, word(hold, index, value), status)
    add("last-stored-value-out-of-range", filled[:-4] + struct.pack("<i", LIMIT + 1), hold, INVALID)
    add("last-input-value-out-of-range", empty, command(empty, WRITE, 1, values=[0, 0, -LIMIT - 1]), INVALID)
    add("nonwrite-input-nonzero", filled, command(filled, READ, 2, values=[0, 0, 1]), INVALID)
    add("occupied-write", filled, command(filled, WRITE, 2, values=[0, 0, 0]), OCCUPIED)
    full = checkpoint([1, 0, 0], revision=MAX, sequence=MAX, present=1)
    add("revision-exhausted", full, command(full, HOLD, MAX), EXHAUSTED)
    epoch = checkpoint([0, 0, 0], epoch=MAX, revision=MAX - 1, sequence=MAX - 1)
    add("epoch-exhausted", epoch, command(epoch, RESET, MAX, target_epoch=MAX), EXHAUSTED)
    return records
