"""Materialize HIA source only; no candidate parser, compiler or evaluator.

The small text builder follows the previously published packed-profile builder.
All twelve reused HIA functions are copied byte-for-byte from the pinned Core.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

BASE_SHA256 = "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4"
BASE_HEADER = "hia-asm.v1 hepta.hia.program.v9 gaussian_pairwise_frame\n"
REUSED = (
    "add64", "mish_log32_shrjam_r46_v1", "mul64", "multiply_high",
    "pack64", "shrjam", "gp_pairwise", "gp_scan_range", "gp_equal_words",
    "gp_copy_words", "gp_predict_minus", "gp_model_valid",
)
ONE = 0x3FF0000000000000
MODEL_BYTES = 1712
STATE_BYTES = 17584
INPUT_BYTES = 19328
OUTPUT_BYTES = 8
SCRATCH_BYTES = 17424
N = 1089
Q = 2178


class Function:
    def __init__(self, name, params, returns,
                 effects=("alloc", "read", "write", "trap")):
        self.name, self.params, self.returns, self.effects = name, params, returns, effects
        self.lines, self.counter, self.types = [], 0, {}
        self.env = self.block("entry", params)

    def block(self, name, params):
        values = {key: name + "_" + key for key, typ in params}
        for key, typ in params:
            self.types[values[key]] = typ
        self.lines.append("block " + name + "(" +
                          ",".join(values[k] + ":" + t for k, t in params) + ")")
        self.env = values
        return values

    def op(self, op, args=(), typ=None, **attrs):
        self.counter += 1
        value = "v" + str(self.counter)
        prefix = "_ = " if typ is None else value + ":" + typ + " = "
        self.lines.append("  " + prefix + op + "(" + ",".join(args) + ")" +
                          (" " + json.dumps(attrs, separators=(",", ":")) if attrs else ""))
        if typ is not None:
            self.types[value] = typ
            return value

    def c(self, value, typ="u64"):
        return self.op("const", typ=typ, value=value)

    def calc(self, op, *args, typ="u64"):
        return self.op(op, args, typ)

    def call(self, name, args, typ="u64"):
        return self.op("call", args, typ, function=name)

    def cmp(self, op, left, right):
        return self.calc("compare." + op, left, right, typ="bool")

    def land(self, *values):
        result = values[0]
        for value in values[1:]:
            result = self.calc("bool.and", result, value, typ="bool")
        return result

    def load(self, buf, offset):
        if isinstance(offset, int):
            offset = self.c(offset, "usize")
        return self.op("buffer.load.u64.le", (buf, offset), "u64")

    def store(self, buf, offset, value):
        if isinstance(offset, int):
            offset = self.c(offset, "usize")
        self.op("buffer.store.u64.le", (buf, offset, value))

    def jump(self, name, values=()):
        self.lines.append("  jump " + name + "(" + ",".join(values) + ")")

    def branch(self, condition, yes, yargs, no, nargs=()):
        self.lines.append("  branch " + condition + " " + yes + "(" +
                          ",".join(yargs) + ") " + no + "(" + ",".join(nargs) + ")")

    def ret(self, *values):
        self.lines.append("  ret(" + ",".join(values) + ")")

    def guard(self, condition, numeric=False):
        saved = dict(self.env)
        label = "guard_" + str(self.counter)
        if numeric:
            self.branch(condition, label, list(saved.values()), "bad_numeric",
                        [saved["owner"], saved["scratch"]])
        else:
            self.branch(condition, label, list(saved.values()), "bad")
        return self.block(label, [(k, self.types[v]) for k, v in saved.items()])

    def finish(self):
        args = ",".join("entry_" + k + ":" + t for k, t in self.params)
        return ("fn " + self.name + "(" + args + ") -> (" +
                ",".join(self.returns) + ") effects(" + ",".join(self.effects) +
                ") entry(entry)\n" + "\n".join(self.lines) + "\nend\n\n")


def scalar_range(f, value, low, high):
    return f.land(f.cmp("ge", value, f.c(low)), f.cmp("le", value, f.c(high)))


def packed_entry():
    f = Function("f0", [("src", "readbuf"), ("out", "mutbuf"),
                        ("work", "mutbuf")], ["u32"])
    e = f.env
    e = f.guard(f.land(*[
        f.cmp("eq", f.op("buffer.len", (e[name],), "usize"), f.c(size, "usize"))
        for name, size in (("src", INPUT_BYTES), ("out", OUTPUT_BYTES), ("work", 0))
    ]))
    e = f.guard(f.land(
        f.cmp("eq", f.load(e["src"], 0), f.c(int.from_bytes(b"GPFCRV1\0", "little"))),
        f.cmp("eq", f.load(e["src"], 8), f.c(1)),
        f.cmp("eq", f.load(e["src"], 16), f.c(0)),
        f.cmp("eq", f.load(e["src"], 24), f.c(0))))
    owned, reads = [], []
    for start, size in ((32, MODEL_BYTES), (1744, STATE_BYTES)):
        owner = f.op("buffer.new", (f.c(size, "usize"),), "buffer")
        mutable = f.op("borrow.mut", (owner,), "mutbuf")
        f.call("gp_copy_words", (e["src"], mutable, f.c(start, "usize"),
                                 f.c(0, "usize"), f.c(size // 8, "usize")), None)
        read = f.op("borrow.read", (mutable,), "readbuf")
        owned.append((owner, mutable, read))
        reads.append(read)
    status = f.call("gp_forecast", (*reads, e["out"]), "u32")
    for owner, mutable, read in reversed(owned):
        f.op("loan.end", (read,))
        f.op("loan.end", (mutable,))
        f.op("owner.drop", (owner,))
    rejected = f.op("select", (f.cmp("eq", status, f.c(11, "u32")),
                               f.c(0xFFFFFFFD, "u32"), f.c(0xFFFFFFFC, "u32")), "u32")
    rejected = f.op("select", (f.cmp("eq", status, f.c(10, "u32")),
                               f.c(0xFFFFFFFF, "u32"), rejected), "u32")
    f.ret(f.op("select", (f.cmp("eq", status, f.c(0, "u32")),
                           f.c(OUTPUT_BYTES, "u32"), rejected), "u32"))
    f.block("bad", [])
    f.ret(f.c(0xFFFFFFFF, "u32"))
    return f.finish()


def forecast_function():
    f = Function("gp_forecast", [("model", "readbuf"), ("state", "readbuf"),
                                  ("out", "mutbuf")], ["u32"])
    e = f.env
    e = f.guard(f.land(
        f.cmp("eq", f.op("buffer.len", (e["out"],), "usize"), f.c(OUTPUT_BYTES, "usize")),
        f.cmp("eq", f.op("buffer.len", (e["state"],), "usize"), f.c(STATE_BYTES, "usize")),
        f.call("gp_model_valid", (e["model"],), "bool")))
    e = f.guard(f.land(
        f.cmp("eq", f.load(e["state"], 0), f.c(int.from_bytes(b"GPSTATR0", "little"))),
        f.cmp("eq", f.load(e["state"], 8), f.c(1)),
        f.cmp("eq", f.load(e["state"], 24), f.c(64)),
        f.cmp("eq", f.load(e["state"], 120), f.c(1)),
        f.cmp("eq", f.load(e["state"], 152), f.c(0)),
        f.call("gp_equal_words", (e["state"], e["model"], f.c(32, "usize"),
                                   f.c(32, "usize"), f.c(4, "usize")), "bool")))
    e["t"] = f.load(e["state"], 16)
    f.env = e
    e = f.guard(f.cmp("le", e["t"], f.c(64)))
    common = [(k, f.types[v]) for k, v in e.items()]
    # A real branch is necessary: select/bool.or would still evaluate shift 64.
    f.branch(f.cmp("eq", e["t"], f.c(64)), "history_valid", list(e.values()),
             "history_small", list(e.values()))
    e = f.block("history_small", common)
    good = f.cmp("lt", f.load(e["state"], 64),
                 f.calc("int.shl.checked", f.c(1), e["t"]))
    f.branch(good, "history_valid", list(e.values()), "bad")
    e = f.block("history_valid", common)
    low = f.calc("int.shl.checked", f.calc("int.sub.checked", f.c(959),
                 f.calc("int.mul.checked", e["t"], f.c(14))), f.c(52))
    e = f.guard(f.land(
        f.call("gp_scan_range", (e["state"], f.c(160, "usize"), f.c(Q, "usize"),
                                  low, f.c(ONE)), "bool"),
        scalar_range(f, f.load(e["state"], 128), 1 << 52, ONE + 16384),
        scalar_range(f, f.load(e["state"], 136), 1 << 52, ONE + 16384),
        scalar_range(f, f.load(e["state"], 144), 0x3D70000000000000, 0x40A0000000000000)))
    e["owner"] = f.op("buffer.new", (f.c(SCRATCH_BYTES, "usize"),), "buffer")
    e["scratch"] = f.op("borrow.mut", (e["owner"],), "mutbuf")
    f.env = e
    f.call("gp_copy_words", (e["state"], e["scratch"], f.c(160, "usize"),
                             f.c(0, "usize"), f.c(Q, "usize")), None)
    total = f.call("gp_pairwise", (e["scratch"], f.c(0, "usize"), f.c(Q, "usize")))
    e = f.guard(scalar_range(f, total, ONE - 8192, ONE + 4096), numeric=True)
    params = [(k, f.types[v]) for k, v in e.items()]
    f.jump("scan", list(e.values()) + [f.c(0, "usize")])
    e = f.block("scan", params + [("i", "usize")])
    f.branch(f.cmp("lt", e["i"], f.c(N, "usize")), "node", list(e.values()),
             "reduce", [e[k] for k, _ in params])
    e = f.block("node", params + [("i", "usize")])
    off = f.calc("int.mul.checked", e["i"], f.c(8, "usize"), typ="usize")
    ip = f.calc("int.div.checked", e["i"], f.c(33, "usize"), typ="usize")
    ih = f.calc("int.rem.checked", e["i"], f.c(33, "usize"), typ="usize")
    values = []
    for base, index in ((128, ip), (392, ip), (656, ih), (920, ih)):
        address = f.calc("int.add.checked", f.c(base, "usize"),
                         f.calc("int.mul.checked", index, f.c(8, "usize"), typ="usize"), typ="usize")
        values.append(f.load(e["model"], address))
    p, pn, h, hn = values
    minus = f.load(e["state"], f.calc("int.add.checked", f.c(160, "usize"), off, typ="usize"))
    plus = f.load(e["state"], f.calc("int.add.checked", f.c(8872, "usize"), off, typ="usize"))
    nm = f.call("gp_predict_minus", (minus, plus, h, hn, e["t"]))
    np = f.call("gp_predict_minus", (plus, minus, h, hn, e["t"]))
    term = f.call("add64", (f.call("mul64", (np, p)), f.call("mul64", (nm, pn))))
    f.store(e["scratch"], off, term)
    f.jump("scan", [e[k] for k, _ in params] +
           [f.calc("int.add.checked", e["i"], f.c(1, "usize"), typ="usize")])
    e = f.block("reduce", params)
    e["probability"] = f.call("gp_pairwise", (e["scratch"], f.c(0, "usize"), f.c(N, "usize")))
    f.env = e
    # The new readout is a strict unit probability. There is no clipping.
    e = f.guard(scalar_range(f, e["probability"], 1 << 52, ONE), numeric=True)
    f.store(e["out"], 0, e["probability"])
    f.op("loan.end", (e["scratch"],))
    f.op("owner.drop", (e["owner"],))
    f.ret(f.c(0, "u32"))
    f.block("bad", [])
    f.ret(f.c(10, "u32"))
    e = f.block("bad_numeric", [("owner", "buffer"), ("scratch", "mutbuf")])
    f.op("loan.end", (e["scratch"],))
    f.op("owner.drop", (e["owner"],))
    f.ret(f.c(11, "u32"))
    return f.finish()


def materialize(base_path, out):
    raw = base_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("fixed current Core source differs")
    text = raw.decode("ascii")
    parts = re.split(r"(?m)(?=^fn )", text)
    if parts[0] != BASE_HEADER:
        raise ValueError("fixed Core header differs")
    original = {re.match(r"fn ([a-zA-Z0-9_]+)\(", item).group(1): item for item in parts[1:]}
    if len(original) != 19 or not set(REUSED) <= original.keys():
        raise ValueError("original function inventory differs")
    candidate = ("hia-asm.v1 hepta.hia.program.v9 gaussian_pairwise_forecast\n" +
                 packed_entry() + forecast_function() + "".join(original[name] for name in REUSED))
    result = candidate.encode("ascii")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("xb") as stream:
        stream.write(result)
    return {
        "schema": "gaussian-causal-forecast.source-materialization.r0",
        "base_sha256": BASE_SHA256, "source_bytes": len(result),
        "source_sha256": hashlib.sha256(result).hexdigest(),
        "reused_functions": [{"name": name, "bytes": len(original[name].encode("ascii")),
                               "sha256": hashlib.sha256(original[name].encode("ascii")).hexdigest()}
                              for name in REUSED],
        "new_functions": ["f0", "gp_forecast"],
        "official_parse": 0, "compile": 0, "vm": 0, "native": 0,
        "numeric_reference_execution": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(materialize(args.base, args.out), sort_keys=True))
