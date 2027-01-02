"""R1 wider-domain HIA authoring; R0 source/receipt remain preserved.

Only the seven pinned D5 helper bodies are reused. New graphs use real Core-v9
opcode spelling. This author builds text and a local graph index, never native
code or numerical results.
"""
from pathlib import Path
import hashlib
import json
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
REUSED_SHA256 = "50380b47fd66f357b401f12f35ef6faf0ccc445b053015ba756094755d94bb3c"
INPUT_BYTES, OUTPUT_BYTES, WORK_BYTES, OWNED_BYTES = 32, 96, 0, 4096
ZL, ZU, SL, SU, PL, PU, TL, TU, TERM, UTERM = 128, 144, 160, 176, 192, 208, 224, 240, 256, 272
RAW, INIT = 288, 320
ML, MU, YL, YU = 336, 352, 368, 384
WA, WB, LOWER, UPPER, LOW128, UP128 = 400, 416, 448, 464, 480, 496
PWEIGHT, MWEIGHT = 96, 112
K, F, D = 65536, 10000, 1 << 59
ATANH_SHIFT, ATANH_TERMS = 10, 10
LOG_ABS_BITS, WEIGHTED_ABS_BITS, OUTPUT_ABS_BITS = 184, 244, 122
FINAL_SHIFT, MAX_ACTION = 123, 64512
IN_MAGIC = int.from_bytes(b"FEEINR01", "little")
OUT_MAGIC = int.from_bytes(b"FEEOUTR1", "little")


def guard(f, condition, target="bad"):
    saved = dict(f.env)
    label = "checked_" + str(f.counter)
    f.branch(condition, label, list(saved.values()), target)
    return f.block(label, [(k, f.types[v]) for k, v in saved.items()])


def us(f, value):
    return f.c(value, "usize")


def clear(f, w, base, cap):
    f.call("d5_zero", (w, us(f, base), us(f, cap)), None)


def copy(f, w, a, d, cap):
    f.call("d5_copy", (w, us(f, a), us(f, d), us(f, cap)), None)


def zero_test():
    params = [("w", "readbuf"), ("base", "usize"), ("cap", "usize")]
    f = Function("act_zero_test", params, ["bool"], ("read", "trap"))
    f.jump("scan", list(f.env.values())+[us(f, 0)])
    e = f.block("scan", params+[("i", "usize")])
    f.branch(f.cmp("lt", e["i"], e["cap"]), "word", list(e.values()), "yes")
    e = f.block("word", params+[("i", "usize")])
    v = f.load(e["w"], f.at(e["base"], e["i"]))
    f.branch(f.cmp("eq", v, f.c(0)), "scan",
             [e[k] for k, _ in params]+[f.add(e["i"], us(f, 1), "usize")], "no")
    f.block("yes", []); f.ret(f.c(True, "bool"))
    f.block("no", []); f.ret(f.c(False, "bool"))
    return f


def from_small():
    params = [("w", "mutbuf"), ("d", "usize"), ("cap", "usize"), ("x", "u64")]
    f = Function("act_from_small", params, ["bool"])
    e = f.env
    e = guard(f, f.both(f.cmp("ge", e["cap"], us(f, 4)), f.cmp("le", e["cap"], us(f, 16))))
    f.jump("loop", list(e.values())+[us(f, 0)])
    e = f.block("loop", params+[("i", "usize")])
    f.branch(f.cmp("lt", e["i"], e["cap"]), "word", list(e.values()), "done", [e["x"]])
    e = f.block("word", params+[("i", "usize")])
    f.store(e["w"], f.at(e["d"], e["i"]), f.calc("bit.and", e["x"], f.c(65535)))
    f.jump("loop", [e["w"], e["d"], e["cap"], f.calc("int.shr.checked", e["x"], f.c(16)),
                    f.add(e["i"], us(f, 1), "usize")])
    e = f.block("done", [("x", "u64")]); f.ret(f.cmp("eq", e["x"], f.c(0)))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def increment():
    params = [("w", "mutbuf"), ("d", "usize"), ("cap", "usize")]
    f = Function("act_increment", params, ["bool"])
    f.jump("loop", list(f.env.values())+[us(f, 0), f.c(1)])
    e = f.block("loop", params+[("i", "usize"), ("carry", "u64")])
    f.branch(f.cmp("lt", e["i"], e["cap"]), "word", list(e.values()), "done", [e["carry"]])
    e = f.block("word", params+[("i", "usize"), ("carry", "u64")])
    v = f.add(f.load(e["w"], f.at(e["d"], e["i"])), e["carry"])
    f.store(e["w"], f.at(e["d"], e["i"]), f.calc("bit.and", v, f.c(65535)))
    f.jump("loop", [e[k] for k, _ in params]+[f.add(e["i"], us(f, 1), "usize"),
                    f.calc("int.shr.checked", v, f.c(16))])
    e = f.block("done", [("carry", "u64")]); f.ret(f.cmp("eq", e["carry"], f.c(0)))
    return f


