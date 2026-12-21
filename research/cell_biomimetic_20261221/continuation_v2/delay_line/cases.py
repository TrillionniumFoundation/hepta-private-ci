"""Explicit ABI boundaries. Expected rejection codes are declared, not inferred."""

import struct
from reference import EXHAUSTED, INVALID, LIMIT, MAX, PUSH, READ, RESET, STALE, checkpoint, command


def word(raw, index, value):
    return raw[:8 * index] + struct.pack("<Q", value) + raw[8 * (index + 1):]


def cases():
    empty = checkpoint([0] * 5, generation=7)
    partial = checkpoint([11, -22, 33, 0, 0], generation=7, head=3, count=3, revision=4, sequence=6)
    full = checkpoint([11, -22, 33, -44, 55], generation=7, count=5, revision=5, sequence=9)
    wrapped = checkpoint([11, -22, 33, -44, 55], generation=7, head=4, count=5, revision=9, sequence=9)
    output = b"\x6d" * 104
    records = []

    def add(label, source, workspace, expected, dest=output):
        records.append(dict(label=label, source=source, output=dest, workspace=workspace, expected=expected))

    for label, state, operation, value, lag in (
        ("empty-read", empty, READ, 0, 0),
        ("empty-oldest-read", empty, READ, 0, 4),
        ("first-push-zero-is-present", empty, PUSH, 0, 0),
        ("first-push-positive-boundary", empty, PUSH, LIMIT, 0),
        ("first-push-negative-boundary", empty, PUSH, -LIMIT, 0),
        ("partial-read-newest", partial, READ, 0, 0),
        ("partial-read-oldest-present", partial, READ, 0, 2),
        ("partial-read-insufficient", partial, READ, 0, 3),
        ("partial-push", partial, PUSH, -1, 0),
        ("full-read-head-zero-lag-zero", full, READ, 0, 0),
        ("full-read-head-zero-oldest", full, READ, 0, 4),
        ("wrapped-read-newest", wrapped, READ, 0, 0),
        ("wrapped-read-oldest", wrapped, READ, 0, 4),
        ("wrapped-push-head-wrap", wrapped, PUSH, LIMIT, 0),
        ("full-overwrite-oldest", full, PUSH, -LIMIT, 0),
        ("reset-empty-advances-epoch", empty, RESET, 0, 0),
        ("reset-full-zeroes-every-slot", wrapped, RESET, 0, 0),
    ):
        add(label, state, command(state, operation, 10, value=value, lag=lag), 104)
    reset = checkpoint([0] * 5, generation=7, epoch=2, revision=10, sequence=10)
    add("push-after-reset", reset, command(reset, PUSH, 11, value=1), 104)
    for capacity in (1, 64):
        state = checkpoint([(-LIMIT if i % 2 else LIMIT) for i in range(capacity)],
                           head=capacity - 1, count=capacity, revision=2 * capacity - 1, sequence=2 * capacity - 1)
        dest = b"\x6d" * (84 + 4 * capacity)
        probes = [(PUSH, 0), (READ, 0), (RESET, 0)]
        if capacity > 1:
            probes.append((READ, capacity - 1))
        for operation, lag in probes:
            add(f"capacity-{capacity}-op-{operation}-lag-{lag}", state,
                command(state, operation, 2 * capacity, value=-1 if operation == PUSH else 0, lag=lag), len(dest), dest)
    last = checkpoint([0] * 5, revision=MAX - 1, sequence=MAX - 1)
    add("last-accepted-revision", last, command(last, PUSH, MAX, value=LIMIT), 104)
    epoch_last = checkpoint([0] * 5, epoch=MAX - 1, revision=MAX - 2, sequence=MAX - 2)
    add("last-accepted-epoch", epoch_last, command(epoch_last, RESET, MAX - 1), 104)
    read = command(full, READ, 10, lag=4)
    for label, state, request, dest in (
        ("source-short-header", full[:63], read, output),
        ("source-empty", b"", read, output),
        ("source-short-payload", full[:-1], read, output),
        ("source-trailer", full + b"x", read, output),
        ("command-short-header", full, read[:63], output),
        ("command-short-value", full, read[:67], output),
        ("command-short-reserved", full, read[:71], output),
        ("command-trailer", full, read + b"x", output),
        ("output-short", full, read, output[:-1]),
        ("output-trailer", full, read, output + b"x"),
        ("output-empty", full, read, b""),
    ):
        add(label, state, request, INVALID, dest)
    for label, index, value in (
        ("source-magic", 0, 1), ("capacity-zero", 1, 0), ("capacity-over", 1, 65),
        ("capacity-u64-max", 1, (1 << 64) - 1),
        ("generation-zero", 2, 0), ("generation-over", 2, MAX + 1),
        ("epoch-zero", 3, 0), ("epoch-over", 3, MAX + 1), ("epoch-before-history", 3, 2),
        ("revision-over", 4, MAX + 1), ("revision-before-pushes", 4, 4),
        ("sequence-behind-revision", 5, 4), ("sequence-over", 5, MAX + 1),
        ("head-outside-capacity", 6, 5), ("head-u64-max", 6, (1 << 64) - 1),
        ("head-before-push-history", 6, 1), ("count-u64-max", 7, (1 << 64) - 1),
        ("count-over-capacity", 7, 6), ("partial-head-mismatch", 7, 4),
    ):
        add(label, word(full, index, value), read, INVALID)
    add("fresh-revision-sequence-nonzero", word(empty, 5, 1), command(empty, READ, 2), INVALID)
    add("partial-unused-slot-nonzero", partial[:-4] + struct.pack("<i", 1), command(partial, READ, 7), INVALID)
    for value in (LIMIT + 1, -LIMIT - 1, (1 << 31) - 1, -(1 << 31)):
        add("last-stored-outside-bound:" + str(value), full[:-4] + struct.pack("<i", value), read, INVALID)
        add("push-value-outside-bound:" + str(value), empty, command(empty, PUSH, 1, value=value), INVALID)
    for label, index, value, status in (
        ("command-magic", 0, 1, INVALID), ("op-zero", 1, 0, INVALID), ("op-over", 1, 4, INVALID),
        ("command-generation-zero", 2, 0, INVALID), ("command-generation-over", 2, MAX + 1, INVALID),
        ("stale-generation", 2, 8, STALE), ("stale-epoch", 3, 2, STALE),
        ("command-epoch-zero", 3, 0, INVALID), ("command-epoch-over", 3, MAX + 1, INVALID),
        ("stale-revision", 4, 4, STALE), ("command-revision-over", 4, MAX + 1, INVALID),
        ("same-sequence", 5, 9, STALE), ("older-sequence", 5, 1, STALE),
        ("command-sequence-zero", 5, 0, INVALID), ("command-sequence-over", 5, MAX + 1, INVALID),
        ("wrong-target-epoch", 6, 2, INVALID), ("target-zero", 6, 0, INVALID), ("target-over", 6, MAX + 1, INVALID),
        ("lag-outside-capacity", 7, 5, INVALID), ("lag-u64-max", 7, (1 << 64) - 1, INVALID),
    ):
        add(label, full, word(read, index, value), status)
    add("push-nonzero-lag", empty, command(empty, PUSH, 1, lag=1), INVALID)
    add("reset-nonzero-lag", full, command(full, RESET, 10, lag=1), INVALID)
    add("read-nonzero-value", full, command(full, READ, 10, value=1), INVALID)
    add("reset-nonzero-value", full, command(full, RESET, 10, value=-1), INVALID)
    add("command-reserved", full, read[:-4] + struct.pack("<I", 1), INVALID)
    add("malformed-tail-before-stale-check", full[:-4] + struct.pack("<i", LIMIT + 1),
        command(full, READ, 10, generation=8), INVALID)
    exhausted = checkpoint([0] * 5, revision=MAX, sequence=MAX)
    add("revision-exhausted-before-sequence-check", exhausted, command(exhausted, READ, MAX), EXHAUSTED)
    exhausted_epoch = checkpoint([0] * 5, epoch=MAX, revision=MAX - 1, sequence=MAX - 1)
    add("epoch-exhausted-before-target-check", exhausted_epoch,
        command(exhausted_epoch, RESET, MAX, target_epoch=MAX), EXHAUSTED)
    sequence_end = checkpoint([0] * 5, revision=1, sequence=MAX)
    add("sequence-exhausted-no-legal-successor", sequence_end, command(sequence_end, READ, MAX), STALE)
    impossible = checkpoint([1, -1, 1, -1, 1], epoch=MAX, revision=MAX, sequence=MAX, head=4, count=5)
    add("minimum-history-u64-sum-above-i64-max", impossible, command(impossible, READ, MAX), INVALID)
    return records
