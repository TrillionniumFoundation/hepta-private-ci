"""Column-wise causal updates and byte counts for all upload subsets."""
from ..direct_flight.simulator import check

COLS = 256
FULL = 255
LOCAL = 256
SHARED = (1 << COLS)-1
EVERY = (1 << (COLS+1))-1
MEMBER = tuple(sum(1 << s for s in range(COLS) if s & (1 << cell)) for cell in range(8))


def indices(mask):
    while mask:
        first = mask & -mask
        yield first.bit_length()-1
        mask ^= first


def selected(decisions, column):
    return 1 ^ ((decisions >> column) & 1)


class Paths:
    def __init__(self, raw):
        bits = int.from_bytes(raw, "little")
        self.shared = [SHARED if (bits >> p) & 1 else 0 for p in range(384)]
        self.private = [bits]*8
        self.uplink = [0]*COLS
        self.downlink = [0]*COLS
        self.peak = 0
        self.start_day()

    def start_day(self):
        self.known = [{} for _ in range(8)]

    def freeze(self, batch):
        return [self.shared[slot] | (((self.private[i] >> slot) & 1) << LOCAL)
                for i, slot in enumerate(batch)]

    def table(self, column):
        value = sum(((m >> column) & 1) << j for j, m in enumerate(self.shared))
        return value.to_bytes(48, "little")

    def ingest(self, cell, recipients, facts):
        cols = recipients & MEMBER[cell]
        local = recipients & (1 << LOCAL)
        for i, value in facts.items():
            base = i*3
            if local:
                if value & 8:
                    self.private[cell] &= ~(7 << base)
                self.private[cell] |= (value & 7) << base
            if not cols:
                continue
            if cell:
                words = self.known[cell].setdefault(i, [0]*4)
                changed = 0
                for flag in range(4):
                    if value & (1 << flag):
                        changed |= cols & ~words[flag]
                        words[flag] |= cols
                for s in indices(changed):
                    self.uplink[s] += 2
            for profile in range(3):
                if value & (1 << profile):
                    self.shared[base+profile] |= cols
                elif value & 8:
                    self.shared[base+profile] &= ~cols

    def finish_round(self, reports, reverse):
        old = self.shared.copy()
        for cell, recipients, facts in reversed(reports) if reverse else reports:
            self.ingest(cell, recipients, facts)
        counts = {}
        for slot in range(0, 384, 3):
            changed = 0
            for i in range(slot, slot+3):
                changed |= old[i] ^ self.shared[i]
            for s in indices(changed):
                counts[s] = counts.get(s, 0)+1
        for s, n in counts.items():
            self.downlink[s] += min(2*n, 48)*7
        self.peak = max(self.peak, sum(map(len, self.known)))
        check(self.uplink[0] == self.downlink[0] == 0, "frozen path")

    def wire(self):
        values = []
        for s in range(COLS):
            online = 576*5*(7+(s >> 1).bit_count()) if s else 0
            values.append(3080+online+self.uplink[s]+self.downlink[s])
        return values+[3080]
