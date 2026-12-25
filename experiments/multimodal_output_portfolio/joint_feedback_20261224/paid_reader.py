"""Pure deployment path. Only a compiled offer book, paid observations and the expiry clock."""
from array import array
from hashlib import sha256
import json
import os
from pathlib import Path
from struct import Struct
import sys
from time import monotonic

# day, observable history, voluntary stop, Q24 unspent cash, sixteen lot
# amounts, three numerical estimates, four batches of conditional word probabilities.
ROW = Struct("<IIB3xI16I3d172f")


def require(condition):
    if not condition:
        raise ValueError("stream contract")


def identity(fd):
    s = os.fstat(fd)
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns]


def advance(key, day, obs):
    if obs >= 128 or (day and obs >> 5 != day) or (obs & 30) == 0:
        raise ValueError("signal")
    return obs if day == 0 else key*32+(obs & 31)


class Book:
    def __init__(self, path, digest):
        b = path.read_bytes()
        require(sha256(b).hexdigest() == digest and len(b)%ROW.size == 0)
        self.path, self.digest = path, digest
        self.tables = [{} for _ in range(4)]
        self.raw = [b[k:k+ROW.size] for k in range(0, len(b), ROW.size)]
        require(0 < len(self.raw) <= 420)
        for i, (day, key, finish, cash, *_) in enumerate(ROW.iter_unpack(b)):
            require(day < 4 and key not in self.tables[day] and finish in (0, 1)
                    and cash <= 15*2**24 and (day != 3 or finish))
            if day:
                require(self.tables[day-1][key//32][0] == 0)
            self.tables[day][key] = finish, i


def request(book, fd, pos, expiry, eager=False, start=0, prefix=0, checkpoint=False):
    """Expiry is consumed only by the clock after the proposed decision."""
    key = prefix
    if eager:
        require(start == 0)
        b = os.pread(fd, 4, pos)
        require(len(b) == 4)
    for day in range(start, 4):
        if eager:
            obs = b[day]
        else:
            part = os.pread(fd, 1, pos+day)
            require(len(part) == 1)
            obs = part[0]
        key = advance(key, day, obs)
        done, index = book.tables[day][key]
        if done or expiry == day:
            return index, day
        if checkpoint:
            return dict(book=book.digest, input=identity(fd), offset=pos,
                        expiry=expiry, start=day+1, prefix=key, node=index)
    raise ValueError("no delivery")


def resume(book, fd, state):
    require(state["book"] == book.digest and state["input"] == identity(fd))
    start, key, pos = state["start"], state["prefix"], state["offset"]
    require(1 <= start <= state["expiry"] <= 3 and 0 <= pos < state["input"][2] and pos%4 == 0)
    require(book.tables[start-1].get(key) == (0, state["node"]))
    return request(book, fd, pos, state["expiry"], start=start, prefix=key)


def batch(book, fd, n, eager):
    begin = monotonic()
    count = [0]*4
    trace = array("H")
    for pos in range(0, 4*n, 4):
        for deadline in range(4):
            index, day = request(book, fd, pos, deadline, eager)
            trace.append(index)
            count[day] += 1
    # A trace of indices into a bound immutable book uniquely identifies
    # every delivered byte. Keep the large repeated payloads local.
    total = sum((k+1)*q for k, q in enumerate(count))
    return trace, dict(seconds=monotonic()-begin, delivered=count,
                       calls=4*n if eager else total, requested=16*n if eager else total)


def replay(book, path, n, expected, lazy_first):
    fd = os.open(path, os.O_RDONLY)
    try:
        ident = identity(fd)
        require(ident == expected and ident[2] == n*4)
        if lazy_first:
            x, lazy = batch(book, fd, n, False)
            y, eager = batch(book, fd, n, True)
        else:
            y, eager = batch(book, fd, n, True)
            x, lazy = batch(book, fd, n, False)
        require(x == y and lazy["delivered"] == eager["delivered"] and identity(fd) == ident)
        return x, lazy, eager
    finally:
        os.close(fd)


def restore(home, file):
    # The parent process keeps independently expected results and digests.
    rows = json.loads(file.read_bytes())
    for item in rows:
        state = item["saved"]
        b = Book(home/item["file"], state["book"])
        fd = os.open(home/item["data"], os.O_RDONLY)
        try:
            calls = []
            original = os.pread
            def audited(fd, n, offset):
                calls.append((n, offset))
                return original(fd, n, offset)
            os.pread = audited
            index, day = resume(b, fd, state)
            require(calls == [(1, state["offset"]+t) for t in range(state["start"], day+1)])
            print(day, len(calls), sha256(b.raw[index]).hexdigest())
        finally:
            os.pread = original
            os.close(fd)


if __name__ == "__main__":
    restore(Path(sys.argv[1]), Path(sys.argv[2]))
