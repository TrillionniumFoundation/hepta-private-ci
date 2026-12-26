"""Lossless one-session disclosure. Assumes both peers have the agreed history."""
from ..direct_flight_evidence.evidence import ITEM, WORD
from ..direct_flight_witness.price import INF, SLOTS
from ..direct_flight.simulator import check

KINDS = (1, 2, 3)  # buyer, hidden, combined
MODES = ("legacy", "fixed", "absolute", "rank", "context")
LIMIT = 12*10*SLOTS


class Directory:
    def __init__(self, before):
        self.entries = tuple((t, k, value) for t in sorted(before) for k, value in sorted(before[t].items()))
        self.lookup = {(t, k): i for i, (t, k, _) in enumerate(self.entries)}
        check(len(self.entries) <= LIMIT and len(self.lookup) == len(self.entries), "directory shape")
        check(all(1 <= t <= 144 and t % 12 >= 2 and 0 <= k < SLOTS and 0 <= v < INF
                  for t, k, v in self.entries), "directory range")
        self.bits = max(len(self.entries)-1, 0).bit_length()


class Writer:
    def __init__(self):
        self.data = bytearray()
        self.acc = self.n = 0

    def put(self, x, size):
        check(0 <= x < 1 << size, "field range")
        self.acc = (self.acc << size) | x
        self.n += size
        while self.n >= 8:
            self.n -= 8
            self.data.append(self.acc >> self.n)
            self.acc &= (1 << self.n)-1

    def finish(self):
        if self.n:
            self.data.append(self.acc << (8-self.n))
        return bytes(self.data)


class Reader:
    def __init__(self, raw):
        self.raw, self.pos = raw, 0

    def get(self, size):
        p = self.pos
        self.pos += size
        check(self.pos <= len(self.raw)*8, "truncated")
        end = (self.pos+7)//8
        n = int.from_bytes(self.raw[p//8:end], "big")
        return (n >> (8*end-self.pos)) & ((1 << size)-1)

    def finish(self):
        pad = len(self.raw)*8-self.pos
        check(0 <= pad < 8 and self.get(pad) == 0, "length or padding")


def validate(kind, mode, notices, hidden):
    check(kind in KINDS and mode in MODES and (kind != 1 or not hidden)
          and (kind != 2 or not notices), "message kind")
    check(len(notices) <= 12 and len(hidden) <= LIMIT, "counts")
    prior = -1
    for j, k, x in notices:
        check(0 <= j < 576 and j//48 > prior and 0 <= k and (k & ~32768) < SLOTS
              and 0 <= x < INF, "buyer date or value")
        prior = j//48
    last = (0, 0)
    for t, k, x in hidden:
        check(1 <= t <= 144 and t % 12 >= 2 and 0 <= k < SLOTS
              and last < (t, k) and 0 <= x < INF, "hidden order or value")
        last = (t, k)


def width(mode, peak):
    return 4 if mode == "fixed" else max(1, (peak.bit_length()+7)//8)


def encode(kind, mode, notices, hidden, directory=None):
    validate(kind, mode, notices, hidden)
    b, h = len(notices), len(hidden)
    if mode == "legacy":
        counts = (WORD.pack(b) if kind != 2 else b"")+(WORD.pack(h) if kind != 1 else b"")
        return counts+b"".join(ITEM.pack(*v) for rows in (notices, hidden) for v in rows)
    rank = mode in ("rank", "context")
    d = directory.bits if rank else 16
    keys = [(2*(j*SLOTS+(k & 32767))+(k >> 15), 19, x) for j, k, x in notices]
    for t, k, x in hidden:
        if rank:
            i = directory.lookup.get((t, k))
            check(i is not None and x >= directory.entries[i][2], "incompatible public price")
            keys.append((i, d, x-directory.entries[i][2] if mode == "context" else x))
        else:
            keys.append(((t-1)*SLOTS+k, d, x))
    w = width(mode, max((v for _, _, v in keys), default=0))
    out = Writer()
    out.put(4*(13*(w-1)+b)+min(h, 3), 8)
    if h >= 3:
        out.put(h, 16)
    for idx, bits, value in keys:
        out.put(idx, bits)
        out.put(value, 8*w)
    raw = out.finish()
    check(len(raw) == 1+2*int(h >= 3)+(b*(19+8*w)+h*(d+8*w)+7)//8, "byte count")
    return raw


def decode(kind, mode, data, directory=None):
    if mode == "legacy":
        reader = Reader(data)
        b = reader.get(16) if kind != 2 else 0
        h = reader.get(16) if kind != 1 else 0
        check(len(data)*8 == reader.pos+64*(b+h), "legacy shape")
        values = list(ITEM.iter_unpack(data[reader.pos//8:]))
        notices, hidden = values[:b], values[b:]
    else:
        r = Reader(data)
        header, h = divmod(r.get(8), 4)
        a, b = divmod(header, 13)
        w = a+1
        check(w <= 4, "reserved count")
        if h == 3:
            h = r.get(16)
            check(3 <= h <= LIMIT, "escape")
        rank = mode in ("rank", "context")
        d = directory.bits if rank else 16
        check(len(data) == 1+2*int(h >= 3)+(b*(19+8*w)+h*(d+8*w)+7)//8, "expected length")
        notices, hidden, peak = [], [], 0
        for _ in range(b):
            index, flag = divmod(r.get(19), 2)
            j, k = divmod(index, SLOTS)
            x = r.get(8*w)
            peak = max(peak, x)
            notices.append((j, k | (flag << 15), x))
        for _ in range(h):
            i = r.get(d)
            x = r.get(8*w)
            peak = max(peak, x)
            if rank:
                check(i < len(directory.entries), "unknown rank")
                t, k, base = directory.entries[i]
                if mode == "context":
                    x += base
                check(x >= base, "below public")
            else:
                t, k = divmod(i, SLOTS)
                t += 1
            hidden.append((t, k, x))
        r.finish()
        check(width(mode, peak) == w, "noncanonical width")
    validate(kind, mode, notices, hidden)
    return notices, hidden


def exchange(kind, mode, notices, hidden, sender=None, receiver=None):
    request = WORD.pack(kind)
    agreed = WORD.unpack(request)[0]
    data = encode(agreed, mode, notices, hidden, sender)
    observed = decode(kind, mode, data, receiver)
    receipt = WORD.pack(kind)
    check(request == receipt and observed == (notices, hidden), "exact report and acknowledgment")
    return observed, len(request)+len(data)+len(receipt)
