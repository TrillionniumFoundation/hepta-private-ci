"""Standalone read-only HRS1/HTE5-256 reader. Standard library, Python 3.9+."""
from hashlib import sha256
from struct import pack, unpack, unpack_from
from threading import Lock
from typing import NamedTuple

_WIDTH, _STRIDE, _HEAD = 256, 26, 285
_Q, _S, _H = 1 << 48, 1 << 102, 8 << 24
_DOMAIN = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"


def _check(ok, label):
    if not ok:
        raise ValueError(label)


def _digest(value):
    if isinstance(value, str):
        value = bytes.fromhex(value)
    _check(isinstance(value, bytes) and len(value) == 32, "32-byte identity")
    return value


def _integers(blob, count, width):
    _check(len(blob) == (width * count + 7) // 8, "packed size")
    block = int.from_bytes(blob, "big")
    _check(block.bit_length() <= width * count, "left padding")
    mask = (1 << width) - 1
    return [(block >> (j * width)) & mask for j in reversed(range(count))]


def _rates(hrq, pin):
    _check(len(hrq) >= 142 and hrq[:4] == b"HRQ1" and hrq[5] == 255, "HRQ1-256")
    mode, context = hrq[4], hrq[6:110]
    _check(mode <= 5 and hrq[110:142] == pin, "HRQ1 descriptor")
    _check(all(any(context[i:i+32]) for i in (0, 32, 64)) and any(context[96:]), "context")
    pos = 142

    def get(n):
        nonlocal pos
        _check(pos + n <= len(hrq), "HRQ1 field")
        pos += n
        return hrq[pos-n:pos]

    def word():
        return int.from_bytes(get(16), "big")

    def packed(n, w):
        return _integers(get((w*n+7)//8), n, w)

    values = []
    limit = (1 << 128) - 1
    if mode == 0:
        values = [word() for _ in range(_WIDTH)]
    elif mode == 1:
        values = [word()] * _WIDTH
    elif mode == 2:
        while len(values) < _WIDTH:
            count = get(1)[0] + 1
            values.extend([word()] * count)
    elif mode == 3:
        k = get(1)[0] + 1
        table = [word() for _ in range(k)]
        indexes = packed(_WIDTH, (k-1).bit_length())
        _check(max(indexes) < k, "rate dictionary")
        values = [table[i] for i in indexes]
    else:
        while len(values) < _WIDTH:
            n, w = get(2)
            _check(w <= 128 + (mode == 5), "rate width")
            for symbol in packed(n+1, w):
                if mode == 5:
                    v = values[-1] if values else 0
                    if len(values) >= 2 and values[-2]:
                        v = min(limit, v * v // values[-2])
                    symbol = v + ((symbol >> 1) ^ -(symbol & 1))
                _check(0 <= symbol <= limit, "expanded rate")
                values.append(symbol)
    _check(len(values) == _WIDTH and pos == len(hrq), "HRQ1 length")
    raw = b"".join(v.to_bytes(16, "big") for v in values)
    identity = sha256(_DOMAIN + context + pack(">Q", len(values)) + raw).digest()
    _check(identity == pin, "expanded HRQ1 identity")
    return tuple(values), context[64:96]


def _words(data, n, dictionary):
    k = data[0]+1 if dictionary else n
    if dictionary:
        data = data[1:]
    _check(k <= n and len(data) >= k * _STRIDE, "row count")
    table = [data[i:i+_STRIDE] for i in range(0, k * _STRIDE, _STRIDE)]
    rest = data[k * _STRIDE:]
    if not dictionary:
        _check(not rest, "literal rows")
        return table
    keys = _integers(rest, n, (k-1).bit_length())
    _check(max(keys) < k, "row dictionary")
    return [table[i] for i in keys]


def _changes(data):
    n = data[0]
    if n:
        _check(len(data) >= 1+2*n, "ranges")
        at = []
        for i in range(1, 1+2*n, 2):
            start, span = data[i:i+2]
            _check(start+span < _WIDTH and (not at or at[-1] < start), "range")
            at.extend(range(start, start+span+1))
        return at, data[1+2*n:]
    m = int.from_bytes(data[1:33], "little")
    _check(len(data) >= 33 and m, "bitmap")
    return [j for j in range(_WIDTH) if (m >> j) & 1], data[33:]


def _apply(record, predecessor):
    mode, body = record[0], record[318:]
    if mode in (0, 1):
        rows = _words(body, _WIDTH, mode == 1)
    else:
        _check(predecessor is not None and mode in (2, 3, 4), "row dependency")
        rows = [predecessor[i:i+_STRIDE] for i in range(_HEAD, len(predecessor)-32, _STRIDE)]
        if mode == 2:
            _check(not body, "repeat length")
        else:
            indices, packed = _changes(body)
            for j, row in zip(indices, _words(packed, len(indices), mode == 4)):
                rows[j] = row
    return record[1:286] + b"".join(rows) + record[286:318]


def _nearest(n, d):
    q, r = divmod(abs(n), d)
    q += int(2*r > d or (2*r == d and q % 2))
    return -q if n < 0 else q


def _advance(anchor, drive, rate, elapsed):
    end = drive * _Q
    if not elapsed or not rate or anchor == end:
        return anchor
    p = rate * elapsed
    if p > 64 * _S:
        return end
    shift = 0
    while 4 * p > (_S << shift):
        shift += 1
    z = _nearest(p, 1 << shift)
    coeff = _S
    for k in range(20, 0, -1):
        coeff = _S - _nearest(z * coeff, k * _S)
    for _ in range(shift):
        coeff = _nearest(coeff * coeff, _S)
    value = end + _nearest((anchor-end) * coeff, _S)
    _check(min(anchor, end) <= value <= max(anchor, end), "convex interval")
    return value


def _readout(wire, rates, seq, now):
    states = []
    for j, rate in enumerate(rates):
        start = _HEAD + _STRIDE*j
        a = int.from_bytes(wire[start:start+10], "big", signed=True)
        t, drive, prediction = unpack_from(">Qii", wire, start+10)
        _check(0 < t <= now and abs(a) <= _Q * _H, "anchor")
        _check(max(abs(drive), abs(prediction)) <= _H, "signal")
        _check((t == now and a == drive*_Q) if seq == 1 else t < now, "time")
        states.append(_advance(a, drive, rate, now-t))
    hidden = b"".join(v.to_bytes(16, "big", signed=True) for v in states)
    visible = pack(">256q", *(_nearest(v, _Q) for v in states))
    return hidden, visible


class Snapshot(NamedTuple):
    sequence: int
    micros: int
    frame: bytes
    hidden: bytes
    visible: bytes
    ranges: tuple
    reused_sequence: int

    @property
    def read_bytes(self):
        return sum(n for _, n in self.ranges)


class Reader:
    """One frozen archive. Retain an old Snapshot to keep its exact view after a switch.

    Reader(read, size, expected_sha256, pin, frame_sha256) checks the complete object first.
    From a separately pinned stripe index, use from_receiver(...), then verify_all() at
    completion. A missing-stripe exception from the receiver passes through unchanged.
    """

    def __init__(self, read, size, expected_sha256, pin, frame_sha256):
        self._setup(read, size, expected_sha256, pin, frame_sha256)
        self.verify_all()

    @classmethod
    def from_receiver(cls, receiver, size, expected_sha256, pin, frame_sha256):
        _check(receiver.size == size and _digest(receiver.total_sha256) == _digest(expected_sha256),
               "pinned receiver directory")
        obj = cls.__new__(cls)
        obj._setup(receiver.read, size, expected_sha256, pin, frame_sha256)
        return obj

    def _setup(self, read, size, expected_sha256, pin, frame_sha256):
        _check(callable(read) and type(size) is int and size > 10, "read interface")
        self._read, self.size = read, size
        self._expected, self._pin = _digest(expected_sha256), _digest(pin)
        self._frames = tuple(map(_digest, frame_sha256))
        _check(self._frames, "independent frame identities")
        self._io = Lock()
        self._pointer = Lock()
        self._active = None
        self._header = None
        self._complete = False

    def _take(self, offset, length):
        _check(0 <= offset <= self.size-length and length > 0, "read bounds")
        data = self._read(offset, length)
        _check(isinstance(data, bytes) and len(data) == length, "exact read")
        return data

    @property
    def complete(self):
        return self._complete

    def verify_all(self):
        """Re-read the whole object, regardless of prior loads. No snapshot is installed."""
        with self._io:
            digest = sha256()
            for pos in range(0, self.size, 65536):
                digest.update(self._take(pos, min(65536, self.size-pos)))
            _check(digest.digest() == self._expected, "HRS1 object")
            self._complete = True
            return digest.hexdigest()

    def current(self):
        with self._pointer:
            return self._active

    def load(self, sequence):
        """Random access without consulting or replacing the active frame."""
        with self._io:
            return self._resolve(sequence, None)

    def switch(self, sequence):
        """Publish only a fully reconstructed immutable snapshot. Safe to retry on missing data."""
        with self._io:
            snapshot = self._resolve(sequence, self.current())
            with self._pointer:
                self._active = snapshot
            return snapshot

    def _resolve(self, seq, initial):
        _check(type(seq) is int and 1 <= seq <= len(self._frames), "sequence")
        reads = []

        def take(pos, n):
            data = self._take(pos, n)
            reads.append((pos, n))
            return data

        if self._header is None:
            magic, count, n = unpack(">4sIH", take(0, 10))
            _check(magic == b"HRS1" and count == len(self._frames), "HRS1 index")
            prefix = take(10, n+4*count)
            rates, weights = _rates(prefix[:n], self._pin)
            base = 10+len(prefix)
            cuts = tuple(base+k for k in unpack_from(">%dI" % count, prefix, n)) + (self.size,)
            _check(cuts[0] == base and all(b-a >= 318 for a, b in zip(cuts, cuts[1:])), "offsets")
            self._header = rates, weights, cuts
        rates, weights, cuts = self._header
        stack = []
        previous = None
        reused = 0
        for i in range(seq-1, -1, -1):
            record = take(cuts[i], cuts[i+1]-cuts[i])
            stack.append((i+1, record))
            if record[0] < 2:
                break
            if initial is not None and i == initial.sequence:
                previous = initial.frame
                reused = i
                break
        for number, item in reversed(stack):
            wire = _apply(item, previous)
            _check(len(wire) == 6973 and wire[:5] == b"HTE5\x01", "HTE5")
            _check(sha256(wire).digest() == self._frames[number-1], "independent frame")
            _check(sha256(wire[:-32]).digest() == wire[-32:], "checkpoint id")
            _check(wire[5:37] == self._pin and wire[37:69] == weights, "definition")
            _check(all(any(wire[k:k+32]) for k in range(101, 261, 32)), "binding fields")
            ident, now, width = unpack_from(">QQQ", wire, 261)
            _check(ident == number and now >= number and width == _WIDTH, "clock and width")
            _check((number == 1) == (wire[69:101] == bytes(32)), "origin")
            if previous is not None:
                _check(wire[69:101] == previous[-32:] and now > unpack_from(">Q", previous, 269)[0],
                       "predecessor")
            previous = wire
        hidden, visible = _readout(previous, rates, seq, now)
        return Snapshot(seq, now, previous, hidden, visible, tuple(reads), reused)
