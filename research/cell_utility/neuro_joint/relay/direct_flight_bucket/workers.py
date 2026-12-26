"""Eight local processes replay known 144-step input deltas without sharing labels."""
from multiprocessing import get_context
import json
import socket
from time import perf_counter_ns

from ..direct_flight.run import tick, elapsed
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_graph.wire import timed
from ..direct_flight_fused.channel import Combined
from ..direct_flight_mux.channel import Coded
from .bucket import CODES, ORDERED


class Stream(Coded):
    def __init__(self, sock, cell, remote, clocks, mode):
        check(mode in ORDERED, "no phase alias")
        Combined.__init__(self, sock, cell, remote, clocks, "rank", 144)
        self.code = CODES[mode]

    def read_part(self, n):
        return timed(self.times, "read_part", self.read, n)

    def accept(self, seq, before):
        try:
            self.path.require(not self.closed_data and seq == self.next_receive)
            mask, size = timed(self.times, "decode_inclusive", self.code.receive, seq, self.read_part)
            if self.local:
                mask ^= before
            was = self.path.confirmed
            self.path.accept(seq)
            self.stats["confirmed"] += self.path.confirmed-was
            self.stats["applied"] += 1
            self.next_receive += 1
            if self.local:
                self.down += size
            else:
                self.up += size
            return mask
        except (OSError, ValueError, EOFError):
            self.path.stopped = True
            raise


def node(cell, seed, schedule, links, context, mode, reverse, operation):
    start = tick()
    clocks = {}
    channels = {i: Stream(sock, cell, i, clocks, mode) for i, sock in links.items()}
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
    for seq, delta in enumerate(schedule, 1):
        since = perf_counter_ns()
        local = base ^ delta
        if cell:
            ch.offer(seq, local ^ base)
            new = ch.accept(seq, local)
        else:
            incoming = [local ^ base]+[None]*7
            for i in peers:
                incoming[i] = channels[i].accept(seq, None)
            new, _, *changes = timed(clocks, "reducer", operation, base, tuple(incoming))
            for i in peers:
                channels[i].offer(seq, changes[i])
        if seq == 144:
            if cell:
                ch.finish()
            else:
                for i in peers:
                    channels[i].finish()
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
        check(ch.path.summary() == [144, 144, 144, 0, 0] and ch.closed_data, "final receipt")
        ch.stream.close()
        check(ch.next_receive == ch.next_send == 145, "complete sequence")
        check(ch.stats["confirmed"] == ch.stats["proposed"] and
              ch.up+ch.down+440 == ch.stats["sent"]+ch.stats["received"], "ledger")
    total = elapsed(start)
    clocks["decode_data"] = [x-y for x, y in zip(clocks["decode_inclusive"], clocks["read_part"], strict=True)]
    check(min(clocks["decode_data"]) >= 0, "nested clocks")
    stats = {i: [ch.up, ch.down, ch.stats["sent"], ch.stats["received"], ch.stats["confirmed"],
                 ch.stats["applied"]] for i, ch in channels.items()}
    return dict(states=digest(states), links=stats, setup=setup, data=data,
                confirmed={i: ch.path.summary() for i, ch in channels.items()},
                complete=total, waits=waits, clocks=clocks)


def peer(i, seed, schedule, pairs, tx, tag, mode, reverse):
    for j, (a, b) in enumerate(pairs, 1):
        a.close()
        if j != i:
            b.close()
    report = node(i, seed, schedule, {0: pairs[i-1][1]}, tag, mode, reverse, None)
    tx.send_bytes(encode(report))
    tx.close()


def launch(seeds, schedule, mode, reverse, operation, roster):
    t = tick()
    ctx = get_context("fork")
    trial = bytes.fromhex(digest(["bucket-full-v1", mode, 144, roster, "old-order", 0]))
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
