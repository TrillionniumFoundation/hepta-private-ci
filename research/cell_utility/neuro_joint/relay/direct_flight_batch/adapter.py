from ctypes import create_string_buffer
from ..direct_flight.simulator import check
from ..direct_flight_offer.value import ALL, INF, choose, coverage
from ..direct_flight_witness.price import SLOTS
from ..direct_flight_closed.formula import Direct, legal_pairs, share
from ..direct_flight_closed.kernel import IN, OUT, OUTPUT, pack, verify as verify_single

MAX = 6305


def encode(pairs):
    return b"".join(pack(*item) for item in pairs)


def decode(data):
    return list(OUTPUT.iter_unpack(data))


def python(pairs):
    return [share(*item) for item in pairs]


class Native:
    def __init__(self, calls, label):
        self.call = calls[label]
        self.bulk = label.endswith("_batch")
        self.buf = create_string_buffer(MAX*OUT if self.bulk else OUT)

    def item(self, frame):
        check(self.call(frame, len(frame), self.buf, OUT) == 0, "status")
        return self.buf.raw

    def frame(self, pairs):
        return encode(pairs) if self.bulk else [pack(*pair) for pair in pairs]

    def encoded(self, frames):
        if self.bulk:
            n = len(frames)
            check(n <= MAX*IN and n % IN == 0, "input shape")
            length = n//IN*OUT
            check(self.call(frames, n, self.buf, length) == 0, "status")
            return self.buf[:length]
        return [self.item(f) for f in frames]

    def read(self, raw):
        return decode(raw) if self.bulk else [OUTPUT.unpack(v) for v in raw]

    def __call__(self, pairs):
        if self.bulk:
            return decode(self.encoded(encode(pairs)))
        return [OUTPUT.unpack(self.item(pack(*pair))) for pair in pairs]


def verify(calls):
    report = verify_single(calls)
    pairs = legal_pairs()
    good = encode(pairs)
    malformed = [(b"x", 0), (good[:-1], OUT*MAX), (good, MAX*OUT-1), (good, MAX*OUT+1),
                 (good[:IN], 0), (good+good[:IN], (1+MAX)*OUT)]
    bad = [(0, 0), (0, 1), (127, 64), (256, 0), (1, 256), (1 << 63, 0), (1, 1 << 63)]
    wrong = []
    for item in bad:
        for j in (0, MAX//2, MAX-1):
            wrong.append(good[:j*IN]+pack(*item)+good[(j+1)*IN:])
    answers = python(pairs)
    sentry = b"Z"*(OUT*(MAX+1))
    for name in ("c_batch","hia_batch"):
        method = Native(calls, name)
        for part in ([], pairs[:1], pairs[:2], pairs[:3], pairs[:11], pairs):
            check(method(part) == answers[:len(part)], "bulk answer")
        buf = create_string_buffer(sentry, len(sentry))
        for data, size in malformed:
            status = method.call(data, len(data), buf, size)
            check(status == 100 and buf.raw == sentry, "shape write")
        for data in wrong:
            status = method.call(data, len(data), buf, OUT*MAX)
            check(status == 101 and buf.raw == sentry, "invalid item write")
    return dict(single=report, batch_lengths=[0,1,2,3,11,MAX], bad_shapes=len(malformed), bad_masks=len(wrong))


def allocate(out, method):
    """Accumulate the signed slot coefficients from the original host reduction."""
    shares = [v.copy() for v in out.shares]
    vectors = method(out.terms)
    for (hits, up, down), vector in zip(out.terms.values(), vectors, strict=True):
        for row, marginal in zip(shares, vector, strict=True):
            row[0] += hits*marginal
            row[1] += up*marginal
            row[2] += down*marginal
    return shares


# Keep exactly the original sparse-event pass. Separate complete() for batch timing.
def prepare(events, tape):
    check(len(choose(events, ALL)) == len(events), "unobserved replacement risk")
    out = Direct()
    for mask in coverage(events):
        out.emit(mask, 0, 0, 1)
    previous = -1
    for date, updates in tape:
        check(date >= previous and date >= 0 and len(updates) == 8, "time or shape")
        if date != previous:
            books = {}
            previous = date
        changes = []
        out.stats[0] += 1
        for slot in sorted(set().union(*updates)):
            check(0 <= slot < SLOTS, "slot range")
            p = books.get(slot, (INF,)*8)
            q = list(p)
            for i, row in enumerate(updates):
                if slot in row:
                    check(0 <= row[slot] < p[i], "strict local improvement")
                    q[i] = row[slot]
            q = books[slot] = tuple(q)
            out.slot(p, q)
            changes.append((p, q))
        if len(changes) >= 3:
            out.correct(changes)
    out.stats[4] = len(out.terms)
    return out
