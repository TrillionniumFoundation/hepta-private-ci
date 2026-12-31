"""Generate the bounded nine-state integer stopping operator; no numerical training."""
from pathlib import Path

from ..numeric_belief_native_20261231.build_bayes_q30 import Function, vals

BELIEFS = ((1, 28), (1, 10), (1, 4), (1, 2), (3, 4), (9, 10), (27, 28), (1, 1), (0, 1))
ACTIONS = (1, 2, 2, 2, 2, 2, 0, 0, 1)
STEPS = (0, 83, 160, 195, 160, 83, 0, 0, 0)
PLUS = ((15, 56), (3, 10), (3, 8), (1, 2), (5, 8), (7, 10), (41, 56), (3, 4), (1, 4))
NONE = 0xffffffff


def word_load(width):
    kind = "u32" if width == 4 else "u64"
    f = Function("load"+str(8*width), "s:readbuf p:usize", kind, "read,trap")
    v = f.args
    value = f.const(kind, 0)
    for i in range(width):
        position = f.calc("add", v["p"], f.const("usize", i), "usize")
        byte = f.cast(kind, f.op("u8", "buffer.load", v["s"], position))
        shifted = f.calc("shl", byte, f.const(kind, 8*i), kind)
        value = f.op(kind, "bit.or", value, shifted)
    f.ret(value)
    return f.text()


def word_store(width):
    kind = "u32" if width == 4 else "u64"
    f = Function("store"+str(8*width), "s:mutbuf p:usize w:"+kind, "u32", "write,trap")
    v = f.args
    for i in range(width):
        position = f.calc("add", v["p"], f.const("usize", i), "usize")
        byte = f.cast("u8", f.calc("shr", v["w"], f.const(kind, 8*i), kind))
        f.lines.append("  _ = buffer.store("+v["s"]+","+position+","+byte+")")
    f.ret(f.const("u32", 0))
    return f.text()


