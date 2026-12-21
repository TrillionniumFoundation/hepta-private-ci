"""Independent integer specification of the bounded scalar Q24 delay memory.

The oracle operates on a chronological Python list. It does not import the HIA
generator, emitter, native library, or an implementation of its address formula.
"""

import struct

Q, LIMIT, MAX = 1 << 24, 8 << 24, (1 << 63) - 1
MAGIC = 0x4845505441444C31
PUSH, READ, RESET = 1, 2, 3
INVALID, STALE, EXHAUSTED = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFC
HEADER = struct.Struct("<8Q")


def checkpoint(slots, *, generation=1, epoch=1, revision=0, sequence=0, head=0, count=0):
    return HEADER.pack(MAGIC, len(slots), generation, epoch, revision, sequence, head, count) + struct.pack("<" + "i" * len(slots), *slots)


def command(source, operation, sequence, *, value=0, lag=0, generation=None,
            epoch=None, revision=None, target_epoch=None):
    _, _, gen, era, rev, _, _, _ = HEADER.unpack_from(source)
    return HEADER.pack(MAGIC, operation, gen if generation is None else generation,
                       era if epoch is None else epoch, rev if revision is None else revision,
                       sequence, era + (operation == RESET) if target_epoch is None else target_epoch,
                       lag) + struct.pack("<iI", value, 0)


def decode(source):
    if type(source) is not bytes or len(source) < 64:
        raise ValueError("checkpoint header")
    tag, capacity, gen, epoch, revision, sequence, head, count = HEADER.unpack_from(source)
    if (tag != MAGIC or not 1 <= capacity <= 64 or len(source) != 64 + 4 * capacity
            or not 1 <= gen <= MAX or not 1 <= epoch <= MAX
            or not 0 <= revision <= sequence <= MAX
            or not 0 <= head < capacity or not 0 <= count <= capacity
            or (count < capacity and head != count)
            or epoch - 1 + (count if count < capacity else capacity + head) > revision
            or (revision == 0 and (epoch, sequence, head, count) != (1, 0, 0, 0))):
        raise ValueError("checkpoint fields")
    slots = list(struct.unpack_from("<" + "i" * capacity, source, 64))
    if any(abs(value) > LIMIT or (count < capacity and i >= count and value != 0)
           for i, value in enumerate(slots)):
        raise ValueError("checkpoint slots")
    history = slots[:count] if count < capacity else slots[head:] + slots[:head]
    return dict(capacity=capacity, generation=gen, epoch=epoch, revision=revision,
                sequence=sequence, head=head, count=count, slots=slots, history=history)


def transition(source, output, workspace):
    """Return (status, full output bytes); every rejection retains all output."""
    try:
        state = decode(source)
        capacity = state["capacity"]
        if type(output) is not bytes or type(workspace) is not bytes or len(output) != 84 + 4 * capacity or len(workspace) != 72:
            return INVALID, output
        tag, op, gen, epoch, revision, sequence, target, lag = HEADER.unpack_from(workspace)
        value, reserved = struct.unpack_from("<iI", workspace, 64)
        if (tag != MAGIC or op not in (PUSH, READ, RESET) or reserved != 0
                or not 1 <= gen <= MAX or not 1 <= epoch <= MAX or not 0 <= revision <= MAX
                or not 1 <= sequence <= MAX or not 1 <= target <= MAX
                or not 0 <= lag < capacity or (op != READ and lag != 0)
                or abs(value) > LIMIT or (op != PUSH and value != 0)):
            return INVALID, output
        if (gen, epoch, revision) != (state["generation"], state["epoch"], state["revision"]):
            return STALE, output
        if revision == MAX or (op == RESET and epoch == MAX):
            return EXHAUSTED, output
        if sequence <= state["sequence"]:
            return STALE, output
        if target != epoch + (op == RESET):
            return INVALID, output
        history, head, slots = state["history"], state["head"], state["slots"]
        valid, read_value = 0, 0
        if op == PUSH:
            history = (history + [value])[-capacity:]
            head = (head + 1) % capacity
            if len(history) < capacity:
                slots = history + [0] * (capacity - len(history))
            else:
                split = capacity - head
                slots = history[split:] + history[:split]
        elif op == RESET:
            history, head, slots = [], 0, [0] * capacity
        elif lag < len(history):
            valid, read_value = 1, history[-1 - lag]
        updated = checkpoint(slots, generation=gen, epoch=target, revision=revision + 1,
                             sequence=sequence, head=head, count=len(history))
        result = struct.pack("<QQ", valid, epoch if op == READ else 0) + updated + struct.pack("<i", read_value)
        return len(result), result
    except (ValueError, struct.error, TypeError):
        return INVALID, output


def next_checkpoint(output):
    capacity = HEADER.unpack_from(output, 16)[1]
    raw = output[16:80 + 4 * capacity]
    decode(raw)
    return raw


def readout(output):
    capacity = HEADER.unpack_from(output, 16)[1]
    valid, epoch = struct.unpack_from("<QQ", output)
    return valid, epoch, struct.unpack_from("<i", output, 80 + 4 * capacity)[0]
