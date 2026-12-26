"""Exact local frame generation, acceptance and accounting for eight logical cells."""
from hashlib import sha256
from struct import Struct
from time import perf_counter_ns, process_time_ns

from ..direct_flight.simulator import check
from .graph import Edge, N, support

HEADER = Struct("!4sBBB32sII")
ACK = Struct("!4sBBB32s")
RECORD = Struct("!BBBIIIIB")
BIT_BYTES = (N+7)//8
KINDS = {"A": 1, "E": 2, "D": 3, "support": 4}


def bitmap(bits):
    raw = bytearray(BIT_BYTES)
    for i in bits:
        check(0 <= i < N, "bit index")
        raw[i//8] |= 1 << (i % 8)
    return bytes(raw)


def action(raw, i):
    check(0 <= i < N, "decision index")
    return (raw[i//8] >> (i % 8)) & 1


def unpack(raw):
    check(len(raw) == BIT_BYTES and raw[-1] >> (N % 8) == 0, "bitmap or padding")
    return {i for i in range(N) if action(raw, i)}


def frame(kind, src, dst, plan, data):
    if kind in (1, 2, 3):
        body = b"".join(RECORD.pack(*e.fields()) for e in sorted(data))
    else:
        body = bitmap(data)
    return HEADER.pack(b"FG01", kind, src, dst, plan, len(data), len(body))+body


def receive(packet, kind, src, dst, plan):
    check(len(packet) >= HEADER.size, "missing header")
    magic, k, u, v, identity, count, length = HEADER.unpack_from(packet)
    check((magic, k, u, v, identity) == (b"FG01", kind, src, dst, plan), "wrong context")
    body = packet[HEADER.size:]
    check(length == len(body), "body length")
    if k in (1, 2, 3):
        check(length == RECORD.size*count, "record count")
        entries = [Edge(*row) for row in RECORD.iter_unpack(body)]
        data = set(entries)
        check(entries == sorted(data) and all(e.valid() for e in data), "canonical edges")
    else:
        data = unpack(body)
    check(len(data) == count, "count")
    return data, ACK.pack(b"FA01", k, v, u, sha256(packet).digest())


def accept(packet, ack, kind, src, dst):
    check(ack == ACK.pack(b"FA01", kind, dst, src, sha256(packet).digest()), "missing receipt")


def timed(t, name, fn, *args):
    wall, cpu = perf_counter_ns(), process_time_ns()
    out = fn(*args)
    entry = t.setdefault(name, [0, 0])
    entry[0] += perf_counter_ns()-wall
    entry[1] += process_time_ns()-cpu
    return out


def channel(messages, kind, plan, times):
    bodies, restored = [], []
    for src, dst, data in messages:
        packet = timed(times, "encode", frame, kind, src, dst, plan, data)
        result, ack = timed(times, "receive", receive, packet, kind, src, dst, plan)
        timed(times, "ack", accept, packet, ack, kind, src, dst)
        check(result == data, "reconstructed")
        bodies.append(len(packet)-HEADER.size)
        restored.append(result)
    n = len(bodies)
    check(n == 7, "seven links")
    return restored, dict(payloads=bodies, body=sum(bodies), headers=n*HEADER.size,
                          receipts=n*ACK.size, total=sum(bodies)+n*(HEADER.size+ACK.size))


def upload(local, k, plan, times):
    if k == "support":
        shards = [timed(times, "project_support", support, item["A"]) for item in local]
    else:
        shards = [item[k] for item in local]
    received, stats = channel(((i, 0, shards[i]) for i in range(1, 8)), KINDS[k], plan, times)
    graph = timed(times, "union", shards[0].union, *received)
    length = lambda count: BIT_BYTES if k == "support" else count*RECORD.size
    stats.update(items=list(map(len, shards)), root_items=len(graph),
                 root_bytes=length(len(graph)), local_bytes=[length(len(s)) for s in shards])
    return graph, stats


def distribute(data, ordinal, plan, times):
    kind = 5+ordinal
    restored, stats = channel(((0, i, data) for i in range(1, 8)), kind, plan, times)
    return [bitmap(data)]+[bitmap(r) for r in restored], stats
