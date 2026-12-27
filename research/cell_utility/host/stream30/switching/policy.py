"""Read only the current entry. Update only on the host's confirmed callback."""


class Gate:
    def __init__(self, mode):
        if mode not in ("K", "A", "P"):
            raise ValueError("unknown gate")
        self.mode = mode
        self.clear()

    def clear(self):
        self.basis = {}
        self.recent = {}
        self.last = None
        self.shift = 0
        self.halt = False
        self.agree = False

    def read(self, entry, prior):
        if entry not in self.basis:
            return None
        allowed = self.agree if self.mode == "A" else self.last is not None and not self.halt
        if allowed:
            return (self.basis[entry]+self.shift) % 6
        return None if self.mode == "P" else self.recent[entry]

    def confirmed(self, entry, method, prior):
        if entry in self.basis:
            offset = (method-self.basis[entry]) % 6
            self.agree = self.last is not None and self.last != entry and self.shift == offset
            self.halt |= self.last is not None and self.shift != offset
            self.last, self.shift = entry, offset
        else:
            self.basis[entry] = method
        self.recent[entry] = method


def forecast(mode, entry, history):
    """An independent prefix oracle for audits after the actual decisions."""
    starts, latest, offsets = {}, {}, []
    for key, method in history:
        if key in starts:
            offsets.append((key, (method-starts[key]) % 6))
        else:
            starts[key] = method
        latest[key] = method
    if mode not in ("R", "Q", "K", "A", "P", "Z"):
        raise ValueError("unknown rule")
    if mode == "Z" or entry not in latest:
        return None
    if mode == "R":
        return latest[entry]
    if mode == "Q":
        return (starts[entry]+(offsets[-1][1] if offsets else 0)) % 6
    if mode == "A":
        pair = offsets[-2:]
        if len({e for e, _ in pair}) == 2 and pair[0][1] == pair[1][1]:
            return (starts[entry]+pair[0][1]) % 6
    elif len({x for _, x in offsets}) == 1:
        return (starts[entry]+offsets[0][1]) % 6
    return None if mode == "P" else latest[entry]
