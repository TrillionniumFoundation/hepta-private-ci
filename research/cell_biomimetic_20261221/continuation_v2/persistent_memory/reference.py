"""Independent integer oracle for a bounded, exact first-cue register.

This is a specification/checker, never a substitute native runtime or owner.
Values are copied as signed Q24 integers; no floating-point operation is used.
"""

import struct

Q = 1 << 24
LIMIT = 8 * Q
MAX = (1 << 63) - 1
WRITE, HOLD, READ, RESET = 1, 2, 3, 4
INVALID, STALE, OCCUPIED, EXHAUSTED = range(0xFFFFFFFF, 0xFFFFFFFB, -1)
HEADER = struct.Struct("<8Q")


def checkpoint(values, *, generation=1, epoch=1, revision=0, sequence=0, present=0):
    return HEADER.pack(1, len(values), generation, epoch, revision, sequence, present, 0) + struct.pack("<" + "i" * len(values), *values)


def command(source, operation, sequence, *, values=None, generation=None, epoch=None, revision=None, target_epoch=None):
    _, width, gen, era, rev, _, _, _ = HEADER.unpack_from(source)
    return HEADER.pack(1, operation, gen if generation is None else generation,
                       era if epoch is None else epoch, rev if revision is None else revision,
                       sequence, era + (operation == RESET) if target_epoch is None else target_epoch, 0) + struct.pack("<" + "i" * width, *([0] * width if values is None else values))


def decode(source):
    if type(source) is not bytes or len(source) < HEADER.size:
        raise ValueError("checkpoint header")
    schema, width, gen, epoch, rev, seq, present, reserved = HEADER.unpack_from(source)
    if (schema != 1 or not 1 <= width <= 64 or len(source) != 64 + 4 * width
            or not 1 <= gen <= MAX or not 1 <= epoch <= MAX
            or not 0 <= rev <= MAX or not rev <= seq <= MAX
            or epoch > rev + 1 or present not in (0, 1) or reserved != 0
            or (rev == 0 and (epoch, seq, present) != (1, 0, 0))):
        raise ValueError("checkpoint fields")
    values = list(struct.unpack_from("<" + "i" * width, source, 64))
    if any(abs(value) > LIMIT or (not present and value != 0) for value in values):
        raise ValueError("checkpoint values")
    return dict(width=width, generation=gen, epoch=epoch, revision=rev,
                sequence=seq, present=present, values=values)


def transition(source, output, workspace):
    """Return (status, entire output buffer), retaining output on every rejection."""
    try:
        state = decode(source)
        width = state["width"]
        if len(output) != 80 + 8 * width or len(workspace) != 64 + 4 * width:
            return INVALID, output
        schema, op, gen, epoch, rev, seq, target, reserved = HEADER.unpack_from(workspace)
        values = list(struct.unpack_from("<" + "i" * width, workspace, 64))
        if (schema != 1 or op not in (WRITE, HOLD, READ, RESET) or reserved != 0
                or not 1 <= gen <= MAX or not 1 <= epoch <= MAX or not 0 <= rev <= MAX
                or not 1 <= seq <= MAX or not 1 <= target <= MAX
                or any(abs(value) > LIMIT or (op != WRITE and value != 0) for value in values)):
            return INVALID, output
        if (gen, epoch, rev) != (state["generation"], state["epoch"], state["revision"]):
            return STALE, output
        if rev == MAX or (op == RESET and epoch == MAX):
            return EXHAUSTED, output
        if seq <= state["sequence"]:
            return STALE, output
        if target != epoch + (op == RESET):
            return INVALID, output
        if op == WRITE and state["present"]:
            return OCCUPIED, output
        retained = values if op == WRITE else [0] * width if op == RESET else state["values"]
        present = 1 if op == WRITE else 0 if op == RESET else state["present"]
        updated = checkpoint(retained, generation=gen, epoch=target, revision=rev + 1,
                             sequence=seq, present=present)
        read = state["values"] if op == READ else [0] * width
        result = struct.pack("<QQ", state["present"] if op == READ else 0,
                             epoch if op == READ else 0) + updated + struct.pack("<" + "i" * width, *read)
        return len(result), result
    except (ValueError, struct.error, TypeError):
        return INVALID, output


def next_checkpoint(output):
    width = HEADER.unpack_from(output, 16)[1]
    raw = output[16:80 + 4 * width]
    decode(raw)
    return raw