def kernel():
    f = Function("lattice_stopping_step", "c:readbuf s:mutbuf", "u32", "read,write,trap")
    v = f.args
    cn = f.op("usize", "buffer.len", v["c"])
    sn = f.op("usize", "buffer.len", v["s"])
    f.branch(f.all(f.cmp("eq", cn, f.const("usize", 624)),
                  f.cmp("eq", sn, f.const("usize", 96))),
             "header", vals(v, "c s"), "error10")
    v = f.block("header", "c:readbuf s:mutbuf")
    def at(offset, width=4):
        return f.call("load"+str(8*width), "u32" if width == 4 else "u64",
                      v["c"], f.const("usize", offset))
    state, op = at(20), at(24)
    n, d = f.cast("u64", at(12)), f.cast("u64", at(16))
    checks = [f.cmp("eq", at(position), f.const("u32", expected)) for position, expected in
              ((0, int.from_bytes(b"LSC1", "little")), (4, 1), (8, 9),
               (28, 0), (40, 64), (44, 0))]
    checks += [f.cmp("le", state, f.const("u32", 8)), f.cmp("le", op, f.const("u32", 2))]
    fields = "c:readbuf s:mutbuf state:u32 op:u32 n:u64 d:u64"
    names = "c s state op n d"
    f.branch(f.all(*checks), "cost_positive", vals(v, "c s")+[state, op, n, d], "error10")
    v = f.block("cost_positive", fields)
    f.branch(f.all(f.cmp("gt", v["n"], f.const("u64", 0)),
                  f.cmp("gt", v["d"], f.const("u64", 0))),
             "cost_region", vals(v, names), "error11")
    v = f.block("cost_region", fields)
    lower = f.cmp("ge", f.calc("mul", v["n"], f.const("u64", 2564)),
                  f.calc("mul", v["d"], f.const("u64", 27)))
    upper = f.cmp("lt", f.calc("mul", v["n"], f.const("u64", 332)),
                  f.calc("mul", v["d"], f.const("u64", 9)))
    f.branch(f.all(lower, upper), "gcd", vals(v, names)+vals(v, "n d"), "error11")
    v = f.block("gcd", fields+" x:u64 y:u64")
    f.branch(f.cmp("gt", v["y"], f.const("u64", 0)), "gcd_step",
             vals(v, names+" x y"), "gcd_done", vals(v, names+" x"))
    v = f.block("gcd_step", fields+" x:u64 y:u64")
    quotient = f.calc("div", v["x"], v["y"])
    remainder = f.calc("sub", v["x"], f.calc("mul", quotient, v["y"]))
    f.jump("gcd", vals(v, names)+[v["y"], remainder])
    v = f.block("gcd_done", fields+" x:u64")
    f.branch(f.cmp("eq", v["x"], f.const("u64", 1)), "denominator", vals(v, names), "error11")
    v = f.block("denominator", fields)
    denominator = f.calc("mul", v["d"], f.const("u64", 140))
    f.branch(f.cmp("eq", at(32, 8), denominator), "row0", vals(v, names), "error12")
    for index in range(9):
        v = f.block("row"+str(index), fields)
        bn, bd = BELIEFS[index]
        pn, pd = PLUS[index]
        action = ACTIONS[index]
        minus, plus = (index-1, index+1) if action == 2 else (NONE, NONE)
        entries = {0: bn, 4: bd, 8: action, 12: minus, 16: plus, 20: STEPS[index],
                   24: pn, 28: pd, 32: 27 if index < 7 else 28, 36: 0,
                   48: 0, 52: 0, 56: 0, 60: 0}
        checks = [f.cmp("eq", at(48+64*index+position), f.const("u32", expected))
                  for position, expected in entries.items()]
        value = f.calc("mul", v["d"], f.const("u64", 140 if index >= 7 else 135))
        if index < 7:
            deduction = f.calc("mul", v["n"], f.const("u64", 4*STEPS[index]))
            value = f.calc("sub", value, deduction)
        checks.append(f.cmp("eq", at(48+64*index+40, 8), value))
        f.branch(f.all(*checks), "row"+str(index+1) if index < 8 else "choose",
                 vals(v, names), "error12")
    v = f.block("choose", fields)
    base = f.calc("add", f.const("usize", 48),
                  f.calc("mul", f.cast("usize", v["state"]), f.const("usize", 64), "usize"), "usize")
    action = f.call("load32", "u32", v["c"], f.calc("add", base, f.const("usize", 8), "usize"))
    f.branch(f.cmp("eq", v["op"], f.const("u32", 0)), "write",
             vals(v, names)+[v["state"]], "observing", vals(v, names)+[action])
    v = f.block("observing", fields+" action:u32")
    f.branch(f.cmp("eq", v["action"], f.const("u32", 2)), "sign", vals(v, names), "error13")
    v = f.block("sign", fields)
    minus = f.calc("sub", v["state"], f.const("u32", 1), "u32")
    plus = f.calc("add", v["state"], f.const("u32", 1), "u32")
    f.branch(f.cmp("eq", v["op"], f.const("u32", 1)), "write", vals(v, names)+[minus],
             "write", vals(v, names)+[plus])
    v = f.block("write", fields+" target:u32")
    base = f.calc("add", f.const("usize", 48),
                  f.calc("mul", f.cast("usize", v["target"]), f.const("usize", 64), "usize"), "usize")
    def row(position, width=4):
        address = f.calc("add", base, f.const("usize", position), "usize")
        return f.call("load"+str(8*width), "u32" if width == 4 else "u64", v["c"], address)
    words = {0: f.const("u32", int.from_bytes(b"LSR1", "little")), 4: f.const("u32", 1),
             8: v["state"], 12: v["target"], 16: v["op"], 20: row(8),
             40: row(20), 44: f.const("u32", 35), 48: row(32), 52: f.const("u32", 28),
             56: row(24), 60: row(28), 64: row(12), 68: row(16),
             76: f.const("u32", 0), 80: f.const("u32", 0), 84: f.const("u32", 0),
             88: f.const("u32", 0), 92: f.const("u32", 0)}
    value, denominator = row(40, 8), at(32, 8)
    # Every rejecting path and potentially input-dependent failure precedes this first store.
    for position, word in words.items():
        f.call("store32", "u32", v["s"], f.const("usize", position), word)
    f.call("store64", "u32", v["s"], f.const("usize", 24), value)
    f.call("store64", "u32", v["s"], f.const("usize", 32), denominator)
    f.call("store32", "u32", v["s"], f.const("usize", 72), f.const("u32", 1))
    f.ret(f.const("u32", 0))
    for error in (10, 11, 12, 13):
        f.block("error"+str(error))
        f.ret(f.const("u32", error))
    return f.text()


def source():
    return ("hia-asm.v1 hepta.hia.program.v8 lattice_stopping_native_v1\n"+
            word_load(4)+word_load(8)+word_store(4)+word_store(8)+kernel())


if __name__ == "__main__":
    path = Path(__file__).with_name("lattice_stopping.hepta")
    raw = source().encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("different generated source already exists")
    path.write_bytes(raw)
