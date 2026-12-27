"""Integer interval code with a fixed, explicit alphabet and final reply."""
from struct import Struct

from prefix import ACTIONS
from stream_owner import require

ARMS = ("U", "T", "E", "S", "H", "X")
HEAD = Struct(">HHH")
SERIAL = Struct(">H")
ROUNDS = ("early", "late", "repeat")
PURPOSE = "permitted-local-full-inventory-v1"


def catalog(domain):
    return {f"inventory_{i}": x for i, x in enumerate(ACTIONS[domain]) if i}


def symbols(windows, m):
    tokens = []
    for groups in windows:
        for group in groups:
            require(1 <= len(group) <= 16 and all(1 <= k <= m for k in group), "methods")
            tokens.extend(k + (m if j else 0) for j, k in enumerate(group))
        tokens.append(0)
    return tuple(tokens)


def bare(xs, m):
    require(1 <= len(xs) < 65536 and xs[-1] == 0, "terminal")
    v, run, groups = 0, 0, 0
    for a in xs[:-1]:
        require(0 <= a <= 2*m, "alphabet")
        if a > m:
            require(0 < run < 16, "continuation")
            run += 1
        else:
            if a:
                groups += 1
                require(groups <= 64, "turns")
            else:
                groups = 0
            run = int(a > 0)
        v = v*(2*m+1)+a
    return v.to_bytes((((2*m+1)**(len(xs)-1)-1).bit_length()+7)//8, "big")


def unpack(data, n, m):
    v = int.from_bytes(data, "big")
    out = [0]*n
    for i in reversed(range(n-1)):
        v, out[i] = divmod(v, 2*m+1)
    require(v == 0 and bare(out, m) == data, "noncanonical proof")
    return tuple(out)


def counts(xs, m):
    row = [0]*(m+2)
    prev = 0
    for a in xs:
        if a:
            row[(a-1) % m] += 1
            row[m] += int(a > m and prev <= m)
        else:
            row[m+1] += 1
        prev = a
    return tuple(row)


def report(xs, m, seq, retry):
    return (SERIAL.pack(2*seq+int(retry)) + b"".join(SERIAL.pack(x) for x in counts(xs, m))
            + bare(xs, m))


def check_report(data, xs, m, seq, retry):
    """Reconstruct every position from the answer. Recount by searching group boundaries."""
    require(data[:2] == SERIAL.pack(2*seq+int(retry)), "ack order")
    k = 2*(3+m)
    answer = unpack(data[k:], len(xs), m)
    require(xs == answer, "wrong sequence")
    catalog_counts = [answer.count(i)+answer.count(i+m) for i in range(1, m+1)]
    groups = sum(0 < a <= m and b > m for a, b in zip(answer, answer[1:]))
    expected = [*catalog_counts, groups, answer.count(0)]
    require(data[2:k] == b"".join(SERIAL.pack(x) for x in expected), "response counts")


class Table:
    def __init__(self, m):
        self.m = m
        self.base = [32*m]+[31]*m+[1]*m
        self.global_counts = [0]*(2*m+1)
        self.rows = [[0]*(2*m+1) for _ in range(2*m+2)]

    def copy(self):
        other = Table(self.m)
        other.global_counts = self.global_counts[:]
        other.rows = [r[:] for r in self.rows]
        return other

    def mass(self, prev, run, groups, fixed):
        w = self.base[:]
        if not fixed:
            z = sum(w)
            w = [4*a+z*b for a, b in zip(w, self.global_counts)]
            z = sum(w)
            w = [4*a+z*b for a, b in zip(w, self.rows[prev])]
        if run in (0, 16):
            w[self.m+1:] = [0]*self.m
        if groups == 64:
            w[1:self.m+1] = [0]*self.m
        return w

    def learn(self, state, x):
        prev, run, groups = state
        self.global_counts[x] += 1
        self.rows[prev][x] += 1
        return (x, run+1 if x > self.m else int(x > 0),
                (groups+int(x <= self.m)) if x else 0)


def word(low, width, denominator):
    # Shortest byte fraction in the half-open integer interval, least numerator at that length.
    size = max(0, (denominator.bit_length()-width.bit_length()+7)//8)
    while size and ((low << (8*size-8))+denominator-1)//denominator*denominator < (
            (low+width) << (8*size-8)):
        size -= 1
    while True:
        v = ((low << (8*size))+denominator-1)//denominator
        if v*denominator < (low+width) << (8*size):
            return v.to_bytes(size, "big")
        size += 1


def encode(arm, table, xs):
    raw = bare(xs, table.m)
    if arm == "U":
        return raw, table
    t = table.copy()
    state = (-1, 0, 0)
    low, width, den = 0, 1, 1
    for x in xs[:-1]:
        weights = t.mass(*state, arm == "T")
        z = sum(weights)
        require(weights[x] > 0, "forbidden symbol")
        low = low*z+width*sum(weights[:x])
        width *= weights[x]
        den *= z
        state = t.learn(state, x)
    return word(low, width, den), t


def decode(arm, table, data, n):
    require(n > 0, "empty inventory")
    if arm == "U":
        return unpack(data, n, table.m), table
    t, out = table.copy(), []
    state = (-1, 0, 0)
    v, d = int.from_bytes(data, "big"), 1 << (8*len(data))
    for _ in range(n-1):
        w = t.mass(*state, arm == "T")
        v *= sum(w)
        for j, a in enumerate(w):
            if v < d*a:
                d *= a
                out.append(j)
                state = t.learn(state, j)
                break
            v -= d*a
        else:
            raise ValueError("outside interval")
    xs = (*out, 0)
    require(encode(arm, table, xs)[0] == data, "noncanonical code")
    return xs, t


class State:
    def __init__(self, domain, arm):
        require(arm in ARMS, "unknown mode")
        self.arm = arm
        self.m = len(catalog(domain))
        self.table = Table(self.m)
        self.n = self.updates = self.phase = 0
        self.retired = False

    def flag(self):
        if self.retired or self.arm in "UTE" or (self.arm == "S" and self.phase):
            return 3
        return self.n % 3 if self.arm == "X" else 0

    def request(self, xs):
        body, new = encode(self.arm, self.table, xs)
        return HEAD.pack(4*self.n+self.flag(), len(xs), len(body))+body, new

    def read(self, wire):
        require(len(wire) >= HEAD.size, "short request")
        index, n, length = HEAD.unpack_from(wire)
        require(index == 4*self.n+self.flag() and length+HEAD.size == len(wire), "cursor or consent")
        return decode(self.arm, self.table, wire[HEAD.size:], n)

    def commit(self, new):
        if self.flag() == 0:
            self.table = new
            self.updates += 1
        self.n += 1

    def advance(self):
        require(self.phase < 2 and (self.arm != "X" or self.phase == 0 or self.retired), "phase")
        self.phase += 1

    def retire(self):
        require(self.arm in "SHX" and not self.retired, "not learning")
        self.retired = True
        self.table = Table(self.m)
