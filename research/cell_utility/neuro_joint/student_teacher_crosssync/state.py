"""Bounded one-writer snapshot receiver, isolated local simulation only."""
from struct import Struct

PUSH, PULL, HAVE, GET, MAP, PART = (16, 32, 48, 64, 80, 96)
MODES = {"push": PUSH, "pull": PULL, "have": HAVE}
HEADER = Struct("<BHH")
CATALOG = Struct("<HHB")
REV = Struct("<H")
SAVED = Struct("<HH")
ZERO = (0, 0, 0)
ALL = (1, 1, 3)
WIDTH = 145


def check(ok):
    if not ok:
        raise ValueError("inconsistent snapshot")


def bit(mask, half):
    return (mask >> half) & 1


def request(tag, generation, query):
    return HEADER.pack(tag, generation, query)


class Receiver:
    def __init__(self, saved=None):
        self.generation = self.query = 0
        self.armed = False
        self.state = [ZERO]*3
        self.seen = set()
        self.cells = [None]*6
        self.tally = bytearray(2*WIDTH)
        if saved is not None:
            check(len(saved) == SAVED.size+3*CATALOG.size)
            self.generation, self.query = SAVED.unpack_from(saved)
            self.state = list(CATALOG.iter_unpack(saved[SAVED.size:]))

    def checkpoint(self):
        return (SAVED.pack(self.generation, self.query)
                + b"".join(CATALOG.pack(*item) for item in self.state))

    def open(self, generation, query):
        check(0 < generation <= 65535 and 0 < query <= 65535)
        check((generation, query) > (self.generation, self.query))
        if generation != self.generation:
            check(query == 1)
            self.__init__()
        self.generation, self.query = generation, query
        self.armed = True
        self.seen.clear()

    def present(self, s):
        return int(self.cells[2*s] is not None) + 2*int(self.cells[2*s+1] is not None)

    def missing(self, s):
        check(s in self.seen)
        return self.state[s][2] & ~self.present(s)

    def ready(self):
        return len(self.seen) == 3 and not any(self.missing(s) for s in range(3))

    def poll(self, mode, s):
        check(self.armed and s in range(3))
        frame = request(MODES[mode]+s, self.generation, self.query)
        if mode == "have":
            frame += CATALOG.pack(*self.state[s][:2], self.present(s))
        return frame

    def fetch(self, s, i):
        check(bit(self.missing(s), i))
        return (request(GET+2*s+i, self.generation, self.query)
                + REV.pack(self.state[s][i]))

    def code(self, k):
        return 2 if self.tally[WIDTH+k] else int(bool(self.tally[k]))

    def predict(self, ids):
        if not self.ready():
            return None
        for k in reversed(ids):
            value = self.code(k)
            if value:
                return value == 1
        return False

    def _adjust(self, body, delta):
        for j in range(0, 28, 7):
            mark = WIDTH*body[j+6]
            for k in body[j:j+6]:
                self.tally[k+mark] += delta

    def _catalog(self, s, data):
        if len(data) != 10:
            return "reject"
        new = CATALOG.unpack_from(data, 5)
        last = self.state[s]
        if s in self.seen:
            return "repeat" if last == new else "reject"
        if new[2] > 3 or not min(new[:2]):
            return "reject"
        for i in range(2):
            if new[i] < last[i] or (new[i] == last[i] and bit(new[2]^last[2], i)):
                return "reject"
        # Every obsolete row is cleared on receipt of the directory, without
        # waiting for replacement packets or the other two writers.
        for i in range(2):
            j = 2*s+i
            old = self.cells[j]
            if old is not None and (new[i] > last[i] or not bit(new[2], i)):
                self._adjust(old, -1)
                self.cells[j] = None
        self.state[s] = new
        self.seen.add(s)
        return "applied"

    def _install(self, s, i, data):
        if s not in self.seen or len(data) != 35:
            return "reject"
        if not bit(self.state[s][2], i) or REV.unpack_from(data, 5)[0] != self.state[s][i]:
            return "reject"
        j = 2*s+i
        body = data[7:]
        if self.cells[j] is not None:
            return "repeat" if self.cells[j] == body else "reject"
        for k in range(0, 28, 7):
            if (not min(body[k:k+6]) or max(body[k:k+6]) >= WIDTH or body[k+6] > 1):
                return "reject"
        self._adjust(body, 1)
        self.cells[j] = body
        return "applied"

    def receive(self, s, data):
        if s not in range(3) or len(data)<5 or not self.armed:
            return "reject"
        kind, generation, seq = HEADER.unpack_from(data)
        if (generation, seq) != (self.generation, self.query):
            return "late"
        if kind == MAP+s:
            return self._catalog(s, data)
        if kind in (PART+2*s, PART+2*s+1):
            return self._install(s, kind-PART-2*s, data)
        return "reject"
