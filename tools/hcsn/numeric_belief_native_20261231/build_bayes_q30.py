"""Recovery generator: new graph, same declared Q16/Q30 integer contract.
The earlier generator/source were lost. No old source identity is inherited.
"""
import argparse
import json
from pathlib import Path


class Function:
    def __init__(self, name, fields, result, effects):
        self.lines = []
        self.count = 0
        self.args, signature = self.parameters(fields)
        self.lines.extend((f"fn {name}({signature}) -> ({result}) effects({effects}) entry(entry)",
                           f"block entry({signature})"))

    def parameters(self, fields):
        values = {}
        parts = []
        for item in fields.split():
            name, kind = item.split(":")
            value = "v"+str(self.count)
            self.count += 1
            values[name] = value
            parts.append(value+":"+kind)
        return values, ",".join(parts)

    def block(self, name, fields=""):
        values, signature = self.parameters(fields)
        self.lines.append("block "+name+"("+signature+")")
        return values

    def op(self, kind, operation, *args, attrs=None):
        value = "v"+str(self.count)
        self.count += 1
        line = "  "+value+":"+kind+" = "+operation+"("+",".join(args)+")"
        if attrs is not None:
            line += " "+json.dumps(attrs, separators=(",", ":"))
        self.lines.append(line)
        return value

    def const(self, kind, value):
        return self.op(kind, "const", attrs={"value": value})

    def cast(self, kind, value):
        return self.op(kind, "int.cast", value, attrs={"mode": "wrap"})

    def calc(self, operation, a, b, kind="u64"):
        return self.op(kind, "int."+operation+".checked", a, b)

    def cmp(self, operation, a, b):
        return self.op("bool", "compare."+operation, a, b)

    def all(self, *conditions):
        result = conditions[0]
        for condition in conditions[1:]:
            result = self.op("bool", "bool.and", result, condition)
        return result

    def call(self, function, kind, *args):
        return self.op(kind, "call", *args, attrs={"function": function})

    def branch(self, condition, yes, yesargs, no, noargs=()):
        self.lines.append("  branch "+condition+" "+yes+"("+",".join(yesargs)+") "+
                          no+"("+",".join(noargs)+")")

    def jump(self, target, values):
        self.lines.append("  jump "+target+"("+",".join(values)+")")

    def ret(self, value):
        self.lines.append("  ret("+value+")")

    def text(self):
        return "\n".join(self.lines+["end"])+"\n"


def vals(values, names):
    return [values[name] for name in names.split()]


def helper():
    f = Function("bayes_mass64", "a:u64 b:u64 like:u64 h:u64 cursor:u32", "u64", "trap")
    v = f.args
    first = f.cmp("eq", v["cursor"], f.const("u32", 0))
    f.branch(first, "observe", vals(v, "a like"), "transition", vals(v, "a b like h"))
    v = f.block("transition", "a:u64 b:u64 like:u64 h:u64")
    q = f.const("u64", 65536)
    left = f.calc("mul", f.calc("sub", q, v["h"]), v["a"])
    right = f.calc("mul", v["h"], v["b"])
    predicted = f.calc("div", f.calc("add", left, right), q)
    f.jump("observe", [predicted, v["like"]])
    v = f.block("observe", "a:u64 like:u64")
    mass = f.calc("div", f.calc("mul", v["a"], v["like"]), f.const("u64", 65536))
    f.ret(mass)
    return f.text()


def pair_mass(f, v, a, b, p, h):
    q = f.const("u64", 65536)
    observed = f.cast("u64", v["o"])
    not_observed = f.calc("sub", f.const("u64", 1), observed)
    lp = f.calc("add", f.calc("mul", observed, p),
                f.calc("mul", not_observed, f.calc("sub", q, p)))
    lm = f.calc("sub", q, lp)
    return (f.call("bayes_mass64", "u64", a, b, lp, h, v["t"]),
            f.call("bayes_mass64", "u64", b, a, lm, h, v["t"]))


def load_pair(f, v):
    eight_i = f.calc("mul", v["i"], f.const("usize", 8), "usize")
    cp = f.calc("add", f.const("usize", 8), eight_i, "usize")
    sp = f.calc("add", f.const("usize", 12), eight_i, "usize")
    ch = f.calc("add", cp, f.const("usize", 4), "usize")
    sb = f.calc("add", sp, f.const("usize", 4), "usize")
    p = f.cast("u64", f.call("load32ro", "u32", v["c"], cp))
    h = f.cast("u64", f.call("load32ro", "u32", v["c"], ch))
    a = f.cast("u64", f.call("load32rw", "u32", v["s"], sp))
    b = f.cast("u64", f.call("load32rw", "u32", v["s"], sb))
    return a, b, p, h, sp, sb


