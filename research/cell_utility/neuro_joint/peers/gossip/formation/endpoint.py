"""Separate interpreter for a client or the packet-only topology coordinator."""
import os
from pathlib import Path
import sys

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from neuro_joint.peers.gossip.formation.choose import (
    BOUNDARY, NONE, SERVICE, STOP, assignment, choose, fires, pack,
)
from neuro_joint.peers.gossip.peer import END, Learner
from neuro_joint.peers.partial.deadlines import Clock, Pipe
from neuro_joint.peers.runtime.worker import F64, HOST, K, N, check, floats, read, send


def receive(channel, kind, key, source, destination, t):
    op, run, src, dst, tick, body = read(channel)
    check((op, run, src, dst, tick) == (kind, key, source, destination, t), "receipt")
    return body


def coordinate(run, channels):
    check(set(channels) == set(range(N)), "missing slots")
    summaries = [receive(channels[i][0], b"C", run, i, SERVICE, BOUNDARY) for i in range(N)]
    ring, _ = choose(summaries)
    for i in range(N):
        send(channels[i][1], b"R", run, SERVICE, i, BOUNDARY, assignment(ring, i))


class Client(Learner):
    def __init__(self, me, run, policy, channels):
        self.selector = channels.pop(SERVICE, None)
        check((self.selector is not None) == (policy == "learned"), "selector role")
        super().__init__(me, run, "self" if policy == "self" else "dense", False, channels)
        self.policy = policy
        self.peers = ()

    def exchange(self, current):
        if self.t < BOUNDARY:
            return current
        if self.t == BOUNDARY:
            self.tracker = self.prior = current
            self.trust.fill(0)
            if self.policy == "learned":
                source, sink = self.selector
                send(sink, b"C", self.run, self.me, SERVICE, self.t, pack(self.local))
                chosen = receive(source, b"R", self.run, SERVICE, self.me, self.t)
                if chosen == NONE:
                    self.mode = "self"
                else:
                    check(len(chosen) == 2 and chosen[0] < chosen[1] < N and
                          self.me not in chosen, "neighbors")
                    self.peers = tuple(chosen)
            elif self.policy == "original":
                self.peers = tuple(assignment(tuple(range(N)), self.me))
            elif self.policy == "periodic":
                self.peers = tuple(sorted(self.endpoints))
            else:
                check(self.policy == "self", "unknown policy")
        if self.mode == "self":
            return current
        outgoing = self.tracker + (current - self.prior)
        self.prior = current
        if not fires(self.t, self.policy == "periodic"):
            return outgoing
        total = outgoing.copy()
        for j in self.peers:
            send(self.endpoints[j][1], b"G", self.run, self.me, j, self.t, floats(outgoing))
            self.sent[j] += 1
        for j in self.peers:
            raw = receive(self.endpoints[j][0], b"G", self.run, j, self.me, self.t)
            row = np.frombuffer(raw, dtype=F64)
            check(row.shape == (K,) and np.isfinite(row).all() and abs(row.sum() - 1.) < 1e-10,
                  "tracker packet")
            total += row
            self.got[j] += 1
        return total / (len(self.peers) + 1)


def serve(index, token, policy, *spec):
    me, run = int(index), bytes.fromhex(token)
    clock = Clock()
    channels, opened = {}, []
    for entry in spec:
        other, r, w = map(int, entry.split(","))
        incoming, outgoing = os.fdopen(r, "rb", 0), os.fdopen(w, "wb", 0)
        opened.extend((incoming, outgoing))
        channels[other] = Pipe(incoming, clock), Pipe(outgoing, clock)
    if me == SERVICE:
        clock.arm(60)
        coordinate(run, channels)
    else:
        agent = Client(me, run, policy, channels)
        inp, out = Pipe(sys.stdin.buffer, clock), Pipe(sys.stdout.buffer, clock)
        for t in range(STOP):
            clock.arm(30)
            batch = receive(inp, b"X", run, HOST, me, t)
            send(out, b"P", run, me, HOST, t, agent.predict(batch))
            agent.settle(receive(inp, b"Y", run, HOST, me, t))
        counters = END.pack(*agent.sent, *agent.got, agent.audit.digest())
        send(out, b"F", run, me, HOST, STOP, counters)
    for f in opened:
        f.close()


if __name__ == "__main__":
    serve(*sys.argv[1:])
