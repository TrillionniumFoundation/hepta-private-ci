"""Fixed local schedule. One root and seven processes on preconnected streams."""
import json
from multiprocessing import get_context
import random
import socket
from time import perf_counter_ns

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_credit.replay import update
from ..direct_flight_delta import codec
from ..direct_flight_graph.wire import timed
from ..direct_flight_socket.protocol import Link, encode_short, decode_short, diff, install
from ..direct_flight_stream.state import merge
from . import rank

MODES = ("legacy", "ten", "rank")


def generate():
    rng = random.Random(43)
    initial = rng.getrandbits(384)
    seeds = [initial & sum(7 << (3*j) for j in range(i, 128, 8)) for i in range(8)]
    schedule = [[] for _ in range(8)]
    for seq in range(1, 577):
        if (seq-1) % 48 == 0:
            truth = [rng.randrange(8) for _ in range(128)]
        for i in range(8):
            facts = {}
            for _ in range(rng.choice((0, 1, 3, 9, 36))):
                k = rng.randrange(128)
                v = 8 | truth[k] if rng.randrange(3) == 0 else truth[k] & rng.randrange(8)
                if v:
                    facts[k] = v | facts.get(k, 0)
            schedule[i].append(facts)
    return seeds, schedule


def frame(mode, seq, value):
    if mode == "legacy":
        return encode_short(seq, value)
    return (codec if mode == "ten" else rank).packet(seq, value)


def parse(mode, seq, data, upstream):
    if mode == "legacy":
        return decode_short(seq, upstream, data)
    return (codec if mode == "ten" else rank).read(seq, data)


def size(mode, tag):
    if mode == "legacy":
        check(tag <= 128 or tag == 255, "legacy count")
        return 48 if tag == 255 else 2*tag
    if mode == "ten":
        check(tag < 38 or tag == 255, "ten count")
        return 48 if tag == 255 else (10*tag+7)//8
    return rank.TAGS[tag][1]


class Channel(Link):
    def __init__(self, stream, local, remote, times, mode):
        super().__init__(stream, local, remote, times)
        self.mode = mode
        self.next_receive = self.next_send = 1
        self.up, self.down = 0, 0

    def offer(self, seq, data):
        check(seq == self.next_send, "outgoing order")
        message = timed(self.times, "encode_data", frame, self.mode, seq, data)
        self.stats["proposed"] += 1
        self.send(message)
        ack = self.read(codec.ACK.size)
        check(ack == codec.ACK.pack(seq), "receipt")
        self.next_send += 1
        self.stats["confirmed"] += 1
        if self.local == 0:
            self.down += len(message)+len(ack)
        else:
            self.up += len(message)+len(ack)

    def accept(self, seq, before):
        header = self.read(codec.HEAD.size)
        number, tag = codec.HEAD.unpack(header)
        check(seq == number == self.next_receive, "expected sequence")
        message = header+self.read(size(self.mode, tag))
        value = timed(self.times, "decode_data", parse, self.mode, seq, message, self.local == 0)
        if self.local:
            if self.mode == "legacy":
                value = int.from_bytes(install(before.to_bytes(48, "little"), value), "little")
            else:
                value ^= before
        self.stats["applied"] += 1
        self.next_receive += 1
        ack = codec.ACK.pack(seq)
        self.send(ack)
        if self.local:
            self.down += len(message)+len(ack)
        else:
            self.up += len(message)+len(ack)
        return value


