"""Generate the checked HIA v9 program for a complete, fixed-shape HAR forward pass."""

from pathlib import Path

Q = 1 << 22
VW, HW = 1782, 1782 + 6 * 8192 + 1
MODEL = HW + 16384 + 1
STRIDE = 72
SECOND = 9 * STRIDE
HEAD = 2 * SECOND
TOTAL = HEAD + 6


class Block:
    def __init__(self, lines, name, *params):
        self.lines = lines
        self.name = name
        self.idx = 0
        self.x, self.m, self.y = name + "_x", name + "_m", name + "_y"
        self.args = [name + "_" + p for p in params]
        self.const = {}
        signature = f"{self.x}:readbuf,{self.m}:readbuf,{self.y}:mutbuf" + "".join(
            "," + v + ":i64" for v in self.args
        )
        self.lines.append(f"block {name}({signature})")

    def emit(self, op, typ="i64"):
        v = self.name + "_v" + str(self.idx)
        self.idx += 1
        self.lines.append(f"  {v}:{typ} = {op}")
        return v

    def c(self, v, typ="i64"):
        if isinstance(v, str):
            return v
        if (v, typ) not in self.const:
            self.const[v, typ] = self.emit(f'const() {{"value":{v}}}', typ)
        return self.const[v, typ]

    def instr(self, name, *args, typ="i64"):
        return self.emit(name + "(" + ",".join(self.c(a) for a in args) + ")", typ)

    def add(self, a, b):
        return self.instr("int.add.checked", a, b)

    def sum(self, *a):
        v = a[0]
        for arg in a[1:]:
            v = self.add(v, arg)
        return v

    def sub(self, a, b):
        return self.instr("int.sub.checked", a, b)

    def mul(self, a, b):
        return self.instr("int.mul.checked", a, b)

    def shr(self, a, n):
        return self.instr("int.shr.checked", a, n)

    def rnd(self, a, n):
        return self.shr(self.add(a, 1 << (n - 1)), n)

    def ge(self, x, y):
        return self.instr("compare.ge", x, y, typ="bool")

    def sel(self, b, x, y):
        return self.instr("select", b, x, y)

    def cast(self, v, typ):
        return self.emit("int.cast(" + v + ') {"mode":"wrap"}', typ)

    def addr(self, pos):
        return self.cast(self.mul(pos, 8), "usize")

    def load(self, buf, pos):
        return self.cast(
            self.instr("buffer.load.u64.le", buf, self.addr(pos), typ="u64"), "i64"
        )

    def save(self, pos, value):
        loc = self.addr(pos)
        raw = self.cast(value, "u64")
        self.lines.append(f"  _ = buffer.store.u64.le({self.y},{loc},{raw})")

    def dest(self, block, *args):
        return (
            block
            + "("
            + ",".join([self.x, self.m, self.y] + [self.c(a) for a in args])
            + ")"
        )

    def branch(self, p, left, right):
        self.lines.append(f"  branch {p} {self.dest(*left)} {self.dest(*right)}")

    def jump(self, *args):
        self.lines.append("  jump " + self.dest(*args))

    def table(self, base, idx, bits):
        i = self.shr(idx, bits)
        loc = self.add(base, i)
        a = self.load(self.m, loc)
        b = self.load(self.m, self.add(loc, 1))
        frac = self.instr("bit.and", idx, (1 << bits) - 1)
        return self.add(a, self.rnd(self.mul(self.sub(b, a), frac), bits))


