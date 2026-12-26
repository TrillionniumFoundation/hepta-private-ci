"""Bounded, reversible fields on one outstanding ordered request. No ambient record boundaries."""
from io import BytesIO
import json
from pathlib import Path
from struct import Struct

from prefix import Q, encoded
from stream_owner import require
from ..drift.wire import ACK, ARMS, HEADER, OK, DENY


LIMIT = 120*10*32*2*64
LENGTH = Struct(">I")
# Request tags >= 75 are disjoint from the high byte of every small delivery.
WELCOME, ENROLL, LONG, AUDIT, STOP = range(75, 80)
REFUSED, READY, LATE, REPEAT, EVIDENCE, END = range(240, 246)


def take(stream, n):
    data = stream.read(n)
    require(len(data) == n, "truncated field")
    return data


def read(stream, n=1):
    return int.from_bytes(take(stream, n), "big")


def number(n, size=1):
    return n.to_bytes(size, "big")


def block(data):
    require(len(data) <= 1_000_000, "oversized record")
    return LENGTH.pack(len(data))+data


def pull(stream):
    size = read(stream, 4)
    require(0 < size <= 1_000_000, "bad record size")
    return take(stream, size)


def vector(q):
    require(len(q) == 5 and all(type(x) is int and 0 < x < Q for x in q), "Q24 vector")
    return b"".join(number(x, 3) for x in q)


def read_vector(stream):
    return [read(stream, 3) for _ in range(5)]


def fixed(text):
    raw = bytes.fromhex(text)
    require(len(raw) == 32 and raw.hex() == text, "noncanonical fixed field")
    return raw


def split(config):
    stamp = config["model"][0]
    path = Path(config["path"])
    require(path.name == str(config["name"]), "path key")
    return (config["domain"], config["purpose"], config["worker"], str(path.parent), stamp[0])


def greet(common):
    return number(WELCOME)+b"".join(number(len(raw), 2)+raw
                                    for raw in (s.encode("utf8") for s in common[:4]))+fixed(common[4])


def welcome(stream):
    prefix = tuple(take(stream, read(stream, 2)).decode("utf8") for _ in range(4))
    return (*prefix, take(stream, 32).hex())


def grants(grant):
    require(len(grant) == 3, "grant dimensions")
    return b"".join(map(fixed, grant))


def register(config, common):
    require(common == split(config), "different public fields")
    stamp, q = config["model"]
    local = config["feedback"]
    bits = (int(config["approved"])+2*int(config["update_approved"])+
            4*int(q is not None)+8*int(local is not None))
    return b"".join((bytes([ENROLL, config["name"], bits]), fixed(stamp[1]), number(stamp[2], 8),
                     fixed(stamp[3]), number(stamp[4], 8), grants(config["shadow"]),
                     grants(local) if local is not None else b"", vector(q) if q is not None else b""))


def enrollment(stream, common):
    require(common is not None, "no shared registration")
    domain, purpose, worker, parent, policy = common
    index, flags = take(stream, 2)
    require(flags < 16 and index < len(ARMS), "inventory")
    stamp = [policy, take(stream, 32).hex(), read(stream, 8), take(stream, 32).hex(), read(stream, 8)]
    shadow = [take(stream, 32).hex() for _ in range(3)]
    local = [take(stream, 32).hex() for _ in range(3)] if flags & 8 else None
    vector = read_vector(stream) if flags & 4 else None
    return dict(domain=domain, purpose=purpose, worker=worker, path=str(Path(parent)/str(index)),
                name=index, model=[stamp, vector], shadow=shadow, feedback=local,
                approved=bool(flags & 1), update_approved=bool(flags & 2))


def rank(index, seq, n, reset, size):
    require(0 <= index < 10 and 1 <= seq <= 120 and 1 <= n <= 32 and reset in (0, 1)
            and 0 <= size < 64, "short range")
    return ((((seq-1)*10+index)*32+n-1)*2+reset)*64+size


