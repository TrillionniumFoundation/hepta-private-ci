"""Spell the bounded Q16 learner as explicit typed HIA, without optimization."""
import json
from pathlib import Path


class Assembly:
    def __init__(self):
        self.lines = ["hia-asm.v1 hepta.hia.program.v9 cell_temporal_credit_q16"]
        self.serial = 0

    def function(self, name, fields, result, effects):
        args = ",".join(f"{key}:{typ}" for key, typ in fields)
        self.lines.append(f"fn {name}({args}) -> ({result}) effects({effects}) entry(entry)")
        return self.block("entry", fields, original=True)

    def block(self, name, fields, original=False):
        values = {key: key if original else f"{name}_{key}" for key, _ in fields}
        args = ",".join(f"{values[key]}:{typ}" for key, typ in fields)
        self.lines.append(f"block {name}({args})")
        return values

    def op(self, typ, opcode, *args, attrs=None):
        self.serial += 1
        out = f"v{self.serial}" if typ else "_"
        suffix = " " + json.dumps(attrs, separators=(",", ":")) if attrs else ""
        decl = f"{out}:{typ}" if typ else out
        self.lines.append(f"  {decl} = {opcode}({','.join(args)}){suffix}")
        return out

    def const(self, value, typ="i64"):
        return self.op(typ, "const", attrs={"value": value})

    def call(self, name, typ, *args):
        return self.op(typ, "call", *args, attrs={"function": name})

    def all(self, conditions):
        out = conditions[0]
        for value in conditions[1:]:
            out = self.op("bool", "bool.and", out, value)
        return out

    def jump(self, target, args):
        self.lines.append(f"  jump {target}({','.join(args)})")

    def branch(self, cond, yes, yes_args, no, no_args=()):
        self.lines.append(f"  branch {cond} {yes}({','.join(yes_args)}) {no}({','.join(no_args)})")

    def end(self, values):
        self.lines.extend([f"  ret({','.join(values)})", "end"])


