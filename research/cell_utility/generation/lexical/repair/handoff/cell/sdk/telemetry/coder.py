"""Deterministic finite-frequency coding of seven mutually exclusive public event categories."""
SIZE = 7
HALF = 1 << 31
Q = HALF >> 1
TOP = 2*HALF-1
BASE = 16384


class Stream:
    def __init__(self, raw=None):
        self.decode = raw is not None
        self.raw = raw if self.decode else bytearray()
        self.position = 0
        self.lo, self.hi = 0, TOP
        self.deferred = self.tag = 0
        if self.decode:
            for _ in range(32):
                self.tag = 2*self.tag+self.read()

    def read(self):
        i, j = divmod(self.position, 8)
        self.position += 1
        return (self.raw[i] >> (7-j)) & 1 if i < len(self.raw) else 0

    def write(self, bit):
        i, j = divmod(self.position, 8)
        if j == 0:
            self.raw.append(0)
        self.raw[i] |= bit << (7-j)
        self.position += 1

    def emit(self, bit):
        self.write(bit)
        for _ in range(self.deferred):
            self.write(1-bit)
        self.deferred = 0

    def step(self, mass, label=None):
        span = self.hi-self.lo+1
        if self.decode:
            x = ((self.tag-self.lo+1)*BASE-1)//span
            label, before = 0, 0
            while x >= before+mass[label]:
                before += mass[label]
                label += 1
        else:
            before = sum(mass[:label])
        self.hi = self.lo+span*(before+mass[label])//BASE-1
        self.lo += span*before//BASE
        while True:
            if self.hi < HALF:
                shift = 0
            elif self.lo >= HALF:
                shift = HALF
            elif self.lo >= Q and self.hi < 3*Q:
                shift = Q
            else:
                break
            if self.decode:
                self.tag = 2*(self.tag-shift)+self.read()
            elif shift == Q:
                self.deferred += 1
            else:
                self.emit(int(shift == HALF))
            self.lo = 2*(self.lo-shift)
            self.hi = 2*(self.hi-shift)+1
        return label

    def finish(self):
        self.deferred += 1
        self.emit(int(self.lo >= Q))
        return bytes(self.raw)


def distribution(weights):
    """Positive integer frequencies, total exactly BASE. Largest remainder with stable ties."""
    denominator = sum(weights)
    parts = [divmod((BASE-SIZE)*w, denominator) for w in weights]
    values = [a+1 for a, _ in parts]
    missing = BASE-sum(values)
    for i in sorted(range(SIZE), key=lambda i: -parts[i][1])[:missing]:
        values[i] += 1
    return values


def fixed(labels):
    out = bytearray((len(labels)*3+7)//8)
    for i, value in enumerate(labels):
        j, k = divmod(i*3, 8)
        out[j] |= (value << k) & 255
        if k > 5:
            out[j+1] |= value >> (8-k)
    return bytes(out)


def unfixed(raw, n):
    return bytes((((raw[j] | (raw[j+1] << 8 if k > 5 else 0)) >> k) & 7)
                 for j, k in (divmod(i*3, 8) for i in range(n)))
