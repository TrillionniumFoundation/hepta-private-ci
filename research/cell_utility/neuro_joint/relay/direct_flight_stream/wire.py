"""Round-scoped local serializations, including the final downlink receipts."""
from hashlib import sha256

from ..direct_flight.simulator import check, digest
from ..direct_flight_graph.wire import ACK, HEADER, accept, timed
from .state import PAIRS, SIZE, encode, merge, transition


def context(plan, day, phase, block):
    return bytes.fromhex(digest([plan, day, phase, block]))


def wire(kind, src, dst, tag, value):
    if kind == 3:
        body = b"".join(bytes((i, v)) for i, v in sorted(value.items()))
    else:
        body = value
    return HEADER.pack(b"FS01", kind, src, dst, tag, len(value), len(body))+body


def receive(message, kind, src, dst, tag):
    check(len(message) >= HEADER.size, "header")
    m, k, a, b, label, count, length = HEADER.unpack_from(message)
    check((m, k, a, b, label) == (b"FS01", kind, src, dst, tag), "round context")
    body = message[HEADER.size:]
    check(len(body) == length, "body length")
    if kind == 3:
        check(length == 2*count, "fact count")
        values = list(zip(body[::2], body[1::2], strict=True))
        data = dict(values)
        check(sorted(data.items()) == values and all(i < PAIRS and 1 <= v <= 15 for i, v in values),
              "canonical facts")
    else:
        check(count == length == SIZE, "state size")
        data = body
    return data, ACK.pack(b"FA01", kind, dst, src, sha256(message).digest())


def link(kind, src, dst, tag, value, ledger, times):
    data = timed(times, "encode", wire, kind, src, dst, tag, value)
    restored, ack = timed(times, "decode", receive, data, kind, src, dst, tag)
    timed(times, "ack", accept, data, ack, kind, src, dst)
    check(restored == value, "receiver reconstruction")
    ledger["messages"] += 1
    ledger["headers"] += HEADER.size
    ledger["receipts"] += len(ack)
    ledger["up" if dst == 0 else "down"] += len(data)-HEADER.size
    ledger["total"] += len(data)+len(ack)
    return restored


def blank():
    return dict(messages=0, headers=0, receipts=0, up=0, down=0, total=0)


def publish(kind, tag, table, ledger, times):
    return [table]+[link(kind, 0, i, tag, table, ledger, times) for i in range(1, 8)]


def initial(plan, day, shards, reverse, times):
    tag = context(plan, day, "refresh", 0)
    ledger = blank()
    body = [encode(facts) for facts in shards]
    values = [body[0]]+[link(1, i, 0, tag, body[i], ledger, times) for i in range(1, 8)]
    words = 0
    for raw in reversed(values) if reverse else values:
        words |= int.from_bytes(raw, "little")
    table = words.to_bytes(SIZE, "little")
    check(table == encode(merge(shards)), "initial evidence")
    rx = publish(2, tag, table, ledger, times)
    check(ledger["total"] == 14*134, "refresh accounting")
    return rx, ledger


def round_trip(plan, day, block, prior, seen, reports, reverse, ledger, times):
    tag = context(plan, day, "online", block)
    accepted = [reports[0]]+[link(3, i, 0, tag, reports[i], ledger, times) for i in range(1, 8)]
    check(accepted == reports, "selected response evidence")
    table, fresh, add, remove = timed(times, "transition", transition, prior, seen,
                                      reversed(accepted) if reverse else accepted)
    rx = publish(4, tag, table, ledger, times)
    return rx, fresh, add, remove