def shift_left():
    params = [("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("cap", "usize"), ("shift", "u64")]
    f = Function("act_shift_left", params, ["bool"])
    e = f.env
    e = guard(f, f.both(f.cmp("le", e["shift"], f.c(15)), f.cmp("le", e["cap"], us(f, 8))))
    f.jump("loop", list(e.values())+[us(f, 0), f.c(0)])
    e = f.block("loop", params+[("i", "usize"), ("carry", "u64")])
    f.branch(f.cmp("lt", e["i"], e["cap"]), "word", list(e.values()), "done", [e["carry"]])
    e = f.block("word", params+[("i", "usize"), ("carry", "u64")])
    v = f.add(f.calc("int.shl.checked", f.load(e["w"], f.at(e["a"], e["i"])), e["shift"]), e["carry"])
    f.store(e["w"], f.at(e["d"], e["i"]), f.calc("bit.and", v, f.c(65535)))
    f.jump("loop", [e[k] for k, _ in params]+[f.add(e["i"], us(f, 1), "usize"), f.calc("int.shr.checked", v, f.c(16))])
    e = f.block("done", [("carry", "u64")]); f.ret(f.cmp("eq", e["carry"], f.c(0)))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f

def divide_small():
    params = [("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("cap", "usize"), ("den", "u64")]
    f = Function("act_divide_small", params, ["u64"])
    e = f.env
    e = guard(f, f.both(f.cmp("gt", e["den"], f.c(0)), f.cmp("lt", e["den"], f.c(1 << 32)),
                       f.cmp("le", e["cap"], us(f, 13))))
    f.jump("loop", list(e.values())+[e["cap"], f.c(0)])
    e = f.block("loop", params+[("left", "usize"), ("rem", "u64")])
    f.branch(f.cmp("gt", e["left"], us(f, 0)), "word", list(e.values()), "done", [e["rem"]])
    e = f.block("word", params+[("left", "usize"), ("rem", "u64")])
    i = f.sub(e["left"], us(f, 1), "usize")
    v = f.add(f.calc("int.shl.checked", e["rem"], f.c(16)), f.load(e["w"], f.at(e["a"], i)))
    quotient, remainder = f.calc("int.div.checked", v, e["den"]), f.calc("int.rem.checked", v, e["den"])
    f.store(e["w"], f.at(e["d"], i), quotient)
    f.jump("loop", [e[k] for k, _ in params]+[i, remainder])
    e = f.block("done", [("rem", "u64")]); f.ret(e["rem"])
    f.block("bad", []); f.ret(f.c((1 << 64)-1))
    return f


def product():
    params = [("w", "mutbuf"), ("a", "usize"), ("na", "usize"), ("b", "usize"), ("nb", "usize"), ("d", "usize")]
    f = Function("act_product", params, ["bool"])
    e = f.env
    e = guard(f, f.both(f.cmp("gt", e["na"], us(f, 0)), f.cmp("le", e["na"], us(f, 12)),
                       f.cmp("gt", e["nb"], us(f, 0)), f.cmp("le", e["nb"], us(f, 12))))
    f.jump("columns", list(e.values())+[us(f, 0), f.c(0)])
    columns = params+[("col", "usize"), ("carry", "u64")]
    e = f.block("columns", columns)
    f.branch(f.cmp("lt", e["col"], f.add(e["na"], e["nb"], "usize")), "range", list(e.values()), "done", [e["carry"]])
    e = f.block("range", columns)
    wrapped = f.calc("int.add.wrap", f.calc("int.sub.wrap", e["col"], e["nb"], typ="usize"), us(f, 1), typ="usize")
    lo = f.choose(f.cmp("ge", e["col"], e["nb"]), wrapped, us(f, 0), "usize")
    last = f.sub(e["na"], us(f, 1), "usize")
    hi = f.choose(f.cmp("lt", e["col"], last), e["col"], last, "usize")
    f.jump("diagonal", [e[k] for k, _ in params]+[e["col"], lo, hi, e["carry"]])
    diagonal = params+[("col", "usize"), ("i", "usize"), ("hi", "usize"), ("value", "u64")]
    e = f.block("diagonal", diagonal)
    f.branch(f.cmp("le", e["i"], e["hi"]), "term", list(e.values()), "store",
             [e[k] for k, _ in params]+[e["col"], e["value"]])
    e = f.block("term", diagonal)
    j = f.sub(e["col"], e["i"], "usize")
    term = f.mul(f.load(e["w"], f.at(e["a"], e["i"])), f.load(e["w"], f.at(e["b"], j)))
    f.jump("diagonal", [e[k] for k, _ in params]+[e["col"], f.add(e["i"], us(f, 1), "usize"),
                                               e["hi"], f.add(e["value"], term)])
    e = f.block("store", params+[("col", "usize"), ("value", "u64")])
    e = guard(f, f.cmp("lt", e["value"], f.c(12*(1 << 32))))
    f.store(e["w"], f.at(e["d"], e["col"]), f.calc("bit.and", e["value"], f.c(65535)))
    f.jump("columns", [e[k] for k, _ in params]+[f.add(e["col"], us(f, 1), "usize"),
                                             f.calc("int.shr.checked", e["value"], f.c(16))])
    e = f.block("done", [("carry", "u64")]); f.ret(f.cmp("eq", e["carry"], f.c(0)))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def qproduct():
    params = [("w", "mutbuf"), ("a", "usize"), ("b", "usize"), ("d", "usize"), ("up", "bool")]
    f = Function("act_qproduct", params, ["bool"])
    e = f.env
    e = guard(f, f.call("act_product", (e["w"], e["a"], us(f, 12), e["b"], us(f, 12), us(f, RAW)), "bool"))
    f.call("d5_copy", (e["w"], us(f, RAW+12), e["d"], us(f, 12)), None)
    exact = f.call("act_zero_test", (e["w"], us(f, RAW), us(f, 12)), "bool")
    f.branch(e["up"], "round_test", [e["w"], e["d"], exact], "yes")
    e = f.block("round_test", [("w", "mutbuf"), ("d", "usize"), ("exact", "bool")])
    f.branch(e["exact"], "yes", [], "round", [e["w"], e["d"]])
    e = f.block("round", [("w", "mutbuf"), ("d", "usize")])
    f.ret(f.call("act_increment", (e["w"], e["d"], us(f, 12)), "bool"))
    f.block("yes", []); f.ret(f.c(True, "bool"))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def initial_ratio():
    params = [("w", "mutbuf"), ("n", "u64"), ("den", "u64")]
    f = Function("act_initial_ratio", params, ["bool"])
    e = f.env
    e = guard(f, f.both(f.cmp("le", e["n"], f.c(10050)), f.cmp("gt", e["den"], f.c(0)),
                        f.cmp("lt", e["den"], f.c(1 << 32))))
    e = guard(f, f.cmp("lt", f.calc("int.shl.checked", e["n"], f.c(ATANH_SHIFT)), e["den"]))
    clear(f, e["w"], INIT, 13)
    f.store(e["w"], (INIT+12)*8, e["n"])
    rem = f.call("act_divide_small", (e["w"], us(f, INIT), us(f, ZL), us(f, 13), e["den"]))
    f.env = dict(e, rem=rem)
    e = guard(f, f.both(f.cmp("lt", rem, e["den"]), f.cmp("eq", f.load(e["w"], (ZL+12)*8), f.c(0))))
    copy(f, e["w"], ZL, ZU, 12)
    f.branch(f.cmp("ne", e["rem"], f.c(0)), "round", [e["w"]], "yes")
    e = f.block("round", [("w", "mutbuf")])
    f.ret(f.call("act_increment", (e["w"], us(f, ZU), us(f, 12)), "bool"))
    f.block("yes", []); f.ret(f.c(True, "bool"))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f

def logarithm():
    params = [("w", "mutbuf"), ("n", "u64"), ("den", "u64"), ("lo", "usize"), ("hi", "usize")]
    f = Function("act_log_magnitude", params, ["bool"])
    e = f.env
    e = guard(f, f.call("act_initial_ratio", (e["w"], e["n"], e["den"]), "bool"))
    f.branch(f.cmp("eq", e["n"], f.c(0)), "zero", list(e.values()), "setup", list(e.values()))
    e = f.block("zero", params)
    f.call("d5_zero", (e["w"], e["lo"], us(f, 12)), None)
    f.call("d5_zero", (e["w"], e["hi"], us(f, 12)), None)
    f.ret(f.c(True, "bool"))
    e = f.block("setup", params)
    for a, d, up in ((ZL, SL, False), (ZU, SU, True)):
        e = guard(f, f.call("act_qproduct", (e["w"], us(f, a), us(f, a), us(f, d), f.c(up, "bool")), "bool"))
    copy(f, e["w"], ZL, PL, 12); copy(f, e["w"], ZU, PU, 12)
    clear(f, e["w"], TL, 12); clear(f, e["w"], TU, 12)
    f.jump("loop", list(e.values())+[f.c(0)])
    loop = params+[("r", "u64")]
    e = f.block("loop", loop)
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, PL), us(f, TERM), us(f, 12), f.c(2)), "bool"))
    odd = f.add(f.mul(e["r"], f.c(2)), f.c(1))
    rem = f.call("act_divide_small", (e["w"], us(f, TERM), us(f, TERM), us(f, 12), odd))
    e = guard(f, f.cmp("lt", rem, odd))
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, PU), us(f, UTERM), us(f, 12), f.c(2)), "bool"))
    odd = f.add(f.mul(e["r"], f.c(2)), f.c(1))
    rem = f.call("act_divide_small", (e["w"], us(f, UTERM), us(f, UTERM), us(f, 12), odd))
    f.env = dict(e, remainder=rem)
    e = guard(f, f.cmp("lt", rem, odd))
    args = [e[k] for k, _ in loop]
    f.branch(f.cmp("ne", e["remainder"], f.c(0)), "round_term", args, "add_terms", args)
    e = f.block("round_term", loop)
    e = guard(f, f.call("act_increment", (e["w"], us(f, UTERM), us(f, 12)), "bool"))
    f.jump("add_terms", list(e.values()))
    e = f.block("add_terms", loop)
    for a, b, d in ((TL, TERM, TL), (TU, UTERM, TU)):
        e = guard(f, f.call("d5_add", (e["w"], us(f, a), us(f, b), us(f, d), us(f, 12)), "bool"))
    f.branch(f.cmp("lt", e["r"], f.c(ATANH_TERMS-1)), "powers", list(e.values()), "finish", [e[k] for k, _ in params])
    e = f.block("powers", loop)
    for a, b, d, up in ((PL, SL, PL, False), (PU, SU, PU, True)):
        e = guard(f, f.call("act_qproduct", (e["w"], us(f, a), us(f, b), us(f, d), f.c(up, "bool")), "bool"))
    f.jump("loop", [e[k] for k, _ in params]+[f.add(e["r"], f.c(1))])
    e = f.block("finish", params)
    e = guard(f, f.call("act_increment", (e["w"], us(f, TU), us(f, 12)), "bool"))
    e = guard(f, f.both(f.cmp("lt", f.load(e["w"], (TL+11)*8), f.c(1 << (LOG_ABS_BITS-176))),
                        f.cmp("lt", f.load(e["w"], (TU+11)*8), f.c(1 << (LOG_ABS_BITS-176)))))
    f.call("d5_copy", (e["w"], us(f, TL), e["lo"], us(f, 12)), None)
    f.call("d5_copy", (e["w"], us(f, TU), e["hi"], us(f, 12)), None)
    f.ret(f.c(True, "bool"))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def bracket():
    params = [("w", "mutbuf"), ("p", "u64"), ("fee", "u64")]
    f = Function("act_bracket", params, ["bool"])
    e = f.env
    twice = f.mul(e["p"], f.c(2))
    positive = f.cmp("ge", twice, f.c(D))
    signal = f.choose(positive, f.calc("int.sub.wrap", twice, f.c(D)), f.calc("int.sub.wrap", f.c(D), twice))
    f.env = dict(e, positive=positive, signal=signal)
    e = guard(f, f.call("act_from_small", (e["w"], us(f, 0), us(f, 8), signal), "bool"))
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, 0), us(f, 16), us(f, 8), f.c(F)), "bool"))
    e = guard(f, f.call("act_from_small", (e["w"], us(f, 32), us(f, 8), f.c(D)), "bool"))
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, 32), us(f, 48), us(f, 8), e["fee"]), "bool"))
    common = params+[("positive", "bool"), ("signal", "u64")]
    order = f.call("d5_compare", (e["w"], us(f, 16), us(f, 48), us(f, 8)), "i64")
    f.branch(f.cmp("le", order, f.c(0, "i64")), "deadzone", [e["w"]], "nonzero", list(e.values()))
    e = f.block("deadzone", [("w", "mutbuf")])
    for offset, value in ((0, K), (8, K), (16, 0)):
        f.store(e["w"], offset, f.c(value))
    f.ret(f.c(True, "bool"))
    e = f.block("nonzero", common)
    e = guard(f, f.call("d5_subtract", (e["w"], us(f, 16), us(f, 48), us(f, 0), us(f, 8)), "bool"))
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, 0), us(f, 16), us(f, 8), f.c(F)), "bool"))
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, 16), us(f, 48), us(f, 8), f.c(K)), "bool"))
    den_factor = f.sub(f.c(F*F), f.mul(e["fee"], e["fee"]))
    e = guard(f, f.call("d5_multiply_small", (e["w"], us(f, 32), us(f, 64), us(f, 8), den_factor), "bool"))
    f.jump("divide", list(e.values())+[f.c(16), f.c(0)])
    loop = common+[("left", "u64"), ("quotient", "u64")]
    e = f.block("divide", loop)
    f.branch(f.cmp("gt", e["left"], f.c(0)), "trial", list(e.values()), "finish", [e[k] for k, _ in common]+[e["quotient"]])
    e = f.block("trial", loop)
    shift = f.sub(e["left"], f.c(1))
    f.env = dict(e, shift=shift)
    e = guard(f, f.call("act_shift_left", (e["w"], us(f, 64), us(f, 80), us(f, 8), shift), "bool"))
    order = f.call("d5_compare", (e["w"], us(f, 48), us(f, 80), us(f, 8)), "i64")
    nxt = [e[k] for k, _ in common]+[e["shift"], e["quotient"]]
    f.branch(f.cmp("ge", order, f.c(0, "i64")), "subtract", nxt, "divide", nxt)
    e = f.block("subtract", loop)
    e = guard(f, f.call("d5_subtract", (e["w"], us(f, 48), us(f, 80), us(f, 48), us(f, 8)), "bool"))
    quotient = f.add(e["quotient"], f.calc("int.shl.checked", f.c(1), e["left"]))
    f.jump("divide", [e[k] for k, _ in common]+[e["left"], quotient])
    e = f.block("finish", common+[("quotient", "u64")])
    order = f.call("d5_compare", (e["w"], us(f, 48), us(f, 64), us(f, 8)), "i64")
    e = guard(f, f.both(f.cmp("lt", order, f.c(0, "i64")), f.cmp("le", e["quotient"], f.c(MAX_ACTION))))
    exact = f.call("act_zero_test", (e["w"], us(f, 48), us(f, 8)), "bool")
    upper = f.add(e["quotient"], f.choose(exact, f.c(0), f.c(1)))
    left = f.choose(e["positive"], f.add(f.c(K), e["quotient"]), f.sub(f.c(K), upper))
    right = f.choose(e["positive"], f.add(f.c(K), upper), f.sub(f.c(K), e["quotient"]))
    mode = f.choose(exact, f.c(1), f.c(2))
    f.env = dict(e, left=left, right=right, mode=mode)
    e = guard(f, f.both(f.cmp("ge", left, f.c(K-MAX_ACTION)), f.cmp("le", right, f.c(K+MAX_ACTION)),
                        f.cmp("le", left, right), f.cmp("le", f.sub(right, left), f.c(1))))
    for offset, key in ((0, "left"), (8, "right"), (16, "mode")):
        f.store(e["w"], offset, e[key])
    f.ret(f.c(True, "bool"))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f

