"""Only on dedicated streams with a known final sequence."""
from dataclasses import dataclass

from ..direct_flight.simulator import check
from ..direct_flight_delta.codec import ACK, HEAD
from ..direct_flight_graph.wire import timed
from ..direct_flight_rank.workers import Channel, frame, parse, size, install


@dataclass
class Ledger:
    root: bool
    limit: int = 576
    proposed: int = 0
    applied: int = 0
    confirmed: int = 0
    stopped: bool = False

    @property
    def pending(self):
        return self.proposed-self.confirmed

    def require(self, ok):
        if self.stopped or not ok:
            self.stopped = True
            raise ValueError("inactive or unexpected sequence")

    def propose(self, seq):
        self.require(1 <= seq <= self.limit and seq == self.proposed+1 and
                     not self.pending and self.applied == seq-int(not self.root))
        self.proposed += 1

    def accept(self, seq):
        self.require(1 <= seq <= self.limit and seq == self.applied+1 and
                     self.proposed == seq-int(self.root))
        self.applied += 1
        self.confirmed = self.proposed

    def finish(self, echo):
        self.require(self.root and self.applied == self.proposed == self.limit and
                     self.pending == 1 and echo == terminal(self.limit))
        self.confirmed = self.proposed

    def summary(self):
        return [self.proposed, self.applied, self.confirmed, self.pending, int(self.stopped)]


def terminal(n):
    check(1 <= n <= 576, "final sequence")
    return ACK.pack(n | 32768)


class Combined(Channel):
    def __init__(self, stream, local, remote, times, mode, limit=576):
        super().__init__(stream, local, remote, times, mode)
        self.path = Ledger(local == 0, limit)
        self.closed_data = False

    def offer(self, seq, data):
        try:
            self.path.require(not self.closed_data)
            message = timed(self.times, "encode_data", frame, self.mode, seq, data)
            self.path.propose(seq)
            self.stats["proposed"] += 1
            self.send(message)
            self.next_send += 1
            if self.local:
                self.up += len(message)
            else:
                self.down += len(message)
        except (OSError, ValueError, EOFError):
            self.path.stopped = True
            raise

    def accept(self, seq, before):
        try:
            self.path.require(not self.closed_data)
            header = self.read(HEAD.size)
            number, tag = HEAD.unpack(header)
            self.path.require(seq == number == self.next_receive)
            message = header+self.read(size(self.mode, tag))
            value = timed(self.times, "decode_data", parse, self.mode, seq, message, self.local == 0)
            if self.local:
                if self.mode == "legacy":
                    value = int.from_bytes(install(before.to_bytes(48, "little"), value), "little")
                else:
                    value ^= before
            was = self.path.confirmed
            self.path.accept(seq)
            self.stats["confirmed"] += self.path.confirmed-was
            self.stats["applied"] += 1
            self.next_receive += 1
            if self.local:
                self.down += len(message)
            else:
                self.up += len(message)
            return value
        except (OSError, ValueError, EOFError):
            self.path.stopped = True
            raise

    def finish(self):
        try:
            path = self.path
            path.require(not self.closed_data)
            if self.local:
                path.require(path.applied == path.limit and path.confirmed == path.limit)
                self.send(terminal(path.limit))
            else:
                path.finish(self.read(ACK.size))
                self.stats["confirmed"] += 1
            self.down += ACK.size
            self.closed_data = True
        except (OSError, ValueError, EOFError):
            self.path.stopped = True
            raise
