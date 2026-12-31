"""Generate a bounded binary long-division kernel; no floating operations."""
from pathlib import Path

from ..numeric_belief_native_20261231.build_bayes_q30 import Function, vals


def offset(f, base, index, width=4):
    return f.calc("add", base, f.calc("mul", index, f.const("usize", width), "usize"), "usize")


def word_load(name, kind):
    f = Function(name, "s:"+kind+" p:usize", "u32", "read,trap")
    v = f.args
    word = f.const("u32", 0)
    for i in range(4):
        position = f.calc("add", v["p"], f.const("usize", i), "usize")
        byte = f.cast("u32", f.op("u8", "buffer.load", v["s"], position))
        shifted = f.calc("shl", byte, f.const("u32", 8*i), "u32")
        word = f.op("u32", "bit.or", word, shifted)
    f.ret(word)
    return f.text()


def word_store():
    f = Function("store32", "s:mutbuf p:usize w:u32", "u32", "write,trap")
    v = f.args
    for i in range(4):
        position = f.calc("add", v["p"], f.const("usize", i), "usize")
        byte = f.cast("u8", f.calc("shr", v["w"], f.const("u32", 8*i), "u32"))
        f.lines.append("  _ = buffer.store("+v["s"]+","+position+","+byte+")")
    f.ret(f.const("u32", 0))
    return f.text()


