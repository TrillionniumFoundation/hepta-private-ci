"""Finite-alphabet ranking and paid framing. No learned parameters in the codec."""
from bisect import bisect_right
from functools import lru_cache

from stream_owner import require
from ..allocation.policy import RULES
from ..frames.codec import take
from ..frames.reader import Capture
from ..insertion.model import rows
from ..solo.codec import CONTROL, INACTIVE, STEP, unpack_packet
from ..solo.verifier import windows
from ..barrier.codec import ARMS, NO_END, rule


CASES = ("K", "C")


def width(s):
    return ((3**(s-1)-1).bit_length()+7)//8


# All tag values must be disjoint from actual activation, control, absence and exception messages.
ESC = (241, 242, 243)
HIGH = tuple(i for i in range(256) if i not in (CONTROL[0], NO_END[0], *ESC) and not STEP <= i < STEP+10)
FIELDS = tuple((s, m) for s in range(1, 65) for m in range(width(s)+1))
INDEX = {pair: i for i, pair in enumerate(FIELDS)}
START = tuple((256**m-1)//255 for m in range(width(64)+2))
require(len(FIELDS) == 493 and len(HIGH)*256 >= 120*len(FIELDS), "header capacity")


def advance(state, y):
    return 0 if y == 0 else y+2*int(state > 0)


@lru_cache(maxsize=12000)
def counts(mode, s, state):
    """Number of continuations of length s for each total number of disagreements."""
    prefer = mode >> state & 1
    if s == 1:
        return (0, 1) if prefer else (1, 0)
    bins = [0]*(s+1)
    for y in range(3):
        shift = int(y != prefer)
        for i, amount in enumerate(counts(mode, s-1, advance(state, y))):
            bins[i+shift] += amount
    return tuple(bins)


def block_size(mode, s, state, y, loss):
    suffix = counts(mode, s-1, advance(state, y))
    delta = int(y != (mode >> state & 1))
    return suffix[loss-delta] if 0 <= loss-delta < s else 0


def rank(records, mode):
    pairs = list(rows(records))
    s = len(pairs)
    require(1 <= s <= 64 and pairs[-1][1] == 0, "terminated")
    index = 0
    if mode is None:
        for _, y in pairs[:-1]:
            index = index*3+y
        return index
    remaining = sum(y != (mode >> state & 1) for state, y in pairs)
    index = sum(counts(mode, s, 0)[:remaining])
    for i, (state, y) in enumerate(pairs[:-1]):
        for other in range(y):
            index += block_size(mode, s-i, state, other, remaining)
        remaining -= y != (mode >> state & 1)
    return index


def restore(index, s, mode):
    require(1 <= s <= 64 and 0 <= index < 3**(s-1), "unused rank")
    if mode is None:
        symbols = [0]
        for _ in range(s-1):
            index, y = divmod(index, 3)
            symbols.append(y)
        return windows(reversed(symbols))
    for remaining, size in enumerate(counts(mode, s, 0)):
        if index < size:
            break
        index -= size
    symbols, state = [], 0
    for t in range(s, 1, -1):
        for y in range(3):
            size = block_size(mode, t, state, y, remaining)
            if index < size:
                remaining -= y != (mode >> state & 1)
                state = advance(state, y)
                symbols.append(y)
                break
            index -= size
        else:
            raise ValueError("no suffix")
    require(index == 0 and remaining == (mode >> state & 1), "terminal mismatch")
    return windows(symbols+[0])


def short(s):
    return (256**width(s)-3**(s-1))//255


def body(case, index, s):
    require(case in CASES and 1 <= s <= 64 and 0 <= index < 3**(s-1), "rank")
    if case == "K":
        m = bisect_right(START, index)-1
        return (index-START[m]).to_bytes(m, "big")
    limit = short(s)
    if index < limit:
        return index.to_bytes(width(s)-1, "big")
    return (index+255*limit).to_bytes(width(s), "big")


def read_body(stream, case, s, m):
    if case == "K":
        return START[m]+int.from_bytes(take(stream, m), "big")
    if s == 1:
        return 0
    head = int.from_bytes(take(stream, width(s)-1), "big")
    limit = short(s)
    if head < limit:
        return head
    return 256*head+take(stream, 1)[0]-255*limit


def header(case, k, seq, status, s, m):
    fixed = rule(k) in RULES
    require(1 <= seq <= 120 and status in range(4), "controls")
    require(not fixed or status == INACTIVE, "fixed status")
    require(1 <= s <= 64 and 0 <= m <= width(s), "length")
    if case == "K":
        head, tail = divmod((seq-1)*len(FIELDS)+INDEX[s, m], 256)
        prefix = b"" if fixed or status == 0 else bytes([240+status])
        return prefix+bytes([HIGH[head], tail])
    base = 64*(seq-1)+s-1
    return (base if fixed else 4*base+status).to_bytes(2, "big")


def read_header(stream, first, case, k):
    key = rule(k)
    require(len(first) == 1, "missing completion")
    if case == "C":
        seq, count, status = unpack_packet(key, first+take(stream, 1))
        return seq, status, count+1, None
    status = INACTIVE if key in RULES else 0
    if first[0] in ESC:
        require(key not in RULES, "unexpected status")
        status = first[0]-240
        first = take(stream, 1)
    high = HIGH.index(first[0])
    index, pair = divmod(256*high+take(stream, 1)[0], len(FIELDS))
    require(index < 120, "ordinal")
    return index+1, status, *FIELDS[pair]


def request(case, k, seq, observed, mode, status):
    s = sum(1+len(w) for w in observed)
    data = body(case, rank(observed, None if k == "T" else mode), s)
    return header(case, k, seq, status, s, len(data))+data, len(data)


def parse(stream, first, case, k, mode):
    captured = Capture(stream)
    seq, status, s, m = read_header(captured, first, case, k)
    index = read_body(captured, case, s, m)
    records = restore(index, s, None if k == "T" else mode)
    raw = first+bytes(captured.packet)
    require(request(case, k, seq, records, mode, status)[0] == raw, "canonical")
    return raw, seq, status, records
