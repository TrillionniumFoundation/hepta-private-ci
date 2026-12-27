"""Structural and numerical preflight only. No claims of provenance or authority."""
from itertools import islice

Q = 2**32
ZERO = bytes(32)
ERRORS = {0: 'Ok', 1: 'InvalidBounds', 2: 'InvalidDiscount', 3: 'Horizon',
          5: 'Arithmetic', 7: 'MissingDigest', 8: 'Sequence', 9: 'DuplicateEvent'}


class Rejected(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(ERRORS[code])


def typed_field(ok):
    if not ok:
        raise TypeError('typed input required')


def word(x):
    typed_field(type(x) is int and -(1 << 63) <= x < (1 << 63))
    return x


def tag(x):
    typed_field(type(x) is bytes and len(x) == 32)
    return x


def evaluate(engine, path, context, identities):
    """context is 5 bytes32 values. identities contains (u64, bytes32, bytes32) rows."""
    events, terminal, lower, upper = path
    events = tuple(islice(events, 513))
    if not 1 <= len(events) <= 512:
        raise Rejected(3)
    terminal, lower, upper = map(word, (terminal, lower, upper))
    if lower >= upper or not lower <= terminal <= upper:
        raise Rejected(1)
    context = tuple(islice(context, 6))
    typed_field(len(context) == 5)
    if ZERO in tuple(map(tag, context)):
        raise Rejected(7)
    ids = tuple(islice(identities, len(events) + 1))
    typed_field(len(ids) == len(events))
    seen = set()
    numeric = []
    for i, ((instant, discount), (seq, event, preference)) in enumerate(zip(events, ids), 1):
        typed_field(type(seq) is int and 0 <= seq < 2**64)
        if seq != i:
            raise Rejected(8)
        if tag(event) == ZERO or tag(preference) == ZERO:
            raise Rejected(7)
        if event in seen:
            raise Rejected(9)
        seen.add(event)
        if not 0 <= word(discount) <= Q:
            raise Rejected(2)
        if not lower <= word(instant) <= upper:
            raise Rejected(1)
        numeric.append((instant, discount))
    return engine.evaluate(numeric, terminal, lower, upper)
