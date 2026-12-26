"""One root worker and seven peers on precreated local streams."""
from multiprocessing import get_context
import json
import socket
import time

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import Request, check, digest, fingerprint, usable
from ..direct_flight_graph.wire import timed
from ..direct_flight_stream.online import invoke
from ..direct_flight_stream.state import DAYS, INITIAL, choose, encode, keys, observe, schedule, transition
from ..direct_flight_stream.wire import context
from .protocol import Link, diff, sparse


def warm(tool, train, cell, code, clocks):
    items = []
    union = {}
    for j in range(cell, len(train), 8):
        a, b = train[j]
        for u, v in ((a, b), (b, a)):
            q = Request(u, v, INITIAL, 0)
            found, cost = invoke(tool, q, 1, clocks)
            report = timed(clocks, "observe", observe, code, q, 1, found)
            for i, bits in report.items():
                union[i] = union.get(i, 0) | bits
            items.append((j, [u, v, len(found), cost, report]))
    return encode(union), items


def local(tool, q, table, code, clocks):
    arm = timed(clocks, "choose", choose, table, code, q)
    found, cost = invoke(tool, q, arm, clocks)
    valid = timed(clocks, "filter", usable, q, arm, found)
    facts = timed(clocks, "observe", observe, code, q, arm, found)
    return [arm, digest(valid), len(found), cost], facts


def node(cell, world, links, trial, expected, mode, reverse):
    start = tick()
    times, initial_times = {}, {}
    peers = {i: Link(s, cell, i, times) for i, s in links.items()}
    tool = world.fresh()
    code = keys(world.held)
    check(fingerprint(tool) == expected, "fresh state")
    startup = elapsed(start)
    ordinal = list(range(1, 8))
    if reverse:
        ordinal.reverse()
    if cell:
        peers[0].consume(5, trial)
    else:
        for i in ordinal:
            peers[i].publish(5, trial)
    ready = elapsed(start)
    bitmap, initial = warm(tool, world.train, cell, code, initial_times)
    if cell:
        peers[0].publish(1, trial, bitmap)
        table = peers[0].consume(2, trial)
    else:
        bits = int.from_bytes(bitmap, "little")
        for i in ordinal:
            bits |= int.from_bytes(peers[i].consume(1, trial), "little")
        table = bits.to_bytes(48, "little")
        for i in ordinal:
            peers[i].publish(2, trial, table)
    initialized = elapsed(start)
    initial_state = table
    steps, rounds, maximum = [], [], 0
    for j, day in enumerate(DAYS):
        tasks = schedule(world.held, day)[cell::8]
        seen = {}
        for block, q in enumerate(tasks):
            since = time.perf_counter_ns()
            n = 0 if mode == "original" else 48*j+block+1
            tag = context(trial.hex(), day, "round", block) if not n else trial
            choice, facts = local(tool, q, table, code, times)
            if cell:
                if mode == "delta":
                    seen, body = timed(times, "suppress", sparse, seen, facts)
                    maximum = max(maximum, len(seen))
                else:
                    body = facts
                peers[0].publish(3, tag, body, n)
                table = peers[0].consume(4, tag, n, table)
            else:
                reports = [facts]+[peers[i].consume(3, tag, n) for i in ordinal]
                updated, seen, _, _ = timed(times, "merge", transition, table, seen,
                                             reports[1:]+[facts] if reverse else reports)
                maximum = max(maximum, len(seen))
                body = timed(times, "diff", diff, table, updated) if mode == "delta" else updated
                for i in ordinal:
                    peers[i].publish(4, tag, body, n)
                table = updated
            steps.append((choice, facts, table))
            rounds.append(time.perf_counter_ns()-since)
    served = elapsed(start)
    check(fingerprint(tool) == expected, "instance unchanged")
    if cell:
        peers[0].consume(6, trial)
    else:
        for i in ordinal:
            peers[i].publish(6, trial)
    complete = elapsed(start)
    for link in peers.values():
        link.stream.close()
    return dict(initial=initial, initial_state=initial_state, steps=steps, max_evidence=maximum,
                links={i: link.stats for i, link in peers.items()},
                times=dict(startup=startup, ready=ready, initialized=initialized, served=served,
                           complete=complete, phases=times, initial_phases=initial_times, rounds=rounds))


def peer(cell, world, pairs, tx, *args):
    for i, (a, b) in enumerate(pairs, 1):
        a.close()
        if i != cell:
            b.close()
    result = node(cell, world, {0: pairs[cell-1][1]}, *args)
    # The separate local test channel opens for measurements only after protocol close.
    tx.send_bytes(json.dumps(result, default=bytes.hex, separators=(",", ":")).encode())
    tx.close()


def launch(world, trial, expected, mode, reverse):
    start = tick()
    ctx = get_context("fork")
    pairs = [socket.socketpair(socket.AF_UNIX, socket.SOCK_STREAM) for _ in range(7)]
    created = elapsed(start)
    procs, receivers = [], []
    args = trial, expected, mode, reverse
    try:
        for cell in range(1, 8):
            rx, tx = ctx.Pipe(duplex=False)
            proc = ctx.Process(target=peer, args=(cell, world, pairs, tx, *args))
            proc.start()
            tx.close()
            procs.append(proc)
            receivers.append(rx)
        for _, sock in pairs:
            sock.close()
        forked = elapsed(start)
        root = node(0, world, {i: pair[0] for i, pair in enumerate(pairs, 1)}, *args)
        closed = elapsed(start)
        records, lengths = [root], []
        for child in receivers:
            check(child.poll(60), "instrumentation timeout")
            payload = child.recv_bytes()
            lengths.append(len(payload))
            def restore(values):
                return {int(k) if k.isdigit() else k: v for k, v in values.items()}
            result = json.loads(payload, object_hook=restore)
            result["initial_state"] = bytes.fromhex(result["initial_state"])
            result["steps"] = [(v, x, bytes.fromhex(b)) for v, x, b in result["steps"]]
            records.append(result)
        for proc in procs:
            proc.join(60)
            check(proc.exitcode == 0, "peer exit")
        finished = elapsed(start)
    finally:
        for proc in procs:
            if proc.is_alive():
                proc.terminate()
                proc.join()
        for pair in pairs:
            for sock in pair:
                sock.close()
        for child in receivers:
            child.close()
    return records, dict(socketpairs=created, forked=forked, closed=closed,
                         through_measurement=finished, telemetry_payloads=lengths)
