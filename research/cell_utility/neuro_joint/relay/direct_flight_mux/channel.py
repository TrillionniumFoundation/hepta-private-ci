"""One combined-acknowledgement lane with a negotiated phase field."""
from ..direct_flight_graph.wire import timed
from ..direct_flight_fused.channel import Combined, terminal
from ..direct_flight_delta.codec import HEAD
from ..direct_flight_rank import rank
from .code import Code, END


class Coded(Combined):
    def __init__(self, stream, local, remote, times, mode, limit=576):
        super().__init__(stream, local, remote, times, "rank", limit)
        self.code = Code.make(limit, mode)

    def offer(self, seq, data):
        try:
            self.path.require(not self.closed_data)
            message = timed(self.times, "encode_data", self.code.encode, seq, data)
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
            self.path.require(not self.closed_data and seq == self.next_receive)
            # Read the prefix outside the decoder timer, as for the fixed header.
            tag, n = self.code.tag(seq, self.read)
            body = self.read(rank.TAGS[tag][1])
            message = HEAD.pack(seq, tag)+body
            value = timed(self.times, "decode_data", rank.read, seq, message)
            if self.local:
                value ^= before
            was = self.path.confirmed
            self.path.accept(seq)
            self.stats["confirmed"] += self.path.confirmed-was
            self.stats["applied"] += 1
            self.next_receive += 1
            if self.local:
                self.down += n+len(body)
            else:
                self.up += n+len(body)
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
                self.send(END)
            else:
                path.require(self.read(len(END)) == END)
                # Reuse the verified predecessor's terminal transition internally.
                path.finish(terminal(path.limit))
                self.stats["confirmed"] += 1
            self.down += len(END)
            self.closed_data = True
        except (OSError, ValueError, EOFError):
            self.path.stopped = True
            raise