def kernel():
    f = Function("bayes_q30_step", "c:readbuf s:mutbuf o:u32", "u32", "read,write,trap")
    v = f.args
    cn = f.op("usize", "buffer.len", v["c"])
    sn = f.op("usize", "buffer.len", v["s"])
    valid = f.all(f.cmp("ge", cn, f.const("usize", 8)),
                  f.cmp("ge", sn, f.const("usize", 12)),
                  f.cmp("le", v["o"], f.const("u32", 1)))
    f.branch(valid, "header", vals(v, "c s o")+[cn, sn], "error10")
    v = f.block("header", "c:readbuf s:mutbuf o:u32 cn:usize sn:usize")
    cm = f.call("load32ro", "u32", v["c"], f.const("usize", 0))
    sm = f.call("load32rw", "u32", v["s"], f.const("usize", 0))
    k = f.call("load32ro", "u32", v["c"], f.const("usize", 4))
    sk = f.call("load32rw", "u32", v["s"], f.const("usize", 4))
    cursor = f.call("load32rw", "u32", v["s"], f.const("usize", 8))
    valid = f.all(f.cmp("eq", cm, f.const("u32", int.from_bytes(b"BQ16", "little"))),
                  f.cmp("eq", sm, f.const("u32", int.from_bytes(b"BQ30", "little"))),
                  f.cmp("eq", k, sk), f.cmp("ge", k, f.const("u32", 1)),
                  f.cmp("le", k, f.const("u32", 64)))
    ku = f.cast("usize", k)
    f.branch(valid, "extent", vals(v, "c s o")+[ku, cursor]+vals(v, "cn sn"), "error10")
    common = "c:readbuf s:mutbuf o:u32 k:usize t:u32"
    v = f.block("extent", common+" cn:usize sn:usize")
    size = f.calc("mul", v["k"], f.const("usize", 8), "usize")
    valid = f.all(f.cmp("eq", v["cn"], f.calc("add", size, f.const("usize", 8), "usize")),
                  f.cmp("eq", v["sn"], f.calc("add", size, f.const("usize", 12), "usize")))
    f.branch(valid, "clock", vals(v, "c s o k t"), "error10")
    v = f.block("clock", common)
    valid = f.cmp("lt", v["t"], f.const("u32", 0xffffffff))
    zero_i, zero_m = f.const("usize", 0), f.const("u64", 0)
    f.branch(valid, "check_loop", vals(v, "c s o k t")+[zero_i, zero_m, zero_m], "error13")

    loop = common+" i:usize total:u64 mass:u64"
    v = f.block("check_loop", loop)
    f.branch(f.cmp("lt", v["i"], v["k"]), "check_pair", vals(v, "c s o k t i total mass"),
             "check_total", vals(v, "c s o k t total"))
    v = f.block("check_pair", loop)
    a, b, p, h, _, _ = load_pair(f, v)
    mass = f.calc("add", v["mass"], f.calc("add", a, b))
    q30 = f.const("u64", 1 << 30)
    valid = f.all(f.cmp("gt", p, f.const("u64", 0)), f.cmp("lt", p, f.const("u64", 65536)),
                  f.cmp("le", h, f.const("u64", 32768)), f.cmp("le", a, q30),
                  f.cmp("le", b, q30), f.cmp("le", mass, q30))
    f.branch(valid, "accumulate", vals(v, "c s o k t i total")+[mass, a, b, p, h], "error11")
    v = f.block("accumulate", loop+" a:u64 b:u64 p:u64 h:u64")
    u, w = pair_mass(f, v, v["a"], v["b"], v["p"], v["h"])
    total = f.calc("add", v["total"], f.calc("add", u, w))
    next_i = f.calc("add", v["i"], f.const("usize", 1), "usize")
    f.jump("check_loop", vals(v, "c s o k t")+[next_i, total, v["mass"]])
    v = f.block("check_total", common+" total:u64")
    valid = f.cmp("gt", v["total"], f.const("u64", 0))
    f.branch(valid, "write_loop", vals(v, "c s o k t")+[f.const("usize", 0), v["total"]], "error12")

    writing = common+" i:usize total:u64"
    v = f.block("write_loop", writing)
    f.branch(f.cmp("lt", v["i"], v["k"]), "write_pair", vals(v, "c s o k t i total"),
             "finish", vals(v, "s t"))
    v = f.block("write_pair", writing)
    a, b, p, h, ap, bp = load_pair(f, v)
    u, w = pair_mass(f, v, a, b, p, h)
    q30 = f.const("u64", 1 << 30)
    aa = f.cast("u32", f.calc("div", f.calc("mul", u, q30), v["total"]))
    bb = f.cast("u32", f.calc("div", f.calc("mul", w, q30), v["total"]))
    f.call("store32", "u32", v["s"], ap, aa)
    f.call("store32", "u32", v["s"], bp, bb)
    next_i = f.calc("add", v["i"], f.const("usize", 1), "usize")
    f.jump("write_loop", vals(v, "c s o k t")+[next_i, v["total"]])
    v = f.block("finish", "s:mutbuf t:u32")
    next_t = f.calc("add", v["t"], f.const("u32", 1), "u32")
    f.call("store32", "u32", v["s"], f.const("usize", 8), next_t)
    f.ret(f.const("u32", 0))
    for code in (10, 11, 12, 13):
        f.block("error"+str(code))
        f.ret(f.const("u32", code))
    return f.text()


def source(hepta_root):
    patch = (Path(hepta_root)/"examples/hia_f32_patch/patch_f32.hepta").read_text()
    helpers = patch.split("fn patch_f32(", 1)[0].split("\n", 1)[1]
    return "hia-asm.v1 hepta.hia.program.v8 numeric_bayes_q30_recovery_v2\n"+helpers+helper()+kernel()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hepta-root", required=True)
    parser.add_argument("--output", default=str(Path(__file__).with_name("bayes_q30.hepta")))
    args = parser.parse_args()
    result = source(args.hepta_root)
    path = Path(args.output)
    if path.exists() and path.read_text() != result:
        raise ValueError("refusing to replace different generated source")
    path.write_text(result)