def generate():
    a = Assembly()
    v = a.function("load_i64", [("data", "readbuf"), ("offset", "usize")], "i64", "read,trap")
    raw = a.op("u64", "buffer.load.u64.le", v["data"], v["offset"])
    a.end([a.op("i64", "int.cast", raw, attrs={"mode": "wrap"})])
    v = a.function("store_i64", [("data", "mutbuf"), ("offset", "usize"), ("value", "i64")], "", "write,trap")
    raw = a.op("u64", "int.cast", v["value"], attrs={"mode": "wrap"})
    a.op(None, "buffer.store.u64.le", v["data"], v["offset"], raw)
    a.end([])
    v = a.function("mul_q16", [("left", "i64"), ("right", "i64")], "i64", "trap")
    product = a.op("i64", "int.mul.checked", v["left"], v["right"])
    a.end([a.op("i64", "int.div.checked", product, a.const(65536))])
    v = a.function("bounded", [("value", "i64"), ("limit", "i64")], "bool", "trap")
    low = a.op("i64", "int.neg.checked", v["limit"])
    a.end([a.all([a.op("bool", "compare.ge", v["value"], low),
                  a.op("bool", "compare.le", v["value"], v["limit"])])])
    v = a.function("project", [("value", "i64")], "i64", "")
    lo, hi = a.const(-65536), a.const(65536)
    above = a.op("bool", "compare.gt", v["value"], hi)
    clipped = a.op("i64", "select", above, hi, v["value"])
    below = a.op("bool", "compare.lt", clipped, lo)
    a.end([a.op("i64", "select", below, lo, clipped)])

    io = [("input", "readbuf"), ("output", "mutbuf")]
    fixed = io + [(key, "i64") for key in ("n", "mode", "eta", "b0", "b1")]
    moving = [(key, "i64") for key in ("i", "x0", "x1", "e00", "e01", "e10", "e11", "g0", "g1", "loss")]
    loop = fixed + moving
    row = [(key, "i64") for key in ("u0", "u1", "target", "reset")]
    v = a.function("learn_episode", io, "u32", "read,write,trap")
    ilen = a.op("usize", "buffer.len", v["input"])
    olen = a.op("usize", "buffer.len", v["output"])
    ok = a.all([a.op("bool", "compare.ge", ilen, a.const(48, "usize")),
                a.op("bool", "compare.eq", olen, a.const(112, "usize"))])
    a.branch(ok, "header", [v[k] for k, _ in io], "invalid")

    v = a.block("header", io)
    values = [a.call("load_i64", "i64", v["input"], a.const(8 * i, "usize")) for i in range(6)]
    version, n, mode, eta, b0, b1 = values
    zero, one, scale = a.const(0), a.const(1), a.const(65536)
    checks = [a.op("bool", "compare.eq", version, one),
              a.op("bool", "compare.ge", n, one),
              a.op("bool", "compare.le", n, a.const(128)),
              a.op("bool", "compare.ge", mode, zero),
              a.op("bool", "compare.le", mode, a.const(4)),
              a.op("bool", "compare.ge", eta, zero),
              a.op("bool", "compare.le", eta, a.const(16384)),
              a.call("bounded", "bool", b0, scale), a.call("bounded", "bool", b1, scale)]
    a.branch(a.all(checks), "extent", [v["input"], v["output"], n, mode, eta, b0, b1], "invalid")

    v = a.block("extent", fixed)
    nsize = a.op("usize", "int.cast", v["n"], attrs={"mode": "wrap"})
    payload = a.op("usize", "int.mul.checked", nsize, a.const(32, "usize"))
    required = a.op("usize", "int.add.checked", payload, a.const(48, "usize"))
    actual = a.op("usize", "buffer.len", v["input"])
    a.branch(a.op("bool", "compare.eq", required, actual), "initialize", [v[k] for k, _ in fixed], "invalid")
    v = a.block("initialize", fixed)
    zero = a.const(0)
    a.jump("step", [v[k] for k, _ in fixed] + [zero] * len(moving))

    v = a.block("step", loop)
    index = a.op("usize", "int.cast", v["i"], attrs={"mode": "wrap"})
    offset = a.op("usize", "int.mul.checked", index, a.const(32, "usize"))
    offset = a.op("usize", "int.add.checked", offset, a.const(48, "usize"))
    vals = []
    for i in range(4):
        at = a.op("usize", "int.add.checked", offset, a.const(8 * i, "usize"))
        vals.append(a.call("load_i64", "i64", v["input"], at))
    scale = a.const(65536)
    checks = [a.call("bounded", "bool", vals[0], scale), a.call("bounded", "bool", vals[1], scale),
              a.call("bounded", "bool", vals[2], a.const(8 * 65536)),
              a.op("bool", "compare.ge", vals[3], a.const(0)),
              a.op("bool", "compare.le", vals[3], a.const(1))]
    a.branch(a.all(checks), "forward", [v[k] for k, _ in loop] + vals, "invalid")

    # Remaining blocks are constructed below; all output stores occur at finish.
    return finish(a, fixed, moving, loop, row)


