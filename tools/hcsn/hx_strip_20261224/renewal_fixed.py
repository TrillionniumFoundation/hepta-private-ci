"""Emit a standalone, table-free, unsigned HIA price and transition kernel."""

from fractions import Fraction as F
from pathlib import Path
import sys

Q = 1 << 30
PACK = 1 << 32
REJECT = (1 << 63) - 1
MAXPOP = 8192


def scaled(x):
    return int(Q * x + F(1, 2))


B = F(1237, 3150)
K = F(185, 81)
J = 2 * (F(29, 81) - F(19, 63))
W = 3 * J / 5
U = (J + 6 * W) / 5
A = K / 4 - B - U
ALPHA, BETA, GAMMA, DELTA = [scaled(k / B) for k in (K / 4, A, U, W)]
CENTER = scaled(24 + F(33, 40))


class Code:
    def __init__(self):
        self.src = [
            "hia-asm.v1 hepta.hia.program.v6 hcsn_renewal",
            "exports(renewal_price,renewal_mean,renewal_fire)",
        ]

    def emit(self, t):
        self.src.append("  " + t)

    def block(self, label, *args):
        sig = ",".join(x + ":u64" for x in args)
        self.src.append("block " + label + "(" + sig + ")")
        self.constants = {}

    def begin(self, label, *args):
        sig = ",".join(x + ":u64" for x in args)
        self.src.append(f"fn {label}({sig}) -> (u64) effects(trap) entry(entry)")
        self.serial = 0
        self.block("entry", *args)

    def temp(self):
        self.serial += 1
        return "k" + str(self.serial)

    def arg(self, v):
        if type(v) is str:
            return v
        if v not in self.constants:
            k = self.temp()
            self.emit(f'{k}:u64 = const() {{"value":{v}}}')
            self.constants[v] = k
        return self.constants[v]

    def op(self, cmd, x, y, name=None):
        a, b = self.arg(x), self.arg(y)
        sym = name or self.temp()
        typ = "u64" if cmd.startswith("int.") else "bool"
        self.emit(f"{sym}:{typ} = {cmd}({a},{b})")
        return sym

    def add(self, a, b, name=None):
        return self.op("int.add.checked", a, b, name)

    def sub(self, a, b, name=None):
        return self.op("int.sub.checked", a, b, name)

    def mul(self, a, b, name=None):
        return self.op("int.mul.checked", a, b, name)

    def div(self, a, b, name=None):
        return self.op("int.div.checked", a, b, name)

    def shr(self, a, b, name=None):
        return self.op("int.shr.checked", a, b, name)

    def le(self, a, b):
        return self.op("compare.le", a, b)

    def rounded(self, a, b, name=None):
        if b & (b - 1):
            return self.div(self.add(a, b // 2), b, name)
        return self.shr(self.add(a, b // 2), b.bit_length() - 1, name)

    def times(self, a, b, name=None):
        return self.rounded(self.mul(a, b), Q, name)

    def split(self, p):
        k = self.shr(p, 32)
        return k, self.sub(p, self.mul(k, PACK))

    def guard(self, pairs, step):
        test = None
        for x, y in pairs:
            ok = self.le(x, y)
            test = ok if test is None else self.op("bool.and", test, ok)
        self.emit(f"branch {test} {step} invalid()")

    def pack(self, a, b):
        k = self.add(self.mul(a, PACK), b)
        self.emit(f"ret({k})")

    def end(self):
        self.block("invalid")
        self.emit(f"ret({self.arg(REJECT)})")
        self.src.append("end")

    def quote(self):
        self.begin("renewal_price", "b", "u")
        self.guard([("b", Q), ("u", 48 * Q)], "margin(b,u)")
        self.block("margin", "boundary", "drive")
        m = self.add("drive", self.rounded(self.mul("boundary", 7), 20), "effective")
        ok = self.le(m, CENTER)
        self.emit(f"branch {ok} active(effective) stopped(effective)")
        self.block("active", "lower")
        x = self.sub(CENTER, "lower")
        self.emit(f"jump exponential({x},{self.arg(1)})")
        self.block("stopped", "higher")
        x = self.sub("higher", CENTER)
        self.emit(f"jump exponential({x},{self.arg(0)})")
        self.block("exponential", "distance", "side")
        t = self.rounded("distance", 128, "small")
        z = Q
        for j in range(7, 0, -1):
            z = self.sub(Q, self.rounded(self.mul(t, z), j * Q), "poly" + str(j))
        for j in range(7):
            z = self.times(z, z, "square" + str(j))
        z2 = self.times(z, z, "pair")
        ok = self.le(1, "side")
        self.emit(f"branch {ok} equity(distance,{z},pair) immediate(pair)")
        self.block("immediate", "ex2")
        self.pack(27 * Q // 64, self.sub(Q, self.rounded(self.mul(3, "ex2"), 8)))
        self.block("equity", "x", "z", "zz")
        z3 = self.times("z", "zz", "cube")
        z4 = self.times("zz", "zz", "fourth")
        x2, x3, x4 = (self.times("x", v) for v in ("zz", z3, z4))
        f = self.rounded(self.add(self.mul(5, "zz"), self.mul(4, x2)), 8, "hit")
        put = self.add(z3, self.mul(3, x3), "put")
        positive = self.add(
            self.add(Q, self.times(BETA, z3)),
            self.add(self.times(GAMMA, z4), self.times(DELTA, x4)),
        )
        plus = self.add(self.mul(9, positive), self.mul(27, put))
        minus = self.mul(9, self.times(ALPHA, "z"))
        S = self.rounded(self.sub(plus, minus), 64, "charge")
        self.pack(S, f)
        self.end()

    def next_b(self, b, s, h):
        return self.rounded(
            self.add(self.add(self.mul(4, b), self.mul(16, s)), self.mul(3, h)), 16, "nextb"
        )

    def mean(self):
        self.begin("renewal_mean", "b", "a", "price")
        s, f = self.split("price")
        self.guard([("b", Q), ("a", Q), (s, 9 * Q // 16), (f, Q)], f"advance(b,a,{s},{f})")
        self.block("advance", "old", "ready", "pay", "prob")
        h = self.times("ready", "prob", "fired")
        a = self.rounded(self.sub(self.add(Q, "ready"), self.mul(2, h)), 2, "nexta")
        self.pack(self.next_b("old", "pay", h), a)
        self.end()

    def actual(self):
        self.begin("renewal_fire", "b", "r", "n", "price", "counts")
        s, f = self.split("price")
        h, l = self.split("counts")
        self.guard(
            [
                ("b", Q),
                ("r", "n"),
                (1, "n"),
                ("n", MAXPOP),
                (s, 9 * Q // 16),
                (f, Q),
                (h, "r"),
                (l, "n"),
            ],
            f"capacity(b,r,n,{s},{h},{l})",
        )
        self.block("capacity", "x", "active", "total", "fee", "hit", "release")
        self.guard(
            [("release", self.sub("total", "active"))], "advance(x,active,total,fee,hit,release)"
        )
        self.block("advance", "old", "ready", "group", "pay", "events", "free")
        r = self.add(self.sub("ready", "events"), "free", "nextcount")
        ratio = self.div(self.add(self.mul("events", Q), self.shr("group", 1)), "group", "fraction")
        self.pack(self.next_b("old", "pay", ratio), r)
        self.end()


def build():
    s = Code()
    s.quote()
    s.mean()
    s.actual()
    return "\n".join(s.src) + "\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
