"""Original replay branch model, independent of Core IR and native replies.

Only map presence/state and original validation-service order are represented.
The frozen Rust replay/reopen functions separately compare full consumer objects.
SHA computation, complete digest equality, Unicode trim and SQL remain original
services and are not claimed as calculations performed by this model or Core.
"""
import struct

INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
MAX_U64 = (1 << 64) - 1


def encode(words):
    return struct.pack("<9Q", *words)


def original_branch(words):
    _, kind, phase, binding, state, witness, outcome, _, _ = words
    if phase == 0:
        if kind == 1:
            return (17, 0) if binding else (1, 0)
        if not binding:
            return 16, 0
        if kind in (2, 5):
            return 2, 0
        if kind == 3:
            return 1, 0
        if state != 2:
            return 20, 0
        return 6, {1: 3, 2: 4, 3: 2}[outcome]
    if kind == 1:
        return 3, 1
    if kind == 2:
        return (4, 3) if state == 1 else (18, 0)
    if kind == 3:
        return (5, 2) if state in (1, 2) else (19, 0)
    if state != 3:
        return 21, 0
    return (22, 0) if witness else (7, 0)


def valid_frame(source):
    if len(source) != 72:
        return False
    version, kind, phase, binding, state, witness, outcome, _, reserved = struct.unpack("<9Q", source)
    if version != 1 or not 1 <= kind <= 5 or phase not in (0, 1):
        return False
    if binding not in (0, 1) or not 0 <= state <= 4 or witness not in (0, 1) or reserved != 0:
        return False
    if (kind == 4 and outcome not in (1, 2, 3)) or (kind != 4 and outcome != 0):
        return False
    if phase == 1 and not ((kind == 1 and binding == 0) or (kind in (2, 3, 5) and binding == 1)):
        return False
    return True


def expected(source, capacity):
    # Input errors precede output-capacity errors; neither writes any output.
    if not valid_frame(source):
        return INVALID, b""
    if capacity < 88:
        return SHORT, b""
    return 88, source + struct.pack("<2Q", *original_branch(struct.unpack("<9Q", source)))


def well_formed_cases():
    for kind in range(1, 6):
        for phase in (0, 1):
            for binding in (0, 1):
                for state in range(5):
                    for witness in (0, 1):
                        for outcome in ((1, 2, 3) if kind == 4 else (0,)):
                            for sequence in (0, 1, MAX_U64):
                                source = encode((1, kind, phase, binding, state, witness, outcome, sequence, 0))
                                if valid_frame(source):
                                    yield "original-private-state-domain", source, 104


def cases():
    yield from well_formed_cases()
    valid = encode((1, 5, 1, 1, 3, 1, 0, MAX_U64, 0))
    for length in range(72):
        yield "short-input-before-capacity", valid[:length], 0
    for extra in range(1, 10):
        yield "noncanonical-trailing-input", valid + b"\0" * extra, 104
    for slot, value in [(0, 0), (0, MAX_U64), (1, 0), (1, 6), (2, 2),
                        (3, 2), (4, 5), (5, 2), (6, 1), (8, 1), (8, MAX_U64)]:
        words = list(struct.unpack("<9Q", valid))
        words[slot] = value
        yield "malformed-domain-before-capacity", encode(words), 0
        yield "malformed-domain-before-capacity", encode(words), 104
    for words in [(1, 4, 1, 1, 2, 0, 1, 0, 0), (1, 1, 1, 1, 0, 0, 0, 0, 0),
                  (1, 2, 1, 0, 1, 0, 0, 0, 0), (1, 3, 1, 0, 2, 0, 0, 0, 0),
                  (1, 5, 1, 0, 3, 0, 0, 0, 0), (1, 4, 0, 1, 2, 0, 0, 0, 0),
                  (1, 4, 0, 1, 2, 0, 4, 0, 0)]:
        yield "invalid-continuation", encode(words), 104
    for capacity in range(88):
        yield "short-output-untouched", valid, capacity
