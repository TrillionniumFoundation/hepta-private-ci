"""Mixed-radix frames. The error octet and the two success classes are disjoint."""
from stream_owner import require
from ..causal.online import CHANNELS, WITHDRAWN, controls
from ..allocation.policy import RULES
from ..frames.codec import audit_body, take, unpack


LABELS = (*RULES, *CHANNELS)
CONTROL = b"\xf8"
ERROR = b"\xff"
UPDATE = 0xf000
PENDING = -1


def field(raw, shape):
    require(len(raw) == len(shape), "fields")
    v = 0
    for x, n in zip(raw, shape):
        require(type(x) is int and 0 <= x < n, "field range")
        v = v*n+x
    return v


def restore(z, shape):
    values = []
    for n in reversed(shape):
        z, i = divmod(z, n)
        values.append(i)
    require(z == 0, "unused word")
    return tuple(reversed(values))


def request(i, seq, n, data, status, joint):
    states = 4 if joint else 1
    require(joint or status == PENDING, "no bundled consent")
    code = field((i, seq-1, n-1, len(data), status if joint else 0), (8, 120, 32, 64, states))
    return code.to_bytes(3, "big")+data


def read_request(stream, joint):
    tag = take(stream, 1)
    if tag == CONTROL:
        return None
    if tag[0] >= UPDATE >> 8:
        k, s, status = restore(int.from_bytes(tag+take(stream, 1), "big")-UPDATE, (4, 120, 4))
        return (k+4, s+1, status)
    header = int.from_bytes(tag+take(stream, 2), "big")
    k, s, n, length, status = restore(header, (8, 120, 32, 64, 4 if joint else 1))
    return k, s+1, n+1, take(stream, length), status if joint else PENDING


def update(i, seq, status, repeated=None):
    args = (i-4, seq-1, status)
    if repeated is not None:
        args += (int(repeated),)
    rank = field(args, (4, 120, 4, 2)[:len(args)])
    return (UPDATE+rank).to_bytes(2, "big")


def receipt(i, seq, mask, ys, status, repeated, joint):
    require(joint or status == PENDING, "split receipt")
    rank = field((i, seq-1, mask, len(ys)-1, int(repeated), status if joint else 0),
                 (8, 120, 32, 64, 2, 4 if joint else 1))
    return rank.to_bytes(3, "big")+audit_body(ys)


def read_reply(stream, joint):
    tag = take(stream, 1)
    if tag == ERROR:
        return ERROR
    if tag[0] >= UPDATE >> 8:
        rank = int.from_bytes(tag+take(stream, 1), "big")-UPDATE
        k, s, status, duplicate = restore(rank, (4, 120, 4, 2))
        return k+4, s+1, status, duplicate
    header = int.from_bytes(tag+take(stream, 2), "big")
    i, s, mask, tail, duplicate, status = restore(header, (8, 120, 32, 64, 2, 4 if joint else 1))
    symbols = unpack(stream, tail) if tail else []
    return i, s+1, mask, symbols+[0], status if joint else PENDING, duplicate


def consent(i, seq, retired):
    return WITHDRAWN if i < 4 else controls(seq, retired)[i-4]