def node(cell, seed, schedule, links, context, mode, reverse, operation):
    start = tick()
    clocks = {}
    channels = {i: Channel(sock, cell, i, clocks, mode) for i, sock in links.items()}
    peers = range(7, 0, -1) if reverse else range(1, 8)
    if cell:
        ch = channels[0]
        ch.consume(5, context)
        ch.publish(1, context, seed.to_bytes(48, "little"))
        initial = int.from_bytes(ch.consume(2, context), "little")
    else:
        initial = seed
        for i in peers:
            channels[i].publish(5, context)
        for i in peers:
            initial |= int.from_bytes(channels[i].consume(1, context), "little")
        for i in peers:
            channels[i].publish(2, context, initial.to_bytes(48, "little"))
    setup = elapsed(start)
    states, waits = [initial], []
    base = initial
    begin = tick()
    for seq, facts in enumerate(schedule, 1):
        since = perf_counter_ns()
        if (seq-1) % 48 == 0:
            seen = {}
        local, dirty = update(base, facts), {}
        for k, v in facts.items():
            value = seen.get(k, 0) | v
            if value != seen.get(k):
                dirty[k] = value
                seen[k] = value
        if cell:
            ch.offer(seq, dirty if mode == "legacy" else local ^ base)
            new = ch.accept(seq, base if mode == "legacy" else local)
        else:
            incoming = [None]*8
            for i in peers:
                incoming[i] = channels[i].accept(seq, None)
            if mode == "legacy":
                incoming[0] = dirty
                new = update(base, merge(incoming))
                reply = diff(base.to_bytes(48, "little"), new.to_bytes(48, "little"))
                for i in peers:
                    channels[i].offer(seq, reply)
            else:
                incoming[0] = local ^ base
                new, _, *changes = timed(clocks, "reducer", operation, base, tuple(incoming))
                for i in peers:
                    channels[i].offer(seq, changes[i])
        base = new
        states.append(base)
        waits.append(perf_counter_ns()-since)
    data = elapsed(begin)
    if cell:
        ch.consume(6, context)
    else:
        for i in peers:
            channels[i].publish(6, context)
    for ch in channels.values():
        ch.stream.close()
        check(ch.next_receive == ch.next_send == 577, "complete sequence")
        check(ch.stats["confirmed"] == ch.stats["proposed"] and
              ch.up+ch.down+440 == ch.stats["sent"]+ch.stats["received"], "ledger")
    total = elapsed(start)
    stats = {i: [ch.up, ch.down, ch.stats["sent"], ch.stats["received"], ch.stats["confirmed"],
                 ch.stats["applied"]] for i, ch in channels.items()}
    return dict(states=digest(states), links=stats, setup=setup, data=data,
                complete=total, waits=waits, clocks=clocks)


def peer(i, seed, schedule, pairs, tx, tag, mode, reverse):
    for j, (a, b) in enumerate(pairs, 1):
        a.close()
        if j != i:
            b.close()
    report = node(i, seed, schedule, {0: pairs[i-1][1]}, tag, mode, reverse, None)
    tx.send_bytes(encode(report))
    tx.close()


def launch(seeds, schedule, mode, reverse, operation):
    t = tick()
    ctx = get_context("fork")
    trial = bytes.fromhex(digest(["synthetic-rank-v1", mode, "twelve-days"]))
    pairs = [socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM) for _ in range(7)]
    created = elapsed(t)
    procs, rx = [], []
    try:
        for i in range(1, 8):
            a, b = ctx.Pipe(duplex=False)
            proc = ctx.Process(target=peer, args=(i, seeds[i], schedule[i], pairs, b, trial, mode, reverse))
            proc.start()
            b.close()
            procs.append(proc)
            rx.append(a)
        for _, b in pairs:
            b.close()
        forked = elapsed(t)
        links = {i: a for i, (a, _) in enumerate(pairs, 1)}
        root = node(0, seeds[0], schedule[0], links, trial, mode, reverse, operation)
        closed = elapsed(t)
        lengths, reports = [], [root]
        for channel in rx:
            check(channel.poll(60), "local measurement")
            data = channel.recv_bytes()
            lengths.append(len(data))
            item = json.loads(data)
            item["links"] = {int(k): v for k, v in item["links"].items()}
            reports.append(item)
        for proc in procs:
            proc.join(60)
            check(proc.exitcode == 0, "peer")
        finished = elapsed(t)
    finally:
        for p in procs:
            if p.is_alive():
                p.terminate()
                p.join()
        for pair in pairs:
            for ch in pair:
                ch.close()
        for ch in rx:
            ch.close()
    return reports, dict(socketpairs=created, forked=forked, closed=closed,
                         through_reporting=finished, measurement_lengths=lengths)
