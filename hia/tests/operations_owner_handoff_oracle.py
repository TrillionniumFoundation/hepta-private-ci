"""Original handoff decision order, independent of the new Core implementation."""
import struct

REQUEST_BYTES = 64
REPLY_BYTES = 96
INVALID = 0xffffffff
SHORT = 0xfffffffe
U64_MAX = (1 << 64) - 1


def encode(step, state, first, second):
    return struct.pack('<8Q', 1, step, state, first, second, 0, 0, 0)


def well_formed(source):
    if len(source) != REQUEST_BYTES:
        return False
    version, step, state, first, second, *reserved = struct.unpack('<8Q', source)
    if version != 1 or any(reserved):
        return False
    if step == 1:
        return state <= 6 and first != 0 and second != 0
    return step == 2 and state <= 4


def original_choice(step, state, first, second):
    # The first decision is exactly the original terminal/stale/replay/handoff
    # order. The second is the original outbox-state check before checked max+1.
    if step == 1:
        if state in (4, 5, 6):
            return 1, 0, 0
        if second < first:
            return 2, 0, 0
        if second == first:
            return 0, 0, 1
        if state not in (1, 2, 3):
            return 1, 0, 0
        return 0, 0, 2 if state in (1, 2) else 3
    if state not in (1, 2, 3):
        return 3, 0, 0
    greatest = max(first, second)
    if greatest == U64_MAX:
        return 4, 0, 0
    return 0, greatest + 1, 4 if state == 1 else 5


def expected(source, capacity):
    if not well_formed(source):
        return INVALID, b''
    if capacity < REPLY_BYTES:
        return SHORT, b''
    version, step, state, first, second, *reserved = struct.unpack('<8Q', source)
    status, value, action = original_choice(step, state, first, second)
    return REPLY_BYTES, struct.pack('<12Q', version, step, status, value, action,
                                    0, state, first, second, *reserved)


def well_formed_cases():
    generations = (1, 2, (1 << 32) - 1, 1 << 32, (1 << 63) - 1,
                   1 << 63, U64_MAX - 1, U64_MAX)
    fences = (0, 1, (1 << 32) - 1, 1 << 32, (1 << 63) - 2,
              (1 << 63) - 1, 1 << 63, U64_MAX - 1, U64_MAX)
    for state in range(7):
        for current in generations:
            for requested in generations:
                yield 'operation-terminal-stale-replay-handoff', encode(1, state, current, requested), REPLY_BYTES
    for state in range(5):
        for ledger in fences:
            for outbox in fences:
                yield 'outbox-before-checked-max-increment', encode(2, state, ledger, outbox), REPLY_BYTES


def cases():
    yield from well_formed_cases()
    valid = encode(1, 1, 1, 2)
    for length in range(REQUEST_BYTES):
        yield 'invalid-length-before-capacity', valid[:length], 0
        yield 'invalid-length', valid[:length], REPLY_BYTES
    for extra in (b'\0', b'\xff' * 8, b'\0' * 64):
        yield 'trailing-input', valid + extra, REPLY_BYTES
    for word, value in ((0, 0), (0, 2), (1, 0), (1, 3), (2, 7),
                        (3, 0), (4, 0), (5, 1), (6, 1), (7, 1)):
        body = bytearray(valid)
        body[word * 8:(word + 1) * 8] = struct.pack('<Q', value)
        yield 'invalid-domain-before-capacity', bytes(body), 0
        yield 'invalid-domain', bytes(body), REPLY_BYTES
    invalid_outbox = encode(2, 5, U64_MAX, U64_MAX)
    yield 'invalid-domain-before-capacity', invalid_outbox, 0
    yield 'invalid-domain', invalid_outbox, REPLY_BYTES
    for source in (valid, encode(2, 1, 0, 0)):
        for capacity in range(REPLY_BYTES):
            yield 'short-output-untouched', source, capacity
        yield 'larger-output-tail-untouched', source, REPLY_BYTES + 19