def make(contract=None):
    model, output, harmonic = (
        (MODEL, TOTAL, HW) if contract is None else contract.layout
    )
    lines = [
        "hia-asm.v1 hepta.hia.program.v9 hcsn_inference",
        "fn classify(e_x:readbuf,e_m:readbuf,e_y:mutbuf) -> (u32) effects(read,write,trap) entry(e)",
    ]
    b = Block(lines, "e")
    ok = None
    for buf, size in [(b.x, 8 * 12), (b.m, model), (b.y, output)]:
        eq = b.instr(
            "compare.eq",
            b.instr("buffer.len", buf, typ="usize"),
            b.c(8 * size, "usize"),
            typ="bool",
        )
        ok = eq if ok is None else b.instr("bool.and", ok, eq, typ="bool")
    b.branch(ok, ("init",), ("reject",))
    b = Block(lines, "reject")
    lines.append("  ret(" + b.c(255, "u32") + ")")
    b = Block(lines, "init")
    lines.append(f"  _ = buffer.fill({b.y},{b.c(0, 'u8')})")
    b.jump("cell0", 0, 0)
    for label, dim, weight, bias, base in [
        ("0", 12, 0, 288, 0),
        ("1", 48, 312, 1464, SECOND),
    ]:
        b = Block(lines, "cell" + label, "t", "j")
        t, j = b.args
        b.jump("dot" + label, t, j, 0, b.mul(b.load(b.m, b.add(bias, j)), Q))
        b = Block(lines, "dot" + label, "t", "j", "d", "v")
        t, j, d, v = b.args
        if label == "0":
            x = b.load(b.x, b.add(b.mul(t, dim), d))
        elif contract is not None:
            x = contract.read(b, 0, t, d)
        else:
            x = b.load(b.y, b.sum(STRIDE, b.mul(t, STRIDE), d))
        w = b.load(b.m, b.sum(weight, b.mul(j, dim), d))
        u = b.add(v, b.mul(x, w))
        d1 = b.add(d, 1)
        b.branch(b.ge(d1, dim), ("fire" + label, t, j, u), ("dot" + label, t, j, d1, u))
        b = Block(lines, "fire" + label, "t", "j", "u")
        t, j, u = b.args
        if contract is not None:
            speed = contract.activate(b, u, base, t, j)
        else:
            arg = b.add(b.rnd(u, 22), 3 * Q)
            idx = b.sel(b.ge(arg, 6 * Q), 6 * Q - 1, b.sel(b.ge(arg, 0), arg, 0))
            speed = b.table(VW, idx, 9)
        row = b.sum(base, b.mul(t, STRIDE), j)
        old = b.load(b.y, b.add(row, 48))
        new = b.instr("bit.and", b.add(old, speed), Q - 1)
        ac = b.sub(b.table(harmonic, new, 8), b.table(harmonic, old, 8))
        b.save(b.add(row, STRIDE + 48), new)
        for off, flux in [(0, b.add(speed, ac)), (24, b.sub(speed, ac))]:
            prev = b.load(b.y, b.add(row, off))
            y = b.sub(b.add(b.rnd(prev, 1), flux), Q // 2)
            b.save(b.add(row, STRIDE + off), y)
            if contract is not None:
                contract.send(b, int(label), t, j, off, y)
        j1 = b.add(j, 1)
        b.branch(b.ge(j1, 24), ("frame" + label, t), ("cell" + label, t, j1))
        b = Block(lines, "frame" + label, "t")
        t1 = b.add(b.args[0], 1)
        nxt = ("cell1", 0, 0) if label == "0" else ("head", 0, 0, 0)
        b.branch(b.ge(t1, 8), nxt, ("cell" + label, t1, 0))
    b = Block(lines, "head", "j", "best", "score")
    j, best, score = b.args
    b.jump("read", j, best, score, 0, 0, b.mul(b.load(b.m, b.add(1776, j)), 8 * Q))
    b = Block(lines, "read", "j", "best", "score", "t", "d", "v")
    j, best, score, t, d, v = b.args
    x = (
        b.load(b.y, b.sum(SECOND + STRIDE, b.mul(t, STRIDE), d))
        if contract is None
        else contract.read(b, 1, t, d)
    )
    w = b.load(b.m, b.sum(1488, b.mul(j, 48), d))
    total = b.add(v, b.mul(x, w))
    d1 = b.add(d, 1)
    last = b.ge(d1, 48)
    a = b.sel(last, b.add(t, 1), t)
    b.branch(
        b.ge(a, 8),
        ("pick", j, best, score, total),
        ("read", j, best, score, a, b.sel(last, 0, d1), total),
    )
    b = Block(lines, "pick", "j", "best", "score", "total")
    j, best, score, total = b.args
    v = b.rnd(total, 25)
    b.save(b.add(HEAD, j), v)
    improve = b.instr(
        "bool.or",
        b.instr("compare.eq", j, 0, typ="bool"),
        b.instr("compare.gt", v, score, typ="bool"),
        typ="bool",
    )
    pred = b.sel(improve, j, best)
    j1 = b.add(j, 1)
    b.branch(b.ge(j1, 6), ("done", pred), ("head", j1, pred, b.sel(improve, v, score)))
    b = Block(lines, "done", "result")
    lines.append("  ret(" + b.cast(b.args[0], "u32") + ")")
    lines.append("end")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    Path("classify.hepta").write_text(make())
