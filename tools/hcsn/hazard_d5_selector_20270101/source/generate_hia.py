"""Deterministic source spelling only; does not import or evaluate candidates.

Opcode spelling follows Hepta dc7c2d68440cc030426054e19665b6f20a85290a.
Running this file only writes the assembly and a structural construction index.
The official assembler/verifier remains the authority; it has not run here.
"""
from pathlib import Path
import hashlib
import json

D5, INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES = 7372800, 1088, 512, 22336
P, S, PN, SN, TERM = 0, 94, 188, 282, 376
LEFT, RIGHT, TEMP = 470, 1222, 1974
QUERY, META = 2726, 2776
SUM, TARGET = 94, 752
IN_MAGIC = int.from_bytes(b"HD5INR00", "little")
OUT_MAGIC = int.from_bytes(b"HD5OUTR0", "little")


class Function:
    def __init__(self, name, params, returns, effects=("read", "write", "trap")):
        self.name, self.params, self.returns, self.effects = name, params, returns, effects
        self.lines, self.blocks, self.types, self.counter = [], [], {}, 0
        self.env = self.block("entry", params)

    def block(self, name, params):
        values = {key: name + "_" + key for key, _ in params}
        self.lines.append("block " + name + "(" + ",".join(values[k] + ":" + t for k, t in params) + ")")
        self.blocks.append({"name": name, "params": params, "ops": [], "term": None})
        self.local = set(values.values())
        for key, typ in params:
            self.types[values[key]] = typ
        self.env = values
        return values

    def op(self, opcode, args=(), typ=None, **attrs):
        if any(arg not in self.local for arg in args):
            raise ValueError((self.name, self.blocks[-1]["name"], "out-of-block reference", args))
        self.counter += 1
        name = "v" + str(self.counter)
        self.lines.append("  " + (name + ":" + typ if typ else "_") + " = " + opcode + "(" +
                          ",".join(args) + ")" +
                          (" " + json.dumps(attrs, separators=(",", ":")) if attrs else ""))
        self.blocks[-1]["ops"].append({"op": opcode, "args": list(args), "type": typ, "attrs": attrs})
        if typ:
            self.types[name] = typ
            self.local.add(name)
            return name

    def c(self, value, typ="u64"):
        return self.op("const", typ=typ, value=value)

    def calc(self, opcode, *args, typ="u64"):
        return self.op(opcode, args, typ)

    def add(self, a, b, typ="u64"):
        return self.calc("int.add.checked", a, b, typ=typ)

    def sub(self, a, b, typ="u64"):
        return self.calc("int.sub.checked", a, b, typ=typ)

    def mul(self, a, b, typ="u64"):
        return self.calc("int.mul.checked", a, b, typ=typ)

    def cast(self, value, typ):
        return self.op("int.cast", (value,), typ, mode="checked")

    def cmp(self, operation, a, b):
        return self.calc("compare." + operation, a, b, typ="bool")

    def both(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.calc("bool.and", result, value, typ="bool")
        return result

    def choose(self, condition, yes, no, typ="u64"):
        return self.op("select", (condition, yes, no), typ)

    def call(self, name, args, typ="u64"):
        return self.op("call", args, typ, function=name)

    def at(self, base, index=None):
        if type(base) is int:
            base = self.c(base, "usize")
        if index is not None:
            base = self.add(base, index, "usize")
        return self.mul(base, self.c(8, "usize"), "usize")

    def load(self, buf, offset):
        if type(offset) is int:
            offset = self.c(offset, "usize")
        return self.op("buffer.load.u64.le", (buf, offset), "u64")

    def store(self, buf, offset, value):
        if type(offset) is int:
            offset = self.c(offset, "usize")
        self.op("buffer.store.u64.le", (buf, offset, value))

    def jump(self, label, values=()):
        self.term("jump", [(label, list(values))])
        self.lines.append("  jump " + label + "(" + ",".join(values) + ")")

    def branch(self, condition, yes, yargs, no, nargs=()):
        if condition not in self.local or self.types[condition] != "bool":
            raise ValueError("nonlocal/nonbool branch")
        self.term("branch", [(yes, list(yargs)), (no, list(nargs))])
        self.lines.append("  branch " + condition + " " + yes + "(" + ",".join(yargs) +
                          ") " + no + "(" + ",".join(nargs) + ")")

    def term(self, kind, edges):
        if self.blocks[-1]["term"] is not None:
            raise ValueError("duplicate terminator")
        for _, args in edges:
            if any(arg not in self.local for arg in args):
                raise ValueError((self.name, "nonlocal edge", args))
        self.blocks[-1]["term"] = {"kind": kind, "edges": edges}

    def ret(self, *values):
        if [self.types[v] for v in values] != self.returns:
            raise ValueError((self.name, "return types"))
        self.term("ret", [("", list(values))])
        self.lines.append("  ret(" + ",".join(values) + ")")

    def guard(self, condition):
        saved = dict(self.env)
        label = "guard_" + str(self.counter)
        self.branch(condition, label, list(saved.values()), "bad")
        return self.block(label, [(key, self.types[value]) for key, value in saved.items()])

    def finish(self):
        labels = {b["name"]: b for b in self.blocks}
        if len(labels) != len(self.blocks):
            raise ValueError("duplicate block")
        for block in self.blocks:
            if block["term"] is None:
                raise ValueError("unterminated block")
            for target, args in block["term"]["edges"]:
                if target:
                    if target not in labels or [self.types[x] for x in args] != [t for _, t in labels[target]["params"]]:
                        raise ValueError((self.name, block["name"], target, "edge types"))
        head = ("fn " + self.name + "(" + ",".join("entry_" + k + ":" + t for k, t in self.params) +
                ") -> (" + ",".join(self.returns) + ") effects(" + ",".join(self.effects) + ") entry(entry)")
        return head + "\n" + "\n".join(self.lines) + "\nend\n"


def clear():
    f = Function("d5_zero", [("w", "mutbuf"), ("base", "usize"), ("cap", "usize")], [])
    e = f.env
    f.op("buffer.fill_range", (e["w"], f.at(e["base"]), f.at(e["cap"]), f.c(0, "u8")))
    f.ret()
    return f


def copy():
    params = [("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("cap", "usize")]
    f = Function("d5_copy", params, [])
    f.jump("loop", list(f.env.values()) + [f.c(0, "usize")])
    e = f.block("loop", params + [("i", "usize")])
    f.branch(f.cmp("lt", e["i"], e["cap"]), "digit", list(e.values()), "done")
    e = f.block("digit", params + [("i", "usize")])
    f.store(e["w"], f.at(e["d"], e["i"]), f.load(e["w"], f.at(e["a"], e["i"])))
    f.jump("loop", [e[k] for k, _ in params] + [f.add(e["i"], f.c(1, "usize"), "usize")])
    f.block("done", []); f.ret()
    return f


def get():
    params = [("w", "readbuf"), ("base", "usize"), ("cap", "usize"), ("i", "usize")]
    f = Function("d5_get", params, ["u64"], ("read", "trap"))
    e = f.env
    f.branch(f.cmp("lt", e["i"], e["cap"]), "load", list(e.values()), "zero")
    e = f.block("load", params)
    f.ret(f.load(e["w"], f.at(e["base"], e["i"])))
    f.block("zero", []); f.ret(f.c(0))
    return f


def compare():
    params = [("w", "readbuf"), ("a", "usize"), ("b", "usize"), ("cap", "usize")]
    f = Function("d5_compare", params, ["i64"], ("read", "trap"))
    e = f.env
    f.jump("loop", [e["w"], e["a"], e["b"], e["cap"]])
    loop = params[:3] + [("left", "usize")]
    e = f.block("loop", loop)
    f.branch(f.cmp("gt", e["left"], f.c(0, "usize")), "digit", list(e.values()), "equal")
    e = f.block("digit", loop)
    i = f.sub(e["left"], f.c(1, "usize"), "usize")
    a, b = f.load(e["w"], f.at(e["a"], i)), f.load(e["w"], f.at(e["b"], i))
    f.branch(f.cmp("eq", a, b), "loop", [e["w"], e["a"], e["b"], i], "different", [a, b])
    e = f.block("different", [("a", "u64"), ("b", "u64")])
    f.ret(f.choose(f.cmp("gt", e["a"], e["b"]), f.c(1, "i64"), f.c(-1, "i64"), "i64"))
    f.block("equal", []); f.ret(f.c(0, "i64"))
    return f


def multiply():
    params = [("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("cap", "usize"), ("factor", "u64")]
    f = Function("d5_multiply_small", params, ["bool"])
    e = f.env
    lo = f.calc("bit.and", e["factor"], f.c(65535))
    mid = f.calc("bit.and", f.calc("int.shr.checked", e["factor"], f.c(16)), f.c(65535))
    hi = f.calc("int.shr.checked", e["factor"], f.c(32))
    common = params[:4] + [("f0", "u64"), ("f1", "u64"), ("f2", "u64")]
    f.jump("loop", [e[k] for k, _ in params[:4]] + [lo, mid, hi, f.c(0, "usize"), f.c(0)])
    loops = common + [("i", "usize"), ("carry", "u64")]
    e = f.block("loop", loops)
    f.branch(f.cmp("lt", e["i"], f.add(e["cap"], f.c(2, "usize"), "usize")),
             "column", list(e.values()), "done", [e["carry"]])
    e = f.block("column", loops)
    terms = []
    for j in range(3):
        index = e["i"] if j == 0 else f.calc("int.sub.wrap", e["i"], f.c(j, "usize"), typ="usize")
        digit = f.call("d5_get", (e["w"], e["a"], e["cap"], index))
        terms.append(f.mul(digit, e["f" + str(j)]))
    value = f.add(f.add(terms[0], terms[1]), f.add(terms[2], e["carry"]))
    low = f.calc("bit.and", value, f.c(65535))
    carry = f.calc("int.shr.checked", value, f.c(16))
    reduced = [e[k] for k, _ in common] + [e["i"], low, carry]
    tail = common + [("i", "usize"), ("digit", "u64"), ("carry", "u64")]
    f.branch(f.cmp("lt", e["i"], e["cap"]), "store", reduced, "overflow_column", reduced)
    e = f.block("store", tail)
    f.store(e["w"], f.at(e["d"], e["i"]), e["digit"])
    f.jump("loop", [e[k] for k, _ in common] + [f.add(e["i"], f.c(1, "usize"), "usize"), e["carry"]])
    e = f.block("overflow_column", tail)
    f.branch(f.cmp("eq", e["digit"], f.c(0)), "loop",
             [e[k] for k, _ in common] + [f.add(e["i"], f.c(1, "usize"), "usize"), e["carry"]], "bad")
    e = f.block("done", [("carry", "u64")]); f.ret(f.cmp("eq", e["carry"], f.c(0)))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def add_or_sub(subtract=False):
    params = [("w", "mutbuf"), ("a", "usize"), ("b", "usize"), ("d", "usize"), ("cap", "usize")]
    f = Function("d5_subtract" if subtract else "d5_add", params, ["bool"])
    f.jump("loop", list(f.env.values()) + [f.c(0, "usize"), f.c(0)])
    loop = params + [("i", "usize"), ("carry", "u64")]
    e = f.block("loop", loop)
    f.branch(f.cmp("lt", e["i"], e["cap"]), "digit", list(e.values()), "done", [e["carry"]])
    e = f.block("digit", loop)
    a, b = f.load(e["w"], f.at(e["a"], e["i"])), f.load(e["w"], f.at(e["b"], e["i"]))
    if subtract:
        value = f.sub(f.sub(f.add(a, f.c(65536)), b), e["carry"])
        carry = f.choose(f.cmp("lt", value, f.c(65536)), f.c(1), f.c(0))
    else:
        value = f.add(f.add(a, b), e["carry"])
        carry = f.calc("int.shr.checked", value, f.c(16))
    f.store(e["w"], f.at(e["d"], e["i"]), f.calc("bit.and", value, f.c(65535)))
    f.jump("loop", [e[k] for k, _ in params] + [f.add(e["i"], f.c(1, "usize"), "usize"), carry])
    e = f.block("done", [("carry", "u64")]); f.ret(f.cmp("eq", e["carry"], f.c(0)))
    return f


def validation():
    f = Function("d5_valid", [("src", "readbuf")], ["bool"], ("read", "trap"))
    e = f.env
    e = f.guard(f.both(f.cmp("eq", f.load(e["src"], 0), f.c(IN_MAGIC)),
                       f.cmp("eq", f.load(e["src"], 8), f.c(1)),
                       f.cmp("eq", f.load(e["src"], 16), f.c(D5)),
                       f.cmp("eq", f.load(e["src"], 56), f.c(0))))
    bits, rows = f.load(e["src"], 24), f.load(e["src"], 40)
    f.env = {"src": e["src"], "bits": bits, "rows": rows}
    e = f.guard(f.both(f.cmp("ge", bits, f.c(2)), f.cmp("le", bits, f.c(24)),
                       f.cmp("ge", rows, f.c(1)), f.cmp("le", rows, f.c(32))))
    q = f.calc("int.shl.checked", f.c(1), e["bits"])
    lower = f.calc("int.shr.checked", q, f.c(2))
    upper = f.mul(lower, f.c(3)); inc = f.load(e["src"], 32)
    total = f.load(e["src"], 48)
    e = f.guard(f.both(f.cmp("ge", inc, lower), f.cmp("le", inc, upper),
                       f.cmp("ge", total, f.c(1)), f.cmp("le", total, f.c(256))))
    rows = f.cast(e["rows"], "usize")
    f.jump("scan", [e["src"], rows, f.c(0, "usize"), f.c(0)])
    params = [("src", "readbuf"), ("rows", "usize"), ("i", "usize"), ("total", "u64")]
    e = f.block("scan", params)
    f.branch(f.cmp("lt", e["i"], f.c(32, "usize")), "row", list(e.values()), "done", [e["src"], e["total"]])
    e = f.block("row", params)
    base = f.add(f.c(64, "usize"), f.mul(e["i"], f.c(32, "usize"), "usize"), "usize")
    values = [f.load(e["src"], f.add(base, f.c(8 * j, "usize"), "usize")) for j in range(4)]
    args = list(e.values()) + values
    extended = params + [("u", "u64"), ("v", "u64"), ("n", "u64"), ("t", "u64")]
    f.branch(f.cmp("lt", e["i"], e["rows"]), "active", args, "inactive", args)
    e = f.block("active", extended)
    good = f.both(f.cmp("ge", e["u"], f.c(1)), f.cmp("le", e["u"], f.c(D5)),
                  f.cmp("ge", e["v"], f.c(1)), f.cmp("le", e["v"], f.c(D5)),
                  f.cmp("ge", e["n"], f.c(1)), f.cmp("le", e["n"], f.c(256)),
                  f.cmp("le", e["t"], f.c(5)))
    f.branch(good, "active_sum", [e[k] for k, _ in params] + [e["n"]], "bad")
    e = f.block("active_sum", params + [("n", "u64")])
    total = f.add(e["total"], e["n"])
    f.branch(f.cmp("le", total, f.c(256)), "scan",
             [e["src"], e["rows"], f.add(e["i"], f.c(1, "usize"), "usize"), total], "bad")
    e = f.block("inactive", extended)
    good = f.both(*(f.cmp("eq", e[k], f.c(0)) for k in ("u", "v", "n", "t")))
    f.branch(good, "scan", [e["src"], e["rows"], f.add(e["i"], f.c(1, "usize"), "usize"), e["total"]], "bad")
    e = f.block("done", [("src", "readbuf"), ("total", "u64")])
    f.ret(f.cmp("eq", e["total"], f.load(e["src"], 48)))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def flat():
    params = [("src", "readbuf"), ("rows", "usize")]
    f = Function("d5_flat", params, ["bool"], ("read", "trap"))
    f.jump("loop", list(f.env.values()) + [f.c(0, "usize")])
    e = f.block("loop", params + [("i", "usize")])
    f.branch(f.cmp("lt", e["i"], e["rows"]), "row", list(e.values()), "yes")
    e = f.block("row", params + [("i", "usize")])
    base = f.add(f.c(64, "usize"), f.mul(e["i"], f.c(32, "usize"), "usize"), "usize")
    same = f.cmp("eq", f.load(e["src"], base), f.load(e["src"], f.add(base, f.c(8, "usize"), "usize")))
    f.branch(same, "loop", [e["src"], e["rows"], f.add(e["i"], f.c(1, "usize"), "usize")], "no")
    f.block("yes", []); f.ret(f.c(True, "bool"))
    f.block("no", []); f.ret(f.c(False, "bool"))
    return f


def derivative():
    params = [("src", "readbuf"), ("w", "mutbuf"), ("rows", "usize"), ("q", "u64"), ("j", "u64")]
    f = Function("d5_slope", params, ["i64"])
    e = f.env
    for base in (P, S):
        f.call("d5_zero", (e["w"], f.c(base, "usize"), f.c(SUM, "usize")), None)
    f.store(e["w"], P * 8, f.c(1))
    f.jump("loop", list(e.values()) + [f.c(0, "usize"), f.c(0, "i64")])
    loop = params + [("i", "usize"), ("sign", "i64")]
    e = f.block("loop", loop)
    f.branch(f.cmp("lt", e["i"], e["rows"]), "row", list(e.values()), "done", [e["sign"]])
    e = f.block("row", loop)
    base = f.add(f.c(64, "usize"), f.mul(e["i"], f.c(32, "usize"), "usize"), "usize")
    u, v, n = [f.load(e["src"], f.add(base, f.c(j * 8, "usize"), "usize")) for j in range(3)]
    factor = f.add(f.mul(f.sub(e["q"], e["j"]), u), f.mul(e["j"], v))
    ge = f.cmp("ge", v, u)
    delta = f.choose(ge, f.calc("int.sub.wrap", v, u), f.calc("int.sub.wrap", u, v))
    term_sign = f.choose(f.cmp("eq", u, v), f.c(0, "i64"),
                         f.choose(ge, f.c(1, "i64"), f.c(-1, "i64"), "i64"), "i64")
    c = f.mul(n, delta)
    oks = []
    for a, d, scalar in ((S, SN, factor), (P, TERM, c), (P, PN, factor)):
        oks.append(f.call("d5_multiply_small", (e["w"], f.c(a, "usize"), f.c(d, "usize"), f.c(SUM, "usize"), scalar), "bool"))
    f.branch(f.both(*oks), "combine", list(e.values()) + [term_sign], "bad")
    combine = loop + [("term_sign", "i64")]
    e = f.block("combine", combine)
    f.branch(f.cmp("eq", e["sign"], e["term_sign"]), "same_sign", list(e.values()), "opposite", list(e.values()))
    e = f.block("same_sign", combine)
    ok = f.call("d5_add", (e["w"], f.c(SN, "usize"), f.c(TERM, "usize"), f.c(S, "usize"), f.c(SUM, "usize")), "bool")
    f.branch(ok, "advance", [e[k] for k, _ in loop], "bad")
    e = f.block("opposite", combine)
    order = f.call("d5_compare", (e["w"], f.c(SN, "usize"), f.c(TERM, "usize"), f.c(SUM, "usize")), "i64")
    f.branch(f.cmp("eq", order, f.c(0, "i64")), "zero_sign", [e[k] for k, _ in loop], "difference", list(e.values()) + [order])
    e = f.block("zero_sign", loop)
    f.call("d5_zero", (e["w"], f.c(S, "usize"), f.c(SUM, "usize")), None)
    f.jump("advance", [e[k] for k, _ in params] + [e["i"], f.c(0, "i64")])
    e = f.block("difference", combine + [("order", "i64")])
    greater = f.cmp("gt", e["order"], f.c(0, "i64"))
    a = f.choose(greater, f.c(SN, "usize"), f.c(TERM, "usize"), "usize")
    b = f.choose(greater, f.c(TERM, "usize"), f.c(SN, "usize"), "usize")
    sign = f.choose(greater, e["sign"], e["term_sign"], "i64")
    ok = f.call("d5_subtract", (e["w"], a, b, f.c(S, "usize"), f.c(SUM, "usize")), "bool")
    f.branch(ok, "advance", [e[k] for k, _ in params] + [e["i"], sign], "bad")
    e = f.block("advance", loop)
    ok = f.cmp("eq", f.load(e["w"], (S + 93) * 8), f.c(0))
    f.branch(ok, "copy_p", list(e.values()), "bad")
    e = f.block("copy_p", loop)
    f.call("d5_copy", (e["w"], f.c(PN, "usize"), f.c(P, "usize"), f.c(SUM, "usize")), None)
    f.jump("loop", [e[k] for k, _ in params] + [f.add(e["i"], f.c(1, "usize"), "usize"), e["sign"]])
    e = f.block("done", [("sign", "i64")]); f.ret(f.calc("int.neg.checked", e["sign"], typ="i64"))
    f.block("bad", []); f.ret(f.c(2, "i64"))
    return f


def query():
    params = [("src", "readbuf"), ("w", "mutbuf"), ("rows", "usize"), ("q", "u64"), ("j", "u64"), ("index", "usize")]
    f = Function("d5_query", params, ["i64"])
    e = f.guard(f.cmp("lt", f.env["index"], f.c(25, "usize")))
    sign = f.call("d5_slope", [e[k] for k, _ in params[:5]], "i64")
    f.branch(f.cmp("ne", sign, f.c(2, "i64")), "write", [e["w"], e["j"], e["index"], sign], "bad")
    e = f.block("write", [("w", "mutbuf"), ("j", "u64"), ("index", "usize"), ("sign", "i64")])
    base = f.add(f.c(QUERY, "usize"), f.mul(e["index"], f.c(2, "usize"), "usize"), "usize")
    f.store(e["w"], f.at(base), e["j"])
    f.store(e["w"], f.at(base, f.c(1, "usize")), f.cast(f.add(e["sign"], f.c(1, "i64"), "i64"), "u64"))
    f.ret(e["sign"])
    f.block("bad", []); f.ret(f.c(2, "i64"))
    return f


def product():
    params = [("src", "readbuf"), ("w", "mutbuf"), ("rows", "usize"), ("q", "u64"), ("j", "u64"), ("dest", "usize")]
    f = Function("d5_product", params, ["bool"])
    e = f.env
    f.call("d5_zero", (e["w"], e["dest"], f.c(TARGET, "usize")), None)
    f.store(e["w"], f.at(e["dest"]), f.c(1))
    f.jump("row_loop", list(e.values()) + [f.c(0, "usize")])
    loop = params + [("i", "usize")]
    e = f.block("row_loop", loop)
    f.branch(f.cmp("lt", e["i"], e["rows"]), "row", list(e.values()), "done")
    e = f.block("row", loop)
    base = f.add(f.c(64, "usize"), f.mul(e["i"], f.c(32, "usize"), "usize"), "usize")
    u, v, n = [f.load(e["src"], f.add(base, f.c(j * 8, "usize"), "usize")) for j in range(3)]
    factor = f.add(f.mul(f.sub(e["q"], e["j"]), u), f.mul(e["j"], v))
    f.jump("repeat", list(e.values()) + [factor, n])
    repeat = loop + [("factor", "u64"), ("remaining", "u64")]
    e = f.block("repeat", repeat)
    f.branch(f.cmp("gt", e["remaining"], f.c(0)), "multiply", list(e.values()), "next_row", [e[k] for k, _ in loop])
    e = f.block("multiply", repeat)
    f.call("d5_copy", (e["w"], e["dest"], f.c(TEMP, "usize"), f.c(TARGET, "usize")), None)
    ok = f.call("d5_multiply_small", (e["w"], f.c(TEMP, "usize"), e["dest"], f.c(TARGET, "usize"), e["factor"]), "bool")
    f.branch(ok, "repeat", [e[k] for k, _ in loop] + [e["factor"], f.sub(e["remaining"], f.c(1))], "bad")
    e = f.block("next_row", loop)
    f.jump("row_loop", [e[k] for k, _ in params] + [f.add(e["i"], f.c(1, "usize"), "usize")])
    f.block("done", []); f.ret(f.c(True, "bool"))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def publication():
    params = [("out", "mutbuf"), ("w", "readbuf"), ("bits", "u64"), ("word", "u64"),
              ("reason", "u64"), ("queries", "usize"), ("c0", "u64"), ("c1", "u64"),
              ("nc", "u64"), ("comparison", "u64")]
    f = Function("d5_publish", params, [])
    e = f.env
    f.op("buffer.fill", (e["out"], f.c(0, "u8")))
    values = [f.c(OUT_MAGIC), f.c(1), e["bits"], e["word"], e["reason"], f.cast(e["queries"], "u64"),
              e["nc"], e["comparison"], e["c0"], e["c1"]]
    for i, value in enumerate(values):
        f.store(e["out"], i * 8, value)
    f.jump("loop", [e["out"], e["w"], e["queries"], f.c(0, "usize")])
    loop = [("out", "mutbuf"), ("w", "readbuf"), ("count", "usize"), ("i", "usize")]
    e = f.block("loop", loop)
    f.branch(f.cmp("lt", e["i"], e["count"]), "row", list(e.values()), "done", [e["out"]])
    e = f.block("row", loop)
    off = f.mul(e["i"], f.c(2, "usize"), "usize")
    for j in range(2):
        source = f.at(QUERY + j, off)
        dest = f.at(10 + j, off)
        f.store(e["out"], dest, f.load(e["w"], source))
    f.jump("loop", [e["out"], e["w"], e["count"], f.add(e["i"], f.c(1, "usize"), "usize")])
    e = f.block("done", [("out", "mutbuf")]); f.store(e["out"], 480, f.c(1)); f.ret()
    return f


def entry():
    f = Function("f0", [("src", "readbuf"), ("out", "mutbuf"), ("w", "mutbuf")], ["u32"])
    e = f.env
    e = f.guard(f.both(*(f.cmp("eq", f.op("buffer.len", (e[k],), "usize"), f.c(size, "usize"))
                        for k, size in (("src", INPUT_BYTES), ("out", OUTPUT_BYTES), ("w", WORK_BYTES)))))
    e = f.guard(f.call("d5_valid", (e["src"],), "bool"))
    f.op("buffer.fill", (e["w"], f.c(0, "u8")))
    bits, inc = f.load(e["src"], 24), f.load(e["src"], 32)
    rows = f.cast(f.load(e["src"], 40), "usize")
    q = f.calc("int.shl.checked", f.c(1), bits)
    core = [("src", "readbuf"), ("out", "mutbuf"), ("w", "mutbuf"), ("rows", "usize"),
            ("q", "u64"), ("bits", "u64"), ("inc", "u64")]
    common = [e["src"], e["out"], e["w"], rows, q, bits, inc]
    f.branch(f.call("d5_flat", (e["src"], rows), "bool"), "flat", common, "lower", common)
    e = f.block("flat", core)
    f.jump("products", list(e.values()) + [f.c(0), e["inc"], f.c(0), f.c(1), f.c(0, "usize")])
    e = f.block("lower", core)
    lo = f.calc("int.shr.checked", e["q"], f.c(2))
    sign = f.call("d5_query", (e["src"], e["w"], e["rows"], e["q"], lo, f.c(0, "usize")), "i64")
    f.branch(f.cmp("ne", sign, f.c(2, "i64")), "lower_result", list(e.values()) + [lo, sign], "arithmetic")
    e = f.block("lower_result", core + [("lo", "u64"), ("sign", "i64")])
    f.branch(f.cmp("ge", e["sign"], f.c(0, "i64")), "products",
             [e[k] for k, _ in core] + [f.c(1), e["lo"], f.c(0), f.c(1), f.c(1, "usize")],
             "upper", [e[k] for k, _ in core] + [e["lo"]])
    e = f.block("upper", core + [("lo", "u64")])
    hi = f.mul(e["lo"], f.c(3))
    sign = f.call("d5_query", (e["src"], e["w"], e["rows"], e["q"], hi, f.c(1, "usize")), "i64")
    f.branch(f.cmp("ne", sign, f.c(2, "i64")), "upper_result", list(e.values()) + [hi, sign], "arithmetic")
    e = f.block("upper_result", core + [("lo", "u64"), ("hi", "u64"), ("sign", "i64")])
    f.branch(f.cmp("le", e["sign"], f.c(0, "i64")), "products",
             [e[k] for k, _ in core] + [f.c(2), e["hi"], f.c(0), f.c(1), f.c(2, "usize")],
             "search", [e[k] for k, _ in core] + [e["lo"], e["hi"], f.c(2, "usize")])
    search = core + [("lo", "u64"), ("hi", "u64"), ("count", "usize")]
    e = f.block("search", search)
    f.branch(f.cmp("gt", f.sub(e["hi"], e["lo"]), f.c(1)), "middle", list(e.values()), "products",
             [e[k] for k, _ in core] + [f.c(3), e["lo"], e["hi"], f.c(2), e["count"]])
    e = f.block("middle", search)
    middle = f.calc("int.shr.checked", f.add(e["lo"], e["hi"]), f.c(1))
    sign = f.call("d5_query", (e["src"], e["w"], e["rows"], e["q"], middle, e["count"]), "i64")
    f.branch(f.cmp("ne", sign, f.c(2, "i64")), "middle_result", list(e.values()) + [middle, sign], "arithmetic")
    e = f.block("middle_result", search + [("mid", "u64"), ("sign", "i64")])
    negative = f.cmp("lt", e["sign"], f.c(0, "i64"))
    f.jump("search", [e[k] for k, _ in core] + [f.choose(negative, e["mid"], e["lo"]),
             f.choose(negative, e["hi"], e["mid"]), f.add(e["count"], f.c(1, "usize"), "usize")])
    final = core + [("reason", "u64"), ("c0", "u64"), ("c1", "u64"), ("nc", "u64"), ("count", "usize")]
    e = f.block("products", final)
    ok = f.call("d5_product", (e["src"], e["w"], e["rows"], e["q"], e["c0"], f.c(LEFT, "usize")), "bool")
    f.branch(ok, "left_ready", list(e.values()), "arithmetic")
    e = f.block("left_ready", final)
    f.branch(f.cmp("eq", e["nc"], f.c(1)), "publish", list(e.values()) + [e["c0"], f.c(0)], "right_product", list(e.values()))
    e = f.block("right_product", final)
    ok = f.call("d5_product", (e["src"], e["w"], e["rows"], e["q"], e["c1"], f.c(RIGHT, "usize")), "bool")
    f.branch(ok, "compare", list(e.values()), "arithmetic")
    e = f.block("compare", final)
    order = f.call("d5_compare", (e["w"], f.c(LEFT, "usize"), f.c(RIGHT, "usize"), f.c(TARGET, "usize")), "i64")
    f.branch(f.cmp("eq", order, f.c(0, "i64")), "tie", list(e.values()), "different", list(e.values()) + [order])
    e = f.block("different", final + [("order", "i64")])
    winner = f.choose(f.cmp("gt", e["order"], f.c(0, "i64")), e["c0"], e["c1"])
    code = f.cast(f.add(e["order"], f.c(2, "i64"), "i64"), "u64")
    f.jump("publish", [e[k] for k, _ in final] + [winner, code])
    e = f.block("tie", final)
    distances = []
    for key in ("c0", "c1"):
        distances.append(f.choose(f.cmp("ge", e[key], e["inc"]),
            f.calc("int.sub.wrap", e[key], e["inc"]), f.calc("int.sub.wrap", e["inc"], e[key])))
    winner = f.choose(f.cmp("le", distances[0], distances[1]), e["c0"], e["c1"])
    f.jump("publish", list(e.values()) + [winner, f.c(2)])
    e = f.block("publish", final + [("winner", "u64"), ("comparison", "u64")])
    f.call("d5_publish", (e["out"], e["w"], e["bits"], e["winner"], e["reason"],
             e["count"], e["c0"], e["c1"], e["nc"], e["comparison"]), None)
    f.ret(f.c(OUTPUT_BYTES, "u32"))
    f.block("bad", []); f.ret(f.c(4294967295, "u32"))
    f.block("arithmetic", []); f.ret(f.c(4294967294, "u32"))
    return f


def materialize(directory):
    functions = [entry(), clear(), copy(), get(), compare(), multiply(), add_or_sub(), add_or_sub(True),
                 validation(), flat(), derivative(), query(), product(), publication()]
    names = {f.name: f for f in functions}
    for f in functions:
        for block in f.blocks:
            for op in block["ops"]:
                if op["op"] == "call":
                    callee = names[op["attrs"]["function"]]
                    actual = [f.types[a] for a in op["args"]]
                    expected = [t for _, t in callee.params]
                    if len(actual) != len(expected) or any(a != b and not (a == "mutbuf" and b == "readbuf") for a, b in zip(actual, expected)):
                        raise ValueError((f.name, callee.name, "call types"))
                    if ([] if op["type"] is None else [op["type"]]) != callee.returns:
                        raise ValueError((f.name, callee.name, "call result"))
    source = "hia-asm.v1 hepta.hia.program.v9 hazard_d5_selector_r0\n" + "".join(f.finish() for f in functions)
    raw = source.encode()
    index = {"schema": "hazard-d5.source-construction.r0", "source_bytes": len(raw),
             "source_sha256": hashlib.sha256(raw).hexdigest(),
             "official_parse_verify_emit_native_executions": 0,
             "scope": "text construction; local reference/edge/call type consistency only",
             "functions": [{"name": f.name, "blocks": len(f.blocks),
                 "ops_and_terminators": sum(len(b["ops"]) + 1 for b in f.blocks)} for f in functions],
             "opcodes": sorted({o["op"] for f in functions for b in f.blocks for o in b["ops"]})}
    directory = Path(directory)
    with (directory / "hazard_d5_selector.hepta").open("xb") as out:
        out.write(raw)
    with (directory / "SOURCE_CONSTRUCTION.json").open("x") as out:
        json.dump(index, out, sort_keys=True, indent=2); out.write("\n")


if __name__ == "__main__":
    materialize(Path(__file__).resolve().parent)
