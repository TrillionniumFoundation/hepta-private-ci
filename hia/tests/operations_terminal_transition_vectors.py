"""Finite byte cases for the two original transaction-local terminal decisions.

This is a transparent byte-level expected-value model, not an executed Rust
oracle. The owner crate's native tests separately compare the HIA facade with
the retained original Rust expressions and real durable model types.
"""

import itertools
import struct

INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
MAX = (1 << 64) - 1
REQUEST_BYTES = 416
REPLY_BYTES = 80


def operation(state=1, outcome=0, counter=1, stored_outcome=1, presence=7,
              old_generation=1, generation=1, old_id=b"observer:test",
              observer=b"observer:test", old_digest=b"a" * 32,
              evidence=b"a" * 32):
    frame = bytearray(REQUEST_BYTES)
    struct.pack_into("<12Q", frame, 0, 1, 1, state, outcome, counter,
                     stored_outcome, presence, old_generation, generation,
                     len(old_id), len(observer), 0)
    assert len(old_digest) == len(evidence) == 32
    assert len(old_id) <= 128 and len(observer) <= 128
    frame[96:128] = old_digest
    frame[128:160] = evidence
    frame[160:160 + len(old_id)] = old_id
    frame[288:288 + len(observer)] = observer
    return bytes(frame)


def outbox(state=0, counter=1):
    return struct.pack("<12Q", 1, 2, state, 0, counter, 0, 0, 0, 0, 0, 0, 0) + bytes(320)


def canonical(raw):
    if len(raw) != REQUEST_BYTES:
        return False
    version, step, state, outcome, _, stored, flags, old_gen, gen, old_len, new_len, reserved = struct.unpack_from("<12Q", raw)
    if version != 1 or reserved != 0:
        return False
    if step == 2:
        return state <= 4 and outcome == 0 and not any(raw[40:])
    if step != 1 or state > 6 or outcome > 2 or stored > 3 or flags > 7:
        return False
    if old_len > 128 or not 1 <= new_len <= 128 or gen == 0:
        return False
    if bool(flags & 2) != bool(old_len) or bool(flags & 4) != bool(old_gen):
        return False
    if not flags & 1 and any(raw[96:128]):
        return False
    return not any(raw[160 + old_len:288]) and not any(raw[288 + new_len:])


def reply(raw):
    """Model only the selected expressions; receipt/generation/SQL stay outside."""
    assert canonical(raw)
    _, step, state, outcome, counter, stored, flags, old_gen, gen, old_len, new_len, _ = struct.unpack_from("<12Q", raw)
    action = target = next_counter = 0
    if step == 1 and state >= 4:
        same = (stored == outcome + 1 and flags == 7 and old_gen == gen
                and old_len == new_len and raw[96:128] == raw[128:160]
                and raw[160:288] == raw[288:416])
        action = 0 if same else 2
    elif step == 1 and state == 0:
        action = 3
    elif step == 2 and state == 2:
        pass
    elif counter == MAX:
        action = 4
    else:
        action, target, next_counter = 1, outcome + 4 if step == 1 else 2, counter + 1
    return struct.pack("<10Q", 1, step, action, target, next_counter, state,
                       counter, outcome, flags, 0)


def expected(raw, capacity):
    if not canonical(raw):
        return INVALID, b""
    if capacity < REPLY_BYTES:
        return SHORT, b""
    return REPLY_BYTES, reply(raw)


def cases():
    def case(label, raw, capacity=80, workspace=b""):
        return label, raw, capacity, workspace

    counters = (0, 1, (1 << 63) - 1, MAX - 1, MAX)
    for state, outcome, counter in itertools.product(range(7), range(3), counters):
        yield case("typed-state-outcome-counter", operation(state, outcome, counter,
                                                           stored_outcome=outcome + 1))
    for state, outcome, stored, flags in itertools.product(range(4, 7), range(3), range(4), range(8)):
        yield case("terminal-options", operation(
            state, outcome, MAX, stored_outcome=stored, presence=flags,
            old_generation=1 if flags & 4 else 0,
            old_id=b"observer:test" if flags & 2 else b"",
            old_digest=b"a" * 32 if flags & 1 else bytes(32)))
    for state, counter in itertools.product(range(5), counters):
        yield case("outbox-state-fence", outbox(state, counter))
    for bit in range(64):
        generation = 1 << bit
        yield case("generation-full-width-match", operation(4, old_generation=generation, generation=generation))
        yield case("generation-full-width-mismatch", operation(4, old_generation=generation, generation=generation ^ 3))
    for index in range(128):
        old = bytearray(b"a" * 128)
        old[index] = ord("z")
        yield case("full-observer-byte-comparison", operation(4, old_id=bytes(old), observer=b"a" * 128))
    for index in range(32):
        old = bytearray(b"a" * 32)
        old[index] ^= 1
        yield case("full-evidence-byte-comparison", operation(4, old_digest=bytes(old)))
    for length in (1, 2, 63, 64, 127, 128):
        identifier = b"x" * length
        yield case("observer-length-replay", operation(4, old_id=identifier, observer=identifier))
    seed = operation()
    for size in (0, 1, 7, 8, 79, 80, 95, 96, 159, 160, 287, 288, 415, 416, 417):
        yield case("source-extent", (seed + b"x")[:size])
    for word, value in itertools.product(range(12), (0, 1, 2, 3, 7, 8, 128, 129, MAX)):
        raw = bytearray(seed)
        struct.pack_into("<Q", raw, word * 8, value)
        yield case("header-canonical-or-refusal", bytes(raw))
    for position in (96, 127, 160, 287, 288, 415):
        raw = bytearray(outbox())
        raw[position] = 1
        yield case("outbox-tail-refusal", bytes(raw))
    valid = (operation(), operation(4), operation(0, counter=MAX), outbox(2, MAX), outbox(0, MAX))
    for raw, capacity in itertools.product(valid, (0, 1, 79, 80, 81, 128)):
        yield case("capacity-and-domain-order", raw, capacity)
    for raw, workspace in itertools.product(valid, (b"", b"\x5a", bytes(range(256)))):
        yield case("workspace-is-unchanged", raw, 97, workspace)
    invalid = bytearray(seed)
    invalid[0] = 2
    for capacity in (0, 79, 80):
        yield case("invalid-before-short", bytes(invalid), capacity)
