"""Author complete bounded Gram arithmetic in genuine HIA Core v9.

This generator emits IR only. It does not invoke an HIA verifier/compiler,
evaluate a Gram matrix, load a model, or call the generated machine program.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

AUTHOR = Path(__file__).resolve().parent.parent / "candidate/make_limb_primitives.py"
if hashlib.sha256(AUTHOR.read_bytes()).hexdigest() != "9240af0f1287cbb8fc4fa6732be3ff67c79a8e99f94123b100f24e0a8518ffc1":
    raise ValueError("reviewed Core author helper identity differs")
SPEC = importlib.util.spec_from_file_location("reviewed_primitive_ir_author", AUTHOR)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

BASE = 1 << 31
WORDS = 4210
SIGN = 0
MAG = 561
WEIGHT = 3927
ABS = 3929
ROW_SIGN = 3995
WEIGHTED = 4028
TERM = 4160


class B(MODULE.Block):
    def cast(self, value, typ, mode="checked"):
        return self.op("int.cast", [value], typ, {"mode": mode})

    def call(self, function, arguments):
        return self.op("call", arguments, "u32", {"function": function})

    def retvalue(self, value):
        self.term = {"op": "ret", "values": [value]}

    def at(self, base, variable, stride=1):
        offset = variable if stride == 1 else self.calc("mul", variable, self.const(stride))
        return self.calc("add", self.const(base), offset)

    def low_high(self, value):
        return (self.op("bit.and", [value, self.const(BASE - 1, "u64")], "u64"),
                self.calc("shr", value, self.const(31, "u64"), "u64"))


class Flow:
    def __init__(self, name, base):
        self.name, self.base, self.blocks = name, list(base), []

    def block(self, name, extra=(), base=True):
        b = B(name, (self.base if base else []) + list(extra))
        self.blocks.append(b)
        return b

    def statuses(self, rows):
        for name, code in rows:
            self.block(name, base=False).ret(code)

    def finish(self):
        return {"name": self.name, "params": self.blocks[0].params,
                "returns": ["u32"], "effects": ["read", "write", "trap"],
                "entry": "entry", "blocks": [b.document() for b in self.blocks]}


def multiplier():
    f = Flow("gram_mul_offset", [("buf", "mutbuf"), ("left", "usize"),
                                 ("right", "usize"), ("out", "usize"), ("w", "usize")])
    keys = ("buf", "left", "right", "out", "w")
    b = f.block("entry"); buf, left, right, out, w = (b.v[k] for k in keys)
    valid = b.op("bool.or", [b.cmp("eq", w, b.const(2)), b.cmp("eq", w, b.const(4))], "bool")
    b.branch(valid, "zero_test", (buf, left, right, out, w, b.const(0)), "bad_width")

    b = f.block("zero_test", [("q", "usize")]); buf, left, right, out, w, q = (b.v[k] for k in (*keys, "q"))
    b.branch(b.cmp("lt", q, b.calc("add", w, b.const(2))), "zero_write",
             (buf, left, right, out, w, q), "outer", (buf, left, right, out, w, b.const(0)))

    b = f.block("zero_write", [("q", "usize")]); buf, left, right, out, w, q = (b.v[k] for k in (*keys, "q"))
    b.store(buf, b.calc("add", out, q), b.const(0, "u64"))
    b.jump("zero_test", buf, left, right, out, w, b.calc("add", q, b.const(1)))

    b = f.block("outer", [("i", "usize")]); buf, left, right, out, w, i = (b.v[k] for k in (*keys, "i"))
    b.branch(b.cmp("lt", i, w), "inner", (buf, left, right, out, w, i, b.const(0), b.const(0, "u64")), "success")

    b = f.block("inner", [("i", "usize"), ("j", "usize"), ("carry", "u64")])
    buf, left, right, out, w, i, j, carry = (b.v[k] for k in (*keys, "i", "j", "carry"))
    b.branch(b.cmp("lt", j, b.const(2)), "step", (buf, left, right, out, w, i, j, carry),
             "row_end", (buf, left, right, out, w, i, carry))

    b = f.block("step", [("i", "usize"), ("j", "usize"), ("carry", "u64")])
    buf, left, right, out, w, i, j, carry = (b.v[k] for k in (*keys, "i", "j", "carry"))
    a = b.load(buf, b.calc("add", left, i)); z = b.load(buf, b.calc("add", right, j))
    target = b.calc("add", out, b.calc("add", i, j)); previous = b.load(buf, target)
    value = b.calc("add", b.calc("add", b.calc("mul", a, z, "u64"), previous, "u64"), carry, "u64")
    low, high = b.low_high(value); b.store(buf, target, low)
    b.jump("inner", buf, left, right, out, w, i, b.calc("add", j, b.const(1)), high)

    b = f.block("row_end", [("i", "usize"), ("carry", "u64")])
    buf, left, right, out, w, i, carry = (b.v[k] for k in (*keys, "i", "carry"))
    target = b.calc("add", out, b.calc("add", i, b.const(2))); previous = b.load(buf, target)
    valid = b.op("bool.and", [b.cmp("eq", previous, b.const(0, "u64")),
                              b.cmp("lt", carry, b.const(BASE, "u64"))], "bool")
    b.branch(valid, "row_commit", (buf, left, right, out, w, i, carry), "bad_invariant")

    b = f.block("row_commit", [("i", "usize"), ("carry", "u64")])
    buf, left, right, out, w, i, carry = (b.v[k] for k in (*keys, "i", "carry"))
    b.store(buf, b.calc("add", out, b.calc("add", i, b.const(2))), carry)
    b.jump("outer", buf, left, right, out, w, b.calc("add", i, b.const(1)))
    f.statuses([("success", 0), ("bad_width", 1), ("bad_invariant", 2)])
    return f.finish()


def accumulator():
    f = Flow("gram_accumulate", [("buf", "mutbuf"), ("t", "usize"), ("sgn", "i64")])
    keys = ("buf", "t", "sgn")

    def location(b, t, q):
        return b.calc("add", b.at(MAG, t, 6), q)

    b = f.block("entry"); buf, t, sgn = (b.v[k] for k in keys)
    b.jump("term_test", buf, t, sgn, b.const(0), b.const(0, "u64"))

    b = f.block("term_test", [("q", "usize"), ("nonzero", "u64")])
    buf, t, sgn, q, nz = (b.v[k] for k in (*keys, "q", "nonzero"))
    b.branch(b.cmp("lt", q, b.const(6)), "term_step", (buf, t, sgn, q, nz),
             "has_term", (buf, t, sgn, nz))

    b = f.block("term_step", [("q", "usize"), ("nonzero", "u64")])
    buf, t, sgn, q, nz = (b.v[k] for k in (*keys, "q", "nonzero"))
    digit = b.load(buf, b.at(TERM, q))
    b.jump("term_test", buf, t, sgn, b.calc("add", q, b.const(1)), b.op("bit.or", [nz, digit], "u64"))

    b = f.block("has_term", [("nonzero", "u64")]); buf, t, sgn, nz = (b.v[k] for k in (*keys, "nonzero"))
    b.branch(b.cmp("eq", nz, b.const(0, "u64")), "success", (), "inspect", (buf, t, sgn))

    b = f.block("inspect"); buf, t, sgn = (b.v[k] for k in keys)
    acc_sign = b.cast(b.load(buf, t), "i64", "wrap")
    b.branch(b.cmp("eq", acc_sign, b.const(0, "i64")), "copy_test", (buf, t, sgn, b.const(0)),
             "sign_match", (buf, t, sgn, acc_sign))

    b = f.block("copy_test", [("q", "usize")]); buf, t, sgn, q = (b.v[k] for k in (*keys, "q"))
    b.branch(b.cmp("lt", q, b.const(6)), "copy_step", (buf, t, sgn, q), "write_sign", (buf, t, sgn))

    b = f.block("copy_step", [("q", "usize")]); buf, t, sgn, q = (b.v[k] for k in (*keys, "q"))
    value = b.load(buf, b.at(TERM, q)); b.store(buf, location(b, t, q), value)
    b.jump("copy_test", buf, t, sgn, b.calc("add", q, b.const(1)))

    b = f.block("sign_match", [("acc_sign", "i64")]); buf, t, sgn, acc_sign = (b.v[k] for k in (*keys, "acc_sign"))
    b.branch(b.cmp("eq", acc_sign, sgn), "add_test", (buf, t, sgn, b.const(0), b.const(0, "u64")),
             "compare_test", (buf, t, sgn, acc_sign, b.const(6)))

    b = f.block("add_test", [("q", "usize"), ("carry", "u64")]); buf, t, sgn, q, carry = (b.v[k] for k in (*keys, "q", "carry"))
    b.branch(b.cmp("lt", q, b.const(6)), "add_step", (buf, t, sgn, q, carry),
             "add_finish", (buf, t, sgn, carry))

    b = f.block("add_step", [("q", "usize"), ("carry", "u64")]); buf, t, sgn, q, carry = (b.v[k] for k in (*keys, "q", "carry"))
    where = location(b, t, q); a = b.load(buf, where); z = b.load(buf, b.at(TERM, q))
    value = b.calc("add", b.calc("add", a, z, "u64"), carry, "u64")
    low, high = b.low_high(value); b.store(buf, where, low)
    b.jump("add_test", buf, t, sgn, b.calc("add", q, b.const(1)), high)

    b = f.block("add_finish", [("carry", "u64")]); buf, t, sgn, carry = (b.v[k] for k in (*keys, "carry"))
    b.branch(b.cmp("eq", carry, b.const(0, "u64")), "write_sign", (buf, t, sgn), "bad_carry")

    b = f.block("compare_test", [("acc_sign", "i64"), ("q", "usize")])
    buf, t, sgn, acc_sign, q = (b.v[k] for k in (*keys, "acc_sign", "q"))
    b.branch(b.cmp("gt", q, b.const(0)), "compare_step", (buf, t, sgn, acc_sign, q),
             "clear_test", (buf, t, b.const(0, "i64"), b.const(0)))

    b = f.block("compare_step", [("acc_sign", "i64"), ("q", "usize")])
    buf, t, sgn, acc_sign, q = (b.v[k] for k in (*keys, "acc_sign", "q"))
    digit = b.calc("sub", q, b.const(1)); a = b.load(buf, location(b, t, digit)); z = b.load(buf, b.at(TERM, digit))
    b.branch(b.cmp("eq", a, z), "compare_test", (buf, t, sgn, acc_sign, digit),
             "choose_larger", (buf, t, sgn, acc_sign, a, z))

    b = f.block("choose_larger", [("acc_sign", "i64"), ("a", "u64"), ("z", "u64")])
    buf, t, sgn, acc_sign, a, z = (b.v[k] for k in (*keys, "acc_sign", "a", "z"))
    larger = b.cmp("gt", a, z)
    selected_sign = b.op("select", [larger, acc_sign, sgn], "i64")
    b.jump("sub_test", buf, t, selected_sign, b.const(0), b.const(0, "i64"), larger)

    b = f.block("sub_test", [("q", "usize"), ("borrow", "i64"), ("larger", "bool")])
    buf, t, sgn, q, borrow, larger = (b.v[k] for k in (*keys, "q", "borrow", "larger"))
    b.branch(b.cmp("lt", q, b.const(6)), "sub_step", (buf, t, sgn, q, borrow, larger),
             "sub_finish", (buf, t, sgn, borrow))

    b = f.block("sub_step", [("q", "usize"), ("borrow", "i64"), ("larger", "bool")])
    buf, t, sgn, q, borrow, larger = (b.v[k] for k in (*keys, "q", "borrow", "larger"))
    where = location(b, t, q); a = b.load(buf, where); z = b.load(buf, b.at(TERM, q))
    large = b.cast(b.op("select", [larger, a, z], "u64"), "i64")
    small = b.cast(b.op("select", [larger, z, a], "u64"), "i64")
    value = b.calc("sub", b.calc("sub", large, small, "i64"), borrow, "i64")
    negative = b.cmp("lt", value, b.const(0, "i64"))
    adjust = b.op("select", [negative, b.const(BASE, "i64"), b.const(0, "i64")], "i64")
    digit = b.cast(b.calc("add", value, adjust, "i64"), "u64")
    b.store(buf, where, digit)
    next_borrow = b.op("select", [negative, b.const(1, "i64"), b.const(0, "i64")], "i64")
    b.jump("sub_test", buf, t, sgn, b.calc("add", q, b.const(1)), next_borrow, larger)

    b = f.block("sub_finish", [("borrow", "i64")]); buf, t, sgn, borrow = (b.v[k] for k in (*keys, "borrow"))
    b.branch(b.cmp("eq", borrow, b.const(0, "i64")), "write_sign", (buf, t, sgn), "bad_borrow")

    b = f.block("clear_test", [("q", "usize")]); buf, t, sgn, q = (b.v[k] for k in (*keys, "q"))
    b.branch(b.cmp("lt", q, b.const(6)), "clear_step", (buf, t, sgn, q), "write_sign", (buf, t, sgn))

    b = f.block("clear_step", [("q", "usize")]); buf, t, sgn, q = (b.v[k] for k in (*keys, "q"))
    b.store(buf, location(b, t, q), b.const(0, "u64"))
    b.jump("clear_test", buf, t, sgn, b.calc("add", q, b.const(1)))

    b = f.block("write_sign"); buf, t, sgn = (b.v[k] for k in keys)
    b.store(buf, t, b.cast(sgn, "u64", "wrap")); b.ret(0)
    f.statuses([("success", 0), ("bad_carry", 1), ("bad_borrow", 2)])
    return f.finish()


def gram():
    f = Flow("pft_gram6", [("x", "readbuf"), ("buf", "mutbuf")])
    mk = [("m", "usize"), ("k", "usize")]
    row = mk + [("r", "usize")]
    col = row + [("j", "usize")]
    outer = col + [("t", "usize")]
    pair = col + [("ell", "usize"), ("t", "usize")]

    b = f.block("entry"); x, buf = b.v["x"], b.v["buf"]
    lx = b.op("buffer.len", [x], "usize"); lb = b.op("buffer.len", [buf], "usize")
    valid = b.op("bool.and", [b.cmp("ge", lx, b.const(16)), b.cmp("eq", lb, b.const(WORDS * 8))], "bool")
    b.branch(valid, "dimensions", (x, buf), "bad_length")

    b = f.block("dimensions"); x, buf = b.v["x"], b.v["buf"]
    m = b.cast(b.load(x, b.const(0)), "usize"); k = b.cast(b.load(x, b.const(1)), "usize")
    valid_m = b.op("bool.and", [b.cmp("ge", m, b.const(1)), b.cmp("le", m, b.const(32))], "bool")
    valid_k = b.op("bool.and", [b.cmp("ge", k, b.const(1)), b.cmp("le", k, b.const(33))], "bool")
    b.branch(b.op("bool.and", [valid_m, valid_k], "bool"), "exact_length", (x, buf, m, k), "bad_dimensions")

    b = f.block("exact_length", mk); x, buf, m, k = (b.v[name] for name in ("x", "buf", "m", "k"))
    n = b.calc("add", b.calc("add", b.const(2), m), b.calc("mul", m, k))
    length = b.op("buffer.len", [x], "usize")
    b.branch(b.cmp("eq", length, b.offset(n)), "validate_test", (x, buf, m, k, b.const(0)), "bad_length")

    b = f.block("validate_test", mk + [("q", "usize")])
    x, buf, m, k, q = (b.v[name] for name in ("x", "buf", "m", "k", "q"))
    n = b.calc("add", m, b.calc("mul", m, k))
    b.branch(b.cmp("lt", q, n), "validate_kind", (x, buf, m, k, q),
             "zero_test", (x, buf, m, k, b.const(0)))

    b = f.block("validate_kind", mk + [("q", "usize")])
    x, buf, m, k, q = (b.v[name] for name in ("x", "buf", "m", "k", "q"))
    b.branch(b.cmp("lt", q, m), "validate_weight", (x, buf, m, k, q),
             "validate_source", (x, buf, m, k, q))

    b = f.block("validate_weight", mk + [("q", "usize")])
    x, buf, m, k, q = (b.v[name] for name in ("x", "buf", "m", "k", "q"))
    n = b.load(x, b.at(2, q))
    b.branch(b.cmp("lt", n, b.const(1 << 52, "u64")), "validate_test",
             (x, buf, m, k, b.calc("add", q, b.const(1))), "bad_weight")

    b = f.block("validate_source", mk + [("q", "usize")])
    x, buf, m, k, q = (b.v[name] for name in ("x", "buf", "m", "k", "q"))
    z = b.cast(b.load(x, b.at(2, q)), "i64", "wrap")
    valid = b.op("bool.and", [b.cmp("gt", z, b.const(-(1 << 62), "i64")),
                              b.cmp("lt", z, b.const(1 << 62, "i64"))], "bool")
    b.branch(valid, "validate_test", (x, buf, m, k, b.calc("add", q, b.const(1))), "bad_source")

    b = f.block("zero_test", mk + [("q", "usize")])
    x, buf, m, k, q = (b.v[name] for name in ("x", "buf", "m", "k", "q"))
    b.branch(b.cmp("lt", q, b.const(WORDS)), "zero_write", (x, buf, m, k, q),
             "row_test", (x, buf, m, k, b.const(0)))

    b = f.block("zero_write", mk + [("q", "usize")])
    x, buf, m, k, q = (b.v[name] for name in ("x", "buf", "m", "k", "q"))
    b.store(buf, q, b.const(0, "u64")); b.jump("zero_test", x, buf, m, k, b.calc("add", q, b.const(1)))

    b = f.block("row_test", row); x, buf, m, k, r = (b.v[name] for name in ("x", "buf", "m", "k", "r"))
    b.branch(b.cmp("lt", r, m), "row_weight", (x, buf, m, k, r), "success")

    b = f.block("row_weight", row); x, buf, m, k, r = (b.v[name] for name in ("x", "buf", "m", "k", "r"))
    n = b.load(x, b.at(2, r)); low, high = b.low_high(n)
    b.store(buf, b.const(WEIGHT), low); b.store(buf, b.const(WEIGHT + 1), high)
    b.jump("col_test", x, buf, m, k, r, b.const(0))

    b = f.block("col_test", col); x, buf, m, k, r, j = (b.v[name] for name in ("x", "buf", "m", "k", "r", "j"))
    b.branch(b.cmp("lt", j, k), "col_prepare", (x, buf, m, k, r, j),
             "pair_outer", (x, buf, m, k, r, b.const(0), b.const(0)))

    b = f.block("col_prepare", col); x, buf, m, k, r, j = (b.v[name] for name in ("x", "buf", "m", "k", "r", "j"))
    index = b.calc("add", b.calc("add", b.const(2), m), b.calc("add", b.calc("mul", r, k), j))
    z = b.cast(b.load(x, index), "i64", "wrap"); negative = b.cmp("lt", z, b.const(0, "i64"))
    negated = b.op("int.neg.checked", [z], "i64")
    magnitude = b.cast(b.op("select", [negative, negated, z], "i64"), "u64")
    sign_nonzero = b.op("select", [negative, b.const(-1, "i64"), b.const(1, "i64")], "i64")
    sign = b.op("select", [b.cmp("eq", z, b.const(0, "i64")), b.const(0, "i64"), sign_nonzero], "i64")
    low, high = b.low_high(magnitude); abs_location = b.at(ABS, j, 2)
    b.store(buf, abs_location, low); b.store(buf, b.calc("add", abs_location, b.const(1)), high)
    b.store(buf, b.at(ROW_SIGN, j), b.cast(sign, "u64", "wrap"))
    status = b.call("gram_mul_offset", [buf, b.const(WEIGHT), abs_location, b.at(WEIGHTED, j, 4), b.const(2)])
    b.branch(b.cmp("eq", status, b.const(0, "u32")), "col_test",
             (x, buf, m, k, r, b.calc("add", j, b.const(1))), "internal_multiply", (status,))

    b = f.block("pair_outer", outer)
    x, buf, m, k, r, j, t = (b.v[name] for name in ("x", "buf", "m", "k", "r", "j", "t"))
    b.branch(b.cmp("lt", j, k), "pair_inner", (x, buf, m, k, r, j, j, t), "row_count", (x, buf, m, k, r, t))

    b = f.block("pair_inner", pair)
    x, buf, m, k, r, j, ell, t = (b.v[name] for name in ("x", "buf", "m", "k", "r", "j", "ell", "t"))
    b.branch(b.cmp("lt", ell, k), "pair_term", (x, buf, m, k, r, j, ell, t),
             "pair_outer", (x, buf, m, k, r, b.calc("add", j, b.const(1)), t))

    b = f.block("pair_term", pair)
    x, buf, m, k, r, j, ell, t = (b.v[name] for name in ("x", "buf", "m", "k", "r", "j", "ell", "t"))
    status = b.call("gram_mul_offset", [buf, b.at(WEIGHTED, j, 4), b.at(ABS, ell, 2), b.const(TERM), b.const(4)])
    b.branch(b.cmp("eq", status, b.const(0, "u32")), "pair_accumulate",
             (x, buf, m, k, r, j, ell, t), "internal_multiply", (status,))

    b = f.block("pair_accumulate", pair)
    x, buf, m, k, r, j, ell, t = (b.v[name] for name in ("x", "buf", "m", "k", "r", "j", "ell", "t"))
    sj = b.cast(b.load(buf, b.at(ROW_SIGN, j)), "i64", "wrap")
    sk = b.cast(b.load(buf, b.at(ROW_SIGN, ell)), "i64", "wrap")
    sign = b.calc("mul", sj, sk, "i64")
    status = b.call("gram_accumulate", [buf, t, sign])
    b.branch(b.cmp("eq", status, b.const(0, "u32")), "pair_inner",
             (x, buf, m, k, r, j, b.calc("add", ell, b.const(1)), b.calc("add", t, b.const(1))),
             "internal_accumulate", (status,))

    b = f.block("row_count", row + [("t", "usize")])
    x, buf, m, k, r, t = (b.v[name] for name in ("x", "buf", "m", "k", "r", "t"))
    expected = b.calc("div", b.calc("mul", k, b.calc("add", k, b.const(1))), b.const(2))
    b.branch(b.cmp("eq", t, expected), "row_test", (x, buf, m, k, b.calc("add", r, b.const(1))), "bad_count")

    for name, offset in (("internal_multiply", 100), ("internal_accumulate", 200)):
        b = f.block(name, [("status", "u32")], base=False)
        b.retvalue(b.calc("add", b.v["status"], b.const(offset, "u32"), "u32"))
    f.statuses([("success", 0), ("bad_length", 1), ("bad_dimensions", 2),
                ("bad_weight", 3), ("bad_source", 4), ("bad_count", 5)])
    return f.finish()


def document():
    return {"schema": "hepta.hia.program.v9", "module": "pft_full_gram6_v1",
            "functions": [multiplier(), accumulator(), gram()]}


if __name__ == "__main__":
    output = Path(__file__).with_name("gram6.core.json")
    data = document()
    raw = (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if output.exists():
        if output.read_bytes() != raw:
            raise ValueError("Core author differs from already retained source")
    else:
        output.write_bytes(raw)
    print(json.dumps({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "functions": [{"name": fn["name"], "blocks": len(fn["blocks"]),
                                     "operations": sum(len(b["ops"]) for b in fn["blocks"])}
                                    for fn in data["functions"]],
                      "HIA_verifier_calls": 0, "native_calls": 0}))
