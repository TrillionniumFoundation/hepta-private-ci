"""Prefix code for a phase and a ranked descriptor on one ordered link."""
from dataclasses import dataclass
from io import BytesIO

from ..direct_flight.simulator import check
from ..direct_flight_delta.codec import HEAD, ACK
from ..direct_flight_rank import rank

END = ACK.pack(65535)
PROFILES = ("full", "day", "alternating", "implicit")


@dataclass(frozen=True)
class Code:
    limit: int
    period: int
    width: int
    short: int

    @classmethod
    def make(cls, limit, profile):
        check(limit in (144, 576) and profile in PROFILES, "known session")
        period = (limit, limit//12, 2, 1)[PROFILES.index(profile)]
        if period == 576:
            return cls(limit, period, 2, 113*period)
        count = (65535-256*period)//(255*period)
        return cls(limit, period, 1, count*period)

    def header(self, seq, tag):
        check(1 <= seq <= self.limit and 0 <= tag < 256, "sequence and tag")
        x = tag*self.period+(seq-1) % self.period
        if x < self.short:
            return x.to_bytes(self.width, "big")
        return (x+255*self.short).to_bytes(self.width+1, "big")

    def tag(self, seq, read):
        check(1 <= seq <= self.limit, "sequence")
        n = self.width+int(self.short == 0)
        prefix = read(n)
        check(len(prefix) == n, "truncated prefix")
        x = int.from_bytes(prefix, "big")
        if self.short and x >= self.short:
            check(x < 65535, "terminal during data")
            suffix = read(1)
            check(len(suffix) == 1, "truncated extension")
            x = 256*x+suffix[0]-255*self.short
            n += 1
        tag, phase = divmod(x, self.period)
        check(tag < 256 and phase == (seq-1) % self.period, "reserved or unexpected phase")
        return tag, n

    def encode(self, seq, change):
        frame = rank.packet(seq, change)
        return self.header(seq, frame[2])+frame[3:]

    def receive(self, seq, read):
        tag, n = self.tag(seq, read)
        width = rank.TAGS[tag][1]
        body = read(width)
        value = rank.read(seq, HEAD.pack(seq, tag)+body)
        return value, n+width

    def decode(self, seq, raw):
        stream = BytesIO(raw)
        value, n = self.receive(seq, stream.read)
        check(n == len(raw), "surplus bytes")
        return value