def kernel():
    f = Function("exact_project_q30", "c:readbuf s:mutbuf", "u32", "read,write,trap")
    v = f.args
    cn = f.op("usize", "buffer.len", v["c"])
    sn = f.op("usize", "buffer.len", v["s"])
    f.branch(f.all(f.cmp("ge", cn, f.const("usize", 16)),
                  f.cmp("ge", sn, f.const("usize", 16))),
             "header", vals(v, "c s")+[cn, sn], "error10")
    v = f.block("header", "c:readbuf s:mutbuf cn:usize sn:usize")
    def load(which, at):
        return f.call("load32ro" if which == "c" else "load32rw", "u32",
                      v[which], f.const("usize", at))
    cm, k, l, cursor = [load("c", i) for i in (0, 4, 8, 12)]
    sm, sk, sl, scursor = [load("s", i) for i in (0, 4, 8, 12)]
    valid = f.all(f.cmp("eq", cm, f.const("u32", int.from_bytes(b"EIS1", "little"))),
                  f.cmp("eq", sm, f.const("u32", int.from_bytes(b"EIP1", "little"))),
                  f.cmp("eq", k, sk), f.cmp("eq", l, sl), f.cmp("eq", cursor, scursor),
                  f.cmp("ge", k, f.const("u32", 1)), f.cmp("le", k, f.const("u32", 64)),
                  f.cmp("ge", l, f.const("u32", 2)), f.cmp("le", l, f.const("u32", 1023)))
    f.branch(valid, "extent", vals(v, "c s")+[f.cast("usize", k), f.cast("usize", l)]+vals(v, "cn sn"), "error10")
    fields = "c:readbuf s:mutbuf k:usize l:usize"
    names = "c s k l"
    v = f.block("extent", fields+" cn:usize sn:usize")
    n = f.calc("mul", v["k"], f.const("usize", 2), "usize")
    a = f.calc("add", v["l"], f.const("usize", 1), "usize")
    tp = offset(f, f.const("usize", 16), n)
    rp = offset(f, tp, a)
    expected_input = offset(f, f.const("usize", 16), f.calc("mul", n, v["l"], "usize"))
    expected_output = offset(f, rp, a)
    f.branch(f.all(f.cmp("eq", v["cn"], expected_input), f.cmp("eq", v["sn"], expected_output)),
             "positive_components", vals(v, names)+[n, a, tp, rp, f.const("usize", 0)], "error10")
    fields += " n:usize a:usize tp:usize rp:usize"
    names += " n a tp rp"
    v = f.block("positive_components", fields+" j:usize")
    f.branch(f.cmp("lt", v["j"], v["n"]), "positive_limbs", vals(v, names+" j")+[f.const("usize", 0), f.const("u32", 0)],
             "zero_total", vals(v, names)+[f.const("usize", 0)])
    v = f.block("positive_limbs", fields+" j:usize i:usize seen:u32")
    f.branch(f.cmp("lt", v["i"], v["l"]), "positive_word", vals(v, names+" j i seen"),
             "positive_check", vals(v, names+" j seen"))
    v = f.block("positive_word", fields+" j:usize i:usize seen:u32")
    index = f.calc("add", f.calc("mul", v["j"], v["l"], "usize"), v["i"], "usize")
    word = f.call("load32ro", "u32", v["c"], offset(f, f.const("usize", 16), index))
    seen = f.op("u32", "bit.or", v["seen"], word)
    f.jump("positive_limbs", vals(v, names+" j")+[f.calc("add", v["i"], f.const("usize", 1), "usize"), seen])
    v = f.block("positive_check", fields+" j:usize seen:u32")
    f.branch(f.cmp("gt", v["seen"], f.const("u32", 0)), "positive_components",
             vals(v, names)+[f.calc("add", v["j"], f.const("usize", 1), "usize")], "error12")
    # All rejecting branches precede this first mutable write.
    v = f.block("zero_total", fields+" i:usize")
    f.branch(f.cmp("lt", v["i"], v["a"]), "zero_total_word", vals(v, names+" i"),
             "sum_components", vals(v, names)+[f.const("usize", 0)])
    v = f.block("zero_total_word", fields+" i:usize")
    f.call("store32", "u32", v["s"], offset(f, v["tp"], v["i"]), f.const("u32", 0))
    f.jump("zero_total", vals(v, names)+[f.calc("add", v["i"], f.const("usize", 1), "usize")])
    v = f.block("sum_components", fields+" j:usize")
    f.branch(f.cmp("lt", v["j"], v["n"]), "sum_limbs", vals(v, names+" j")+[f.const("usize", 0), f.const("u64", 0)],
             "divide_components", vals(v, names)+[f.const("usize", 0)])
    v = f.block("sum_limbs", fields+" j:usize i:usize carry:u64")
    f.branch(f.cmp("lt", v["i"], v["l"]), "sum_word", vals(v, names+" j i carry"),
             "sum_top", vals(v, names+" j carry"))
    v = f.block("sum_word", fields+" j:usize i:usize carry:u64")
    index = f.calc("add", f.calc("mul", v["j"], v["l"], "usize"), v["i"], "usize")
    mass = f.cast("u64", f.call("load32ro", "u32", v["c"], offset(f, f.const("usize", 16), index)))
    p = offset(f, v["tp"], v["i"])
    total = f.cast("u64", f.call("load32rw", "u32", v["s"], p))
    value = f.calc("add", f.calc("add", mass, total), v["carry"])
    f.call("store32", "u32", v["s"], p, f.cast("u32", value))
    f.jump("sum_limbs", vals(v, names+" j")+[f.calc("add", v["i"], f.const("usize", 1), "usize"),
               f.calc("shr", value, f.const("u64", 32))])
    v = f.block("sum_top", fields+" j:usize carry:u64")
    p = offset(f, v["tp"], v["l"])
    top = f.cast("u64", f.call("load32rw", "u32", v["s"], p))
    f.call("store32", "u32", v["s"], p, f.cast("u32", f.calc("add", top, v["carry"])))
    f.jump("sum_components", vals(v, names)+[f.calc("add", v["j"], f.const("usize", 1), "usize")])
    v = f.block("divide_components", fields+" j:usize")
    f.branch(f.cmp("lt", v["j"], v["n"]), "copy_remainder", vals(v, names+" j")+[f.const("usize", 0)],
             "clear_scratch", vals(v, names)+[f.const("usize", 0)])
    v = f.block("copy_remainder", fields+" j:usize i:usize")
    f.branch(f.cmp("lt", v["i"], v["l"]), "copy_word", vals(v, names+" j i"), "copy_top", vals(v, names+" j"))
    v = f.block("copy_word", fields+" j:usize i:usize")
    index = f.calc("add", f.calc("mul", v["j"], v["l"], "usize"), v["i"], "usize")
    word = f.call("load32ro", "u32", v["c"], offset(f, f.const("usize", 16), index))
    f.call("store32", "u32", v["s"], offset(f, v["rp"], v["i"]), word)
    f.jump("copy_remainder", vals(v, names+" j")+[f.calc("add", v["i"], f.const("usize", 1), "usize")])
    v = f.block("copy_top", fields+" j:usize")
    f.call("store32", "u32", v["s"], offset(f, v["rp"], v["l"]), f.const("u32", 0))
    f.jump("rounds", vals(v, names+" j")+[f.const("u32", 0), f.const("u32", 0)])
    round_fields = fields+" j:usize q:u32 round:u32"
    round_names = names+" j q round"
    v = f.block("rounds", round_fields)
    f.branch(f.cmp("lt", v["round"], f.const("u32", 30)), "shift_limbs",
             vals(v, round_names)+[f.const("usize", 0), f.const("u64", 0)], "write_quotient", vals(v, names+" j q"))
    v = f.block("shift_limbs", round_fields+" i:usize carry:u64")
    f.branch(f.cmp("lt", v["i"], v["a"]), "shift_word", vals(v, round_names+" i carry"),
             "compare_limbs", vals(v, round_names)+[v["a"]])
    v = f.block("shift_word", round_fields+" i:usize carry:u64")
    p = offset(f, v["rp"], v["i"])
    old = f.cast("u64", f.call("load32rw", "u32", v["s"], p))
    shifted = f.calc("add", f.calc("mul", old, f.const("u64", 2)), v["carry"])
    f.call("store32", "u32", v["s"], p, f.cast("u32", shifted))
    f.jump("shift_limbs", vals(v, round_names)+[f.calc("add", v["i"], f.const("usize", 1), "usize"),
               f.calc("shr", shifted, f.const("u64", 32))])
    v = f.block("compare_limbs", round_fields+" i:usize")
    f.branch(f.cmp("gt", v["i"], f.const("usize", 0)), "compare_word", vals(v, round_names+" i"),
             "subtract_limbs", vals(v, round_names)+[f.const("usize", 0), f.const("u64", 0)])
    v = f.block("compare_word", round_fields+" i:usize")
    index = f.calc("sub", v["i"], f.const("usize", 1), "usize")
    rem = f.call("load32rw", "u32", v["s"], offset(f, v["rp"], index))
    total = f.call("load32rw", "u32", v["s"], offset(f, v["tp"], index))
    f.branch(f.cmp("eq", rem, total), "compare_limbs", vals(v, round_names)+[index],
             "compare_decide", vals(v, round_names)+[rem, total])
    v = f.block("compare_decide", round_fields+" rem:u32 total:u32")
    f.branch(f.cmp("gt", v["rem"], v["total"]), "subtract_limbs", vals(v, round_names)+[f.const("usize", 0), f.const("u64", 0)],
             "finish_round", vals(v, round_names)+[f.const("u32", 0)])
    v = f.block("subtract_limbs", round_fields+" i:usize borrow:u64")
    f.branch(f.cmp("lt", v["i"], v["a"]), "subtract_word", vals(v, round_names+" i borrow"),
             "finish_round", vals(v, round_names)+[f.const("u32", 1)])
    v = f.block("subtract_word", round_fields+" i:usize borrow:u64")
    p = offset(f, v["rp"], v["i"])
    rem = f.cast("u64", f.call("load32rw", "u32", v["s"], p))
    total = f.cast("u64", f.call("load32rw", "u32", v["s"], offset(f, v["tp"], v["i"])))
    difference = f.calc("sub", f.calc("sub", f.calc("add", f.const("u64", 1 << 32), rem), total), v["borrow"])
    f.call("store32", "u32", v["s"], p, f.cast("u32", difference))
    borrow = f.calc("sub", f.const("u64", 1), f.calc("shr", difference, f.const("u64", 32)))
    f.jump("subtract_limbs", vals(v, round_names)+[f.calc("add", v["i"], f.const("usize", 1), "usize"), borrow])
    v = f.block("finish_round", round_fields+" bit:u32")
    q = f.calc("add", f.calc("mul", v["q"], f.const("u32", 2), "u32"), v["bit"], "u32")
    f.jump("rounds", vals(v, names+" j")+[q, f.calc("add", v["round"], f.const("u32", 1), "u32")])
    v = f.block("write_quotient", fields+" j:usize q:u32")
    f.call("store32", "u32", v["s"], offset(f, f.const("usize", 16), v["j"]), v["q"])
    f.jump("divide_components", vals(v, names)+[f.calc("add", v["j"], f.const("usize", 1), "usize")])
    v = f.block("clear_scratch", fields+" i:usize")
    count = f.calc("mul", v["a"], f.const("usize", 2), "usize")
    f.branch(f.cmp("lt", v["i"], count), "clear_word", vals(v, names+" i"), "finish")
    v = f.block("clear_word", fields+" i:usize")
    f.call("store32", "u32", v["s"], offset(f, v["tp"], v["i"]), f.const("u32", 0))
    f.jump("clear_scratch", vals(v, names)+[f.calc("add", v["i"], f.const("usize", 1), "usize")])
    f.block("finish")
    f.ret(f.const("u32", 0))
    for code in (10, 12):
        f.block("error"+str(code))
        f.ret(f.const("u32", code))
    return f.text()


def source():
    return ("hia-asm.v1 hepta.hia.program.v8 exact_integer_projection_v1\n"+
            word_load("load32ro", "readbuf")+word_load("load32rw", "mutbuf")+word_store()+kernel())


if __name__ == "__main__":
    path = Path(__file__).with_name("exact_project_q30.hepta")
    text = source()
    if path.exists() and path.read_text() != text:
        raise ValueError("different generated source already exists")
    path.write_text(text)