def finish(a, fixed, moving, loop, row):
    v = a.block("forward", loop + row)
    reset = a.op("bool", "compare.eq", v["reset"], a.const(1))
    zero, half, cross, neg_cross = a.const(0), a.const(32768), a.const(8192), a.const(-8192)
    previous = {key: a.op("i64", "select", reset, zero, v[key]) for key in ("x0", "x1", "e00", "e01", "e10", "e11")}

    def mix(first, second, drive, coefficient):
        p = a.call("mul_q16", "i64", half, first)
        q = a.call("mul_q16", "i64", coefficient, second)
        return a.op("i64", "int.add.checked", a.op("i64", "int.add.checked", p, q), drive)

    newx0 = mix(previous["x0"], previous["x1"], a.call("mul_q16", "i64", v["b0"], v["u0"]), cross)
    newx1 = mix(previous["x1"], previous["x0"], a.call("mul_q16", "i64", v["b1"], v["u1"]), neg_cross)
    error = a.op("i64", "int.sub.checked", a.op("i64", "int.sub.checked", newx0, newx1), v["target"])
    loss = a.call("mul_q16", "i64", error, error)
    loss = a.op("i64", "int.div.checked", loss, a.const(2))
    newloss = a.op("i64", "int.add.checked", v["loss"], loss)
    after = {**v, **previous, "x0": newx0, "x1": newx1, "loss": newloss, "error": error}
    frozen = a.op("bool", "compare.eq", v["mode"], zero)
    a.branch(frozen, "next", [after[k] for k, _ in loop], "credit_kind", [after[k] for k, _ in loop] + [v["u0"], v["u1"], error])

    credit = loop + [("u0", "i64"), ("u1", "i64"), ("error", "i64")]
    v = a.block("credit_kind", credit)
    broadcast = a.op("bool", "compare.eq", v["mode"], a.const(3))
    a.branch(broadcast, "broadcast", [v[k] for k, _ in credit], "vector", [v[k] for k, _ in credit])
    v = a.block("broadcast", credit)
    v["g0"] = a.op("i64", "int.add.checked", v["g0"], v["error"])
    v["g1"] = a.op("i64", "int.add.checked", v["g1"], v["error"])
    a.jump("next", [v[k] for k, _ in loop])

    v = a.block("vector", credit)
    diagonal = a.op("bool", "compare.eq", v["mode"], a.const(2))
    zero, half = a.const(0), a.const(32768)
    cross = a.op("i64", "select", diagonal, zero, a.const(8192))
    neg_cross = a.op("i64", "int.neg.checked", cross)
    e00 = mix(v["e00"], v["e10"], v["u0"], cross)
    e01 = mix(v["e01"], v["e11"], zero, cross)
    e10 = mix(v["e10"], v["e00"], zero, neg_cross)
    e11 = mix(v["e11"], v["e01"], v["u1"], neg_cross)
    j0, j1 = a.op("i64", "int.sub.checked", e00, e10), a.op("i64", "int.sub.checked", e01, e11)
    g0, g1 = a.call("mul_q16", "i64", v["error"], j0), a.call("mul_q16", "i64", v["error"], j1)
    v.update(e00=e00, e01=e01, e10=e10, e11=e11,
             g0=a.op("i64", "int.add.checked", v["g0"], g0), g1=a.op("i64", "int.add.checked", v["g1"], g1))
    a.jump("next", [v[k] for k, _ in loop])

    v = a.block("next", loop)
    v["i"] = a.op("i64", "int.add.checked", v["i"], a.const(1))
    more = a.op("bool", "compare.lt", v["i"], v["n"])
    a.branch(more, "step", [v[k] for k, _ in loop], "finish", [v[k] for k, _ in loop])

    v = a.block("finish", loop)
    g0 = a.op("i64", "int.div.checked", v["g0"], v["n"])
    g1 = a.op("i64", "int.div.checked", v["g1"], v["n"])
    loss = a.op("i64", "int.div.checked", v["loss"], v["n"])
    tied = a.op("bool", "compare.eq", v["mode"], a.const(4))
    mean = a.op("i64", "int.div.checked", a.op("i64", "int.add.checked", g0, g1), a.const(2))
    used0, used1 = a.op("i64", "select", tied, mean, g0), a.op("i64", "select", tied, mean, g1)
    d0, d1 = a.call("mul_q16", "i64", v["eta"], used0), a.call("mul_q16", "i64", v["eta"], used1)
    newb0 = a.call("project", "i64", a.op("i64", "int.sub.checked", v["b0"], d0))
    newb1 = a.call("project", "i64", a.op("i64", "int.sub.checked", v["b1"], d1))
    outputs = [v[k] for k in ("x0", "x1", "e00", "e01", "e10", "e11")] + [used0, used1, loss, v["b0"], v["b1"], newb0, newb1, v["n"]]
    for i, value in enumerate(outputs):
        a.call("store_i64", None, v["output"], a.const(8 * i, "usize"), value)
    status = a.const(0, "u32")
    a.lines.append(f"  ret({status})")
    a.block("invalid", [])
    a.lines.extend(["  trap bounds", "end"])
    return "\n".join(a.lines) + "\n"


if __name__ == "__main__":
    path = Path(__file__).with_name("temporal_credit_q16.hiaasm")
    path.write_text(generate(), encoding="utf-8")
    print(path)
