"""Nonnegative affine recurrence with exact row-local division remainder."""

from ..fused_v1.core import op, const, names, block, jump, branch, load, store, function

Q = 1 << 24
S = 1 << 38


def core_program():
    p = [("coeff", "readbuf"), ("inputs", "readbuf"), ("state", "mutbuf"), ("carry", "mutbuf")]
    loop = p + [("row", "usize")]
    body = [const("forty", 40), const("eight", 8), const("one", 1),
            const("q", Q, "i64"), const("s", S, "i64"),
            op("int.mul.checked", ["row", "forty"], "base"),
            op("int.mul.checked", ["row", "eight"], "state_at")]
    for index, name in enumerate(("col0", "col1", "c0", "c1", "constant")):
        body += [const(name + "_offset", index * 8),
                 op("int.add.checked", ["base", name + "_offset"], name + "_at")]
        body += load("coeff", name + "_at", name, "usize" if index < 2 else "i64")
    body += [op("int.mul.checked", ["col0", "eight"], "x0_at"),
             op("int.mul.checked", ["col1", "eight"], "x1_at")]
    body += load("inputs", "x0_at", "x0", "i64") + load("inputs", "x1_at", "x1", "i64")
    body += load("carry", "state_at", "old_carry", "i64")
    body += [op("int.mul.checked", ["c0", "x0"], "p0", "i64"),
             op("int.mul.checked", ["c1", "x1"], "p1", "i64"),
             op("int.mul.checked", ["constant", "q"], "pconstant", "i64"),
             op("int.add.checked", ["p0", "p1"], "sum01", "i64"),
             op("int.add.checked", ["sum01", "pconstant"], "affine", "i64"),
             op("int.add.checked", ["affine", "old_carry"], "total", "i64"),
             op("int.div.checked", ["total", "s"], "next_state", "i64"),
             op("int.rem.checked", ["total", "s"], "next_carry", "i64")]
    body += store("state", "state_at", "next_state", "state_output")
    body += store("carry", "state_at", "next_carry", "carry_output")
    body += [op("int.add.checked", ["row", "one"], "next_row")]
    fn = function("positive_affine_carry_q38", p, [
        block("entry", p, [const("zero", 0)], jump("loop", names(p) + ["zero"])),
        block("loop", loop, [const("twenty", 20), op("compare.lt", ["row", "twenty"], "more", "bool")],
              branch("more", ("body", names(loop)), ("done", names(p)))),
        block("body", loop, body, jump("loop", names(p) + ["next_row"])),
        block("done", p, [const("ok", 0, "u32")], dict(op="ret", values=["ok"])),
    ])
    return dict(schema="hepta.hia.program.v9", module="hcsn_positive_affine_carry_q38_v2", functions=[fn])