def fields(slot):
    require(0 <= slot < LIMIT, "short ordinal")
    value, size = divmod(slot, 64)
    value, reset = divmod(value, 2)
    value, n = divmod(value, 32)
    seq, index = divmod(value, 10)
    return index, seq+1, n+1, reset, size


def request(msg, common):
    if msg == b"Z":
        return number(STOP)
    if msg[:1] == b"I":
        return register(json.loads(msg[1:]), common)
    if msg[:1] == b"V":
        return number(AUDIT)+msg[1:]
    require(msg[:1] == b"P", "unknown method")
    index, seq, n, reset = HEADER.unpack(msg[1:1+HEADER.size])
    actual = msg[1+HEADER.size:]
    if seq > 120 or n > 32 or len(actual) >= 64:
        return number(LONG)+block(msg)
    return number(rank(index, seq, n, reset, len(actual)), 3)+actual


def restore(stream, common):
    tag = read(stream)
    if tag < WELCOME:
        *body, size = fields((tag << 16)+read(stream, 2))
        return b"P"+HEADER.pack(*body)+take(stream, size)
    if tag == ENROLL:
        return b"I"+encoded(enrollment(stream, common))
    if tag == LONG:
        raw = pull(stream)
        require(raw.startswith(b"P"), "long delivery only")
        return raw
    if tag == AUDIT:
        return b"V"+take(stream, 1)
    if tag == STOP:
        return b"Z"
    require(tag == WELCOME and common is None, "unknown opcode or second initialization")
    return welcome(stream)


def width(n):
    require(1 <= n <= 256*65, "number of audit symbols")
    return ((3**n-1).bit_length()+7)//8


def pack(symbols):
    z = 0
    for s in symbols:
        require(type(s) is int and 0 <= s < 3, "ternary audit")
        z = 3*z+s
    return number(z, width(len(symbols)))


def unpack(stream, n):
    z = read(stream, width(n))
    items = []
    for _ in range(n):
        z, item = divmod(z, 3)
        items.append(item)
    require(not z, "unused ternary word")
    return items[::-1]


def audit_body(symbols):
    # Every accepted record is nonempty and ends in a confirmed reply.
    # This end symbol remains independently checked on both pipes.
    require(symbols and symbols[-1] == 0, "no completed trial")
    return pack(symbols[:-1]) if len(symbols) > 1 else b""


def reply(msg, answer):
    if answer == DENY:
        return number(REFUSED)
    if answer == OK:
        return number(READY)
    if msg == b"Z":
        return number(END)+block(answer)
    if msg[:1] == b"V":
        seq, q, symbols = json.loads(answer)
        return b"".join((number(EVIDENCE), number(seq, 2), number(len(symbols), 2),
                         number(int(q is not None)), vector(q) if q is not None else b"",
                         audit_body(symbols)))
    require(msg[:1] == b"P" and answer[:1] in (OK, b"D"), "bad confirmation")
    n, = ACK.unpack(answer[1:])
    require(n, "zero receipt")
    if n <= 120:
        return number(2*(n-1)+int(answer[:1] != OK))
    return number(LATE if answer[:1] == OK else REPEAT)+answer[1:]


def recover(stream):
    head = read(stream)
    if head < REFUSED:
        return (b"D" if head % 2 else OK)+ACK.pack(head//2+1)
    if head == REFUSED:
        return DENY
    if head == READY:
        return OK
    if head in (LATE, REPEAT):
        return (OK if head == LATE else b"D")+take(stream, 2)
    if head == END:
        return pull(stream)
    require(head == EVIDENCE, "invalid answer")
    seq, n, present = read(stream, 2), read(stream, 2), read(stream)
    require(present < 2, "model flag")
    q = read_vector(stream) if present else None
    require(1 <= n <= 256*65, "audit length")
    symbols = unpack(stream, n-1) if n > 1 else []
    return encoded([seq, q, symbols+[0]])


def check_request(blob, common):
    data = BytesIO(blob)
    logical = restore(data, common)
    require(not data.read(), "trailing bytes")
    return logical
