"""Independent fixed-frame boundary for the unchanged original batch for-loop."""
import struct

REQUEST = 48
REPLY = 72
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
U64_MAX = (1 << 64) - 1


def frame(phase, limit, reservations=0, reconciled=0, fact=0):
    return struct.pack("<6Q", 1, phase, limit, reservations, reconciled, fact)


def expected(source, capacity):
    if len(source) != REQUEST:
        return INVALID, b""
    version, phase, limit, reservations, reconciled, fact = struct.unpack("<6Q", source)
    if version != 1:
        return INVALID, b""
    if phase in (0, 1):
        valid = fact == 0 and reservations == reconciled == 0
    elif phase == 2:
        valid = 1 <= limit <= 256 and fact == 0 and reservations == reconciled == 0
    elif 3 <= phase <= 11:
        valid = 1 <= limit <= 256 and 1 <= reservations <= limit
        valid = valid and (reconciled <= reservations if phase == 11 else reconciled < reservations)
        allowed_facts = {
            3: (1, 2), 4: (3, 4), 5: (0,), 6: (5, 6, 7, 8, 9),
            7: (0,), 8: (0,), 9: (0,), 10: (0,), 11: (0,),
        }
        valid = valid and fact in allowed_facts[phase]
    else:
        valid = False
    if not valid:
        return INVALID, b""
    if capacity < REPLY:
        return SHORT, b""
    if phase == 0:
        action = 1
    elif phase == 1:
        action = 2 if 1 <= limit <= 256 else 13
    elif phase == 2:
        action = 3
    elif phase == 3:
        action = 4 if fact == 1 else 12
    elif phase == 4:
        action = 5 if fact == 3 else 12
    elif phase == 5:
        action = 6
    elif phase == 6:
        action = fact + 2
    elif 7 <= phase <= 10:
        action = 11
    else:
        action = 3 if reservations < limit else 12
    return REPLY, source + struct.pack(
        "<3Q", action, reservations + (action == 3), reconciled + (7 <= phase <= 10)
    )


def well_formed_cases():
    for limit in (0, 1, 2, 255, 256, 257, (1 << 32) - 1, U64_MAX):
        for phase in (0, 1):
            yield "authority-before-limit", frame(phase, limit), REPLY + 17
    for limit in (1, 2, 255, 256):
        yield "begin-before-reservation", frame(2, limit), REPLY
    facts = {3: (1, 2), 4: (3, 4), 5: (0,), 6: (5, 6, 7, 8, 9),
             7: (0,), 8: (0,), 9: (0,), 10: (0,)}
    for limit in (1, 2, 3, 255, 256):
        for reservations in sorted({1, max(1, limit // 2), limit}):
            for reconciled in sorted({0, reservations - 1}):
                for phase, values in facts.items():
                    for fact in values:
                        yield "active-effect-and-counter", frame(
                            phase, limit, reservations, reconciled, fact
                        ), REPLY + 17
            for reconciled in sorted({0, reservations - 1, reservations}):
                yield "release-before-next-reservation", frame(
                    11, limit, reservations, reconciled
                ), REPLY
    # The final 32 cases span every phase, with independent buffers per call.
    for _ in range(3):
        for phase in range(12):
            reservations = 0 if phase <= 2 else 1
            fact = {3: 1, 4: 3, 6: 5}.get(phase, 0)
            yield "phase-reentrancy-input", frame(phase, 2, reservations, 0, fact), REPLY


def original_loop_cases(limit, items):
    """Observe each resume point of the original for-loop, without HIA calls."""
    yield "original-loop-start", frame(0, limit), REPLY
    yield "original-loop-authority", frame(1, limit), REPLY
    if not 1 <= limit <= 256:
        return
    yield "original-loop-begin", frame(2, limit), REPLY
    observed = set()
    reconciled = 0
    for ordinal in range(limit):
        reservations = ordinal + 1
        if not items:
            yield "original-loop-empty", frame(3, limit, reservations, reconciled, 2), REPLY
            break
        identity, observation = items[ordinal % len(items)]
        yield "original-loop-reserved", frame(3, limit, reservations, reconciled, 1), REPLY
        if identity in observed:
            yield "original-loop-repeat", frame(4, limit, reservations, reconciled, 4), REPLY
            break
        observed.add(identity)
        yield "original-loop-new", frame(4, limit, reservations, reconciled, 3), REPLY
        yield "original-loop-request", frame(5, limit, reservations, reconciled), REPLY
        yield "original-loop-observe", frame(6, limit, reservations, reconciled, observation), REPLY
        if observation != 9:
            yield "original-loop-settle", frame(
                observation + 2, limit, reservations, reconciled
            ), REPLY
            reconciled += 1
        yield "original-loop-release", frame(11, limit, reservations, reconciled), REPLY


def cases():
    yield from well_formed_cases()
    for limit in (0, 1, 2, 3, 255, 256, 257, U64_MAX):
        for items in (
            (),
            (("one", 9),),
            tuple((str(index), 5 + index) for index in range(5)),
            (("same full identity", 5), ("same full identity", 8)),
        ):
            yield from original_loop_cases(limit, items)
    yield from original_loop_cases(256, tuple((str(index), 5 + index % 5) for index in range(256)))
    good = frame(0, 256)
    for length in range(REQUEST):
        yield "short-input-before-capacity", good[:length], 0
    for extra in range(1, 10):
        yield "trailing-input", good + bytes(extra), REPLY
    for capacity in range(REPLY):
        yield "short-output-no-write", good, capacity
    for version in (0, 2, U64_MAX):
        changed = struct.pack("<Q", version) + good[8:]
        yield "bad-version-before-capacity", changed, 0
    for phase in range(16):
        for fact in range(16):
            reservations = 0 if phase <= 2 else 1
            yield "phase-fact-matrix", frame(phase, 256, reservations, 0, fact), REPLY
    for phase in range(3, 12):
        fact = {3: 1, 4: 3, 6: 5}.get(phase, 0)
        for reservations, reconciled in (
            (0, 0), (0, 1), (1, 0), (1, 1), (2, 1),
            (256, 255), (256, 256), (257, 0), (U64_MAX, 0), (1, U64_MAX),
        ):
            yield "counter-boundary", frame(
                phase, 256, reservations, reconciled, fact
            ), REPLY
    for phase in range(2, 12):
        reservations = 0 if phase == 2 else 1
        fact = {3: 1, 4: 3, 6: 5}.get(phase, 0)
        for limit in (0, 257, U64_MAX):
            yield "active-invalid-limit-before-capacity", frame(
                phase, limit, reservations, 0, fact
            ), 0
    for index in (1, 3, 4, 5):
        changed = bytearray(good)
        changed[index * 8:(index + 1) * 8] = struct.pack("<Q", U64_MAX)
        yield "u64-maximum-malformed-before-capacity", bytes(changed), 0