def difference():
    params = [("w", "mutbuf"), ("a", "usize"), ("b", "usize"), ("d", "usize")]
    f = Function("act_difference", params, ["i64"])
    e = f.env
    order = f.call("d5_compare", (e["w"], e["a"], e["b"], us(f, 16)), "i64")
    f.branch(f.cmp("eq", order, f.c(0, "i64")), "equal", [e["w"], e["d"]], "nonzero", list(e.values())+[order])
    e = f.block("equal", [("w", "mutbuf"), ("d", "usize")])
    f.call("d5_zero", (e["w"], e["d"], us(f, 16)), None); f.ret(f.c(0, "i64"))
    e = f.block("nonzero", params+[("order", "i64")])
    positive = f.cmp("gt", e["order"], f.c(0, "i64"))
    a = f.choose(positive, e["a"], e["b"], "usize")
    b = f.choose(positive, e["b"], e["a"], "usize")
    e = guard(f, f.call("d5_subtract", (e["w"], a, b, e["d"], us(f, 16)), "bool"))
    f.ret(e["order"])
    f.block("bad", []); f.ret(f.c(2, "i64"))
    return f


def round_endpoint():
    params = [("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("up", "bool")]
    f = Function("act_round_endpoint", params, ["bool"])
    e = f.env
    e = guard(f, f.cmp("lt", f.load(e["w"], f.at(e["a"], us(f, 15))),
                        f.c(1 << (WEIGHTED_ABS_BITS-240))))
    f.jump("dropped", list(e.values())+[us(f, 0), f.c(0)])
    dropped = params+[("i", "usize"), ("acc", "u64")]
    e = f.block("dropped", dropped)
    f.branch(f.cmp("lt", e["i"], us(f, 7)), "drop_word", list(e.values()), "low_bits",
             [e[k] for k, _ in params]+[e["acc"]])
    e = f.block("drop_word", dropped)
    acc = f.calc("bit.or", e["acc"], f.load(e["w"], f.at(e["a"], e["i"])))
    f.jump("dropped", [e[k] for k, _ in params]+[f.add(e["i"], us(f, 1), "usize"), acc])
    e = f.block("low_bits", params+[("acc", "u64")])
    acc = f.calc("bit.or", e["acc"], f.calc("bit.and", f.load(e["w"], f.at(e["a"], us(f, 7))), f.c((1 << (FINAL_SHIFT % 16))-1)))
    changed = f.cmp("ne", acc, f.c(0))
    f.jump("copy", [e[k] for k, _ in params]+[changed, us(f, 0)])
    copying = params+[("changed", "bool"), ("i", "usize")]
    e = f.block("copy", copying)
    f.branch(f.cmp("lt", e["i"], us(f, 8)), "copy_word", list(e.values()), "round_test",
             [e[k] for k, _ in params]+[e["changed"]])
    e = f.block("copy_word", copying)
    index = f.add(e["i"], us(f, 7), "usize")
    lo = f.load(e["w"], f.at(e["a"], index))
    hi = f.load(e["w"], f.at(e["a"], f.add(index, us(f, 1), "usize")))
    digit = f.calc("bit.and", f.calc("bit.or", f.calc("int.shr.checked", lo, f.c(FINAL_SHIFT % 16)),
                    f.calc("int.shl.checked", hi, f.c(16-FINAL_SHIFT % 16))), f.c(65535))
    f.store(e["w"], f.at(e["d"], e["i"]), digit)
    f.jump("copy", [e[k] for k, _ in params]+[e["changed"], f.add(e["i"], us(f, 1), "usize")])
    e = f.block("round_test", params+[("changed", "bool")])
    f.branch(f.both(e["up"], e["changed"]), "increment", [e["w"], e["d"]], "finish", [e["w"], e["d"]])
    final = [("w", "mutbuf"), ("d", "usize")]
    e = f.block("increment", final)
    e = guard(f, f.call("act_increment", (e["w"], e["d"], us(f, 8)), "bool"))
    f.jump("finish", list(e.values()))
    e = f.block("finish", final)
    f.ret(f.cmp("lt", f.load(e["w"], f.at(e["d"], us(f, 7))), f.c(1 << (OUTPUT_ABS_BITS-112))))
    f.block("bad", []); f.ret(f.c(False, "bool"))
    return f


def ordered():
    params = [("w", "readbuf"), ("a", "usize"), ("sa", "i64"), ("b", "usize"), ("sb", "i64")]
    f = Function("act_ordered", params, ["bool"], ("read", "trap"))
    e = f.env
    f.branch(f.cmp("lt", e["sa"], e["sb"]), "yes", [], "same_or_greater", list(e.values()))
    e = f.block("same_or_greater", params)
    f.branch(f.cmp("gt", e["sa"], e["sb"]), "no", [], "same", list(e.values()))
    e = f.block("same", params)
    order = f.call("d5_compare", (e["w"], e["a"], e["b"], us(f, 8)), "i64")
    f.branch(f.cmp("ge", e["sa"], f.c(0, "i64")), "positive", [order], "negative", [order])
    e = f.block("positive", [("order", "i64")]); f.ret(f.cmp("le", e["order"], f.c(0, "i64")))
    e = f.block("negative", [("order", "i64")]); f.ret(f.cmp("ge", e["order"], f.c(0, "i64")))
    f.block("yes", []); f.ret(f.c(True, "bool"))
    f.block("no", []); f.ret(f.c(False, "bool"))
    return f


def publication():
    params = [("w", "readbuf"), ("out", "mutbuf"), ("bits", "u64"), ("fee", "u64"),
              ("left", "u64"), ("right", "u64"), ("chosen", "u64"), ("mode", "u64"),
              ("low_sign", "i64"), ("high_sign", "i64")]
    f = Function("act_publish", params, [])
    e = f.env
    values = [f.c(OUT_MAGIC), f.c(1), e["bits"], e["fee"], e["left"], e["right"], e["chosen"], e["mode"]]
    for base, sign in ((LOW128, e["low_sign"]), (UP128, e["high_sign"])):
        packed = []
        for k in range(2):
            word = f.c(0)
            for j in range(4):
                digit = f.load(e["w"], (base+4*k+j)*8)
                word = f.add(word, f.calc("int.shl.checked", digit, f.c(16*j)))
            packed.append(word)
        neglo = f.calc("int.sub.wrap", f.c(0), packed[0])
        carry = f.choose(f.cmp("eq", packed[0], f.c(0)), f.c(1), f.c(0))
        neghi = f.calc("int.add.wrap", f.calc("bit.xor", packed[1], f.c((1 << 64)-1)), carry)
        negative = f.cmp("lt", sign, f.c(0, "i64"))
        values.extend([f.choose(negative, neglo, packed[0]), f.choose(negative, neghi, packed[1])])
    for i, value in enumerate(values):
        f.store(e["out"], 8*i, value)
    f.ret()
    return f

def wealth_word(f, encoded, fee, plus):
    positive = f.cmp("ge", encoded, f.c(K))
    magnitude = f.choose(positive, f.calc("int.sub.wrap", encoded, f.c(K)),
                                  f.calc("int.sub.wrap", f.c(K), encoded))
    base = f.sub(f.c(F*K), f.mul(fee, magnitude))
    term = f.mul(f.c(F), magnitude)
    large, small = f.add(base, term), f.sub(base, term)
    return f.choose(positive, large if plus else small, small if plus else large)


def core():
    params = [("w", "mutbuf"), ("out", "mutbuf"), ("bits", "u64"), ("fee", "u64"), ("p", "u64")]
    f = Function("act_core", params, ["u32"])
    e = f.env
    e = guard(f, f.call("act_bracket", (e["w"], e["p"], e["fee"]), "bool"))
    left, right, mode = (f.load(e["w"], offset) for offset in (0, 8, 16))
    f.env = dict(e, left=left, right=right, mode=mode)
    common = params+[("left", "u64"), ("right", "u64"), ("mode", "u64")]
    f.branch(f.cmp("eq", left, right), "exact", list(f.env.values()), "adjacent", list(f.env.values()))
    e = f.block("exact", common)
    f.jump("publish", [e["w"], e["out"], e["bits"], e["fee"], e["left"], e["right"],
                       e["left"], e["mode"], f.c(0, "i64"), f.c(0, "i64")])
    e = f.block("adjacent", common)
    factors = {name: wealth_word(f, e[side], e["fee"], plus)
               for name, side, plus in (("minus_left", "left", False), ("minus_right", "right", False),
                                        ("plus_left", "left", True), ("plus_right", "right", True))}
    f.env = dict(e, **factors)
    predicates = [f.cmp("ge", v, f.c(7014400)) for v in factors.values()]
    predicates += [f.cmp("le", v, f.c(1300480000)) for v in factors.values()]
    predicates += [f.cmp("gt", factors["minus_left"], factors["minus_right"]),
                   f.cmp("gt", factors["plus_right"], factors["plus_left"])]
    e = guard(f, f.both(*predicates))
    for lo_name, hi_name, outlo, outhi in (("minus_right", "minus_left", ML, MU),
                                          ("plus_left", "plus_right", YL, YU)):
        n = f.sub(e[hi_name], e[lo_name]); den = f.add(e[hi_name], e[lo_name])
        e = guard(f, f.call("act_log_magnitude", (e["w"], n, den, us(f, outlo), us(f, outhi)), "bool"))
    e = guard(f, f.call("act_from_small", (e["w"], us(f, PWEIGHT), us(f, 4), e["p"]), "bool"))
    e = guard(f, f.call("act_from_small", (e["w"], us(f, MWEIGHT), us(f, 4), f.sub(f.c(D), e["p"])), "bool"))
    for logbase, weight, dest in ((YL, PWEIGHT, WA), (MU, MWEIGHT, WB)):
        e = guard(f, f.call("act_product", (e["w"], us(f, logbase), us(f, 12),
                                           us(f, weight), us(f, 4), us(f, dest)), "bool"))
    low_sign = f.call("act_difference", (e["w"], us(f, WA), us(f, WB), us(f, LOWER)), "i64")
    f.env = dict(e, low_sign=low_sign)
    e = guard(f, f.both(f.cmp("ge", low_sign, f.c(-1, "i64")), f.cmp("le", low_sign, f.c(1, "i64"))))
    for logbase, weight, dest in ((YU, PWEIGHT, WA), (ML, MWEIGHT, WB)):
        e = guard(f, f.call("act_product", (e["w"], us(f, logbase), us(f, 12),
                                           us(f, weight), us(f, 4), us(f, dest)), "bool"))
    high_sign = f.call("act_difference", (e["w"], us(f, WA), us(f, WB), us(f, UPPER)), "i64")
    f.env = dict(e, high_sign=high_sign)
    e = guard(f, f.both(f.cmp("ge", high_sign, f.c(-1, "i64")), f.cmp("le", high_sign, f.c(1, "i64"))))
    e = guard(f, f.call("act_round_endpoint", (e["w"], us(f, LOWER), us(f, LOW128),
                                              f.cmp("lt", e["low_sign"], f.c(0, "i64"))), "bool"))
    e = guard(f, f.call("act_round_endpoint", (e["w"], us(f, UPPER), us(f, UP128),
                                              f.cmp("gt", e["high_sign"], f.c(0, "i64"))), "bool"))
    low_zero = f.call("act_zero_test", (e["w"], us(f, LOW128), us(f, 8)), "bool")
    high_zero = f.call("act_zero_test", (e["w"], us(f, UP128), us(f, 8)), "bool")
    low_sign = f.choose(low_zero, f.c(0, "i64"), e["low_sign"], "i64")
    high_sign = f.choose(high_zero, f.c(0, "i64"), e["high_sign"], "i64")
    f.env = dict(e, low_sign=low_sign, high_sign=high_sign)
    e = guard(f, f.call("act_ordered", (e["w"], us(f, LOW128), low_sign,
                                       us(f, UP128), high_sign), "bool"))
    selected = [("w", "mutbuf"), ("out", "mutbuf"), ("bits", "u64"), ("fee", "u64"),
                ("left", "u64"), ("right", "u64"), ("low_sign", "i64"), ("high_sign", "i64")]
    common_args = [e["w"], e["out"], e["bits"], e["fee"], e["left"], e["right"]]
    right_args = common_args+[e["right"], f.c(3), e["low_sign"], e["high_sign"]]
    f.branch(f.cmp("gt", e["low_sign"], f.c(0, "i64")), "publish", right_args,
             "test_high", [e[k] for k, _ in selected])
    e = f.block("test_high", selected)
    left_args = [e["w"], e["out"], e["bits"], e["fee"], e["left"], e["right"],
                 e["left"], f.c(2), e["low_sign"], e["high_sign"]]
    f.branch(f.cmp("lt", e["high_sign"], f.c(0, "i64")), "publish", left_args, "uncertain")
    publication_params = [("w", "mutbuf"), ("out", "mutbuf"), ("bits", "u64"), ("fee", "u64"),
                          ("left", "u64"), ("right", "u64"), ("chosen", "u64"), ("mode", "u64"),
                          ("low_sign", "i64"), ("high_sign", "i64")]
    e = f.block("publish", publication_params)
    f.call("act_publish", tuple(e.values()), None); f.ret(f.c(96, "u32"))
    f.block("uncertain", []); f.ret(f.c(4294967293, "u32"))
    f.block("bad", []); f.ret(f.c(4294967292, "u32"))
    return f


def entry():
    params = [("src", "readbuf"), ("out", "mutbuf"), ("work", "mutbuf")]
    f = Function("f0", params, ["u32"], ("alloc", "read", "write", "trap"))
    e = f.env
    e = guard(f, f.both(*(f.cmp("eq", f.op("buffer.len", (e[k],), "usize"), us(f, size))
                        for k, size in (("src", 32), ("out", 96), ("work", 0)))))
    e = guard(f, f.both(f.cmp("eq", f.load(e["src"], 0), f.c(IN_MAGIC)),
                        f.cmp("eq", f.load(e["src"], 8), f.c(1))))
    bits, fee = f.load(e["src"], 16), f.load(e["src"], 24)
    allowed = f.cmp("eq", fee, f.c(0))
    for x in (1, 5, 10, 50):
        allowed = f.calc("bool.or", allowed, f.cmp("eq", fee, f.c(x)), typ="bool")
    f.env = dict(e, bits=bits, fee=fee)
    e = guard(f, f.both(allowed, f.cmp("ge", bits, f.c(0x3F80000000000000)),
                        f.cmp("le", bits, f.c(0x3FEFC00000000000))))
    exponent = f.calc("int.shr.checked", e["bits"], f.c(52))
    mantissa = f.add(f.c(1 << 52), f.calc("bit.and", e["bits"], f.c((1 << 52)-1)))
    p = f.calc("int.shl.checked", mantissa, f.sub(exponent, f.c(1016)))
    owner = f.op("buffer.new", (us(f, OWNED_BYTES),), "buffer")
    scratch = f.op("borrow.mut", (owner,), "mutbuf")
    f.op("buffer.fill", (scratch, f.c(0, "u8")))
    result = f.call("act_core", (scratch, e["out"], e["bits"], e["fee"], p), "u32")
    f.op("loan.end", (scratch,))
    f.op("owner.drop", (owner,))
    f.ret(result)
    f.block("bad", []); f.ret(f.c(4294967295, "u32"))
    return f

REUSED_SIGNATURES = {
    "d5_zero": ([("w", "mutbuf"), ("base", "usize"), ("cap", "usize")], []),
    "d5_copy": ([("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("cap", "usize")], []),
    "d5_get": ([("w", "readbuf"), ("base", "usize"), ("cap", "usize"), ("i", "usize")], ["u64"]),
    "d5_compare": ([("w", "readbuf"), ("a", "usize"), ("b", "usize"), ("cap", "usize")], ["i64"]),
    "d5_multiply_small": ([("w", "mutbuf"), ("a", "usize"), ("d", "usize"), ("cap", "usize"), ("factor", "u64")], ["bool"]),
    "d5_add": ([("w", "mutbuf"), ("a", "usize"), ("b", "usize"), ("d", "usize"), ("cap", "usize")], ["bool"]),
    "d5_subtract": ([("w", "mutbuf"), ("a", "usize"), ("b", "usize"), ("d", "usize"), ("cap", "usize")], ["bool"]),
}


def materialize(directory):
    original = Path(__file__).resolve().parent/"reused_primitives.hepta"
    reused = original.read_bytes()
    if hashlib.sha256(reused).hexdigest() != REUSED_SHA256:
        raise ValueError("exact reused primitive source")
    functions = [entry(), core(), zero_test(), from_small(), increment(), shift_left(),
                 divide_small(), product(), qproduct(), initial_ratio(), logarithm(),
                 bracket(), difference(), round_endpoint(), ordered(), publication()]
    signatures = dict(REUSED_SIGNATURES)
    for f in functions:
        if f.name in signatures:
            raise ValueError("duplicate function")
        signatures[f.name] = f.params, f.returns
    for f in functions:
        for block in f.blocks:
            for op in block["ops"]:
                if op["op"] == "call":
                    callee = op["attrs"]["function"]
                    expected, returns = signatures[callee]
                    actual = [f.types[a] for a in op["args"]]
                    if len(actual) != len(expected) or any(a != b and not (a == "mutbuf" and b == "readbuf")
                            for a, (_, b) in zip(actual, expected)):
                        raise ValueError((f.name, callee, "call argument types", actual, expected))
                    if ([] if op["type"] is None else [op["type"]]) != returns:
                        raise ValueError((f.name, callee, "call return types"))
    text = "hia-asm.v1 hepta.hia.program.v9 fee_aware_act_r1\n"
    text += "\n".join(f.finish() for f in functions)+"\n"+reused.decode()
    raw = text.encode()
    if len(raw) > 256*1024:
        raise ValueError("source construction extent")
    index = {
        "schema": "fee-aware-act.source-construction.r1",
        "scope": "Only deterministic source spelling and local graph/call-type checks; not an official assembler, numerical evaluator or proof of acceptance.",
        "source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(),
        "reused_sha256": REUSED_SHA256,
        "candidate_reference_imports": 0, "candidate_arithmetic_calls": 0,
        "official_parse_verify_emit_vm_native_executions": 0,
        "external_input_output_work_bytes": [32, 96, 0],
        "foreign_common_extent_planned": 97,
        "fixed_domain": {"denominator_bits":59,"atanh_terms":10,"atanh_shift":10,"max_abs_action":64512,"weighted_abs_bits":244,"output_abs_bits":122,"final_shift":123},
        "private_owned_bytes": 4096,
        "private_limb_format": "u16 represented in zero-extended u64 little-endian slots",
        "new_functions": [{"name": f.name, "blocks": len(f.blocks),
                          "ops_and_terminators": sum(len(b["ops"])+1 for b in f.blocks)}
                         for f in functions],
        "reused_functions": list(REUSED_SIGNATURES),
        "new_opcodes": sorted({o["op"] for f in functions for b in f.blocks for o in b["ops"]}),
        "external_output_writer": "act_publish",
        "owner_lifecycle": "f0 validates input, allocates exactly one private 4096-byte buffer, calls act_core, ends its unique mutable loan, drops the owner and returns the exact code.",
        "planned_semantics_not_yet_qualified": ["finite-domain fee optimum", "all refusal paths preserve external output/work", "independent bigint/limb equality"],
    }
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    for name, content in (("fee_aware_act.hepta", raw),
             ("SOURCE_CONSTRUCTION.json", (json.dumps(index,sort_keys=True,indent=2)+"\n").encode())):
        with (directory/name).open("xb") as stream:
            stream.write(content); stream.flush()
        if (directory/name).read_bytes() != content:
            raise ValueError("source spelling readback")


if __name__ == "__main__":
    materialize(Path(__file__).resolve().parent/"constructed_r1")
