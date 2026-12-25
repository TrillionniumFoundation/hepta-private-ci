"""Fixed-point HIA extension. The only public inter-layer record consists of b(q)."""

from pathlib import Path
from native_src import Q, STRIDE, TOTAL, make

R = 1 << 26
HARMONIC = 1782
CURVE = HARMONIC + 16385
SHIFT = CURVE + 12 * 100 * 16
BOUND = SHIFT + 8193
BASE = BOUND + 8193
FACTOR = BASE + 1
FEEDBACK = BASE + 2
MODEL = FEEDBACK + 1
OUTPUT = TOTAL + 768


def floorclip(b, x, ceiling):
    return b.sel(b.ge(x, ceiling), ceiling, b.sel(b.ge(x, 0), x, 0))


def coordinate(b, x, n):
    v = floorclip(b, x, n * R - 1)
    return b.shr(v, 26), b.instr("bit.and", v, R - 1)


def poly(b, a, x):
    v = a[3]
    for p in reversed(a[:3]):
        v = b.add(p, b.rnd(b.mul(v, x), 26))
    return v


class Contract:
    layout = (MODEL, OUTPUT, HARMONIC)

    @staticmethod
    def read(b, layer, t, j):
        raw = b.load(b.y, b.sum(TOTAL + 384 * layer, b.mul(48, t), j))
        offset = b.sub(raw, b.load(b.m, BASE))
        return b.rnd(b.mul(offset, b.load(b.m, FACTOR)), 40)

    @staticmethod
    def send(b, layer, t, j, off, y):
        idx = floorclip(b, b.add(y, Q), 2 * Q - 1)
        raw = b.table(BOUND, idx, 10)
        b.save(b.sum(TOTAL + 384 * layer + off, b.mul(48, t), j), raw)

    @staticmethod
    def activate(b, u, base, t, j):
        row = b.sum(base, b.mul(t, STRIDE), j)
        a = b.load(b.y, row)
        c = b.load(b.y, b.add(row, 24))
        m = b.mul(b.rnd(b.add(a, c), 1), b.load(b.m, FEEDBACK))
        return Contract.speed_at(b, u, m)

    @staticmethod
    def speed_at(b, u, m):
        adj = floorclip(b, b.add(m, Q), 2 * Q - 1)
        delta = b.table(SHIFT, adj, 10)
        drive = b.sub(floorclip(b, b.add(b.rnd(u, 22), 4 * Q), 8 * Q), 4 * Q)
        x = b.sub(
            b.sub(round(0.121 * R), b.rnd(b.mul(drive, round(0.086 * R)), 22)), delta
        )
        i, p = coordinate(b, b.mul(adj, 96), 12)
        k, tau = coordinate(b, b.mul(x, 200), 100)
        origin = b.add(CURVE, b.mul(b.add(b.mul(100, i), k), 16))
        rows = []
        for ix in range(4):
            coeff = [b.load(b.m, b.add(origin, 4 * ix + jx)) for jx in range(4)]
            rows.append(poly(b, coeff, tau))
        excess = floorclip(b, poly(b, rows, p), R)
        return b.rnd(b.mul(excess, excess), 30)


def src():
    return make(Contract)


if __name__ == "__main__":
    Path("quote.hepta").write_text(src())
