#!/usr/bin/env python3
"""Append one atomic-output B-only wrapper; text generation, no numeric execution."""
import importlib.util
from pathlib import Path


def build(prefix, assembly_source):
    spec = importlib.util.spec_from_file_location("frozen_rn_text_emitter", assembly_source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    a = module.Assembly()
    a.lines = []
    a.number = 1000
    data, output = a.function("act2_b2_rne", ["readbuf", "mutbuf"], result="u32", effects="read,write,trap")
    in_size = a.op("usize", "buffer.len", [data])
    out_size = a.op("usize", "buffer.len", [output])
    valid = a.both(a.cmp("eq", in_size, a.c("usize", 20)), a.cmp("eq", out_size, a.c("usize", 8)))
    a.branch(valid, "read", [data, output], "extent", [])
    data, output = a.block("read", ["readbuf", "mutbuf"])
    values = [a.op("u32", "call", [data, a.c("usize", offset)], function="load_word32")
              for offset in (0, 4, 8, 12, 16)]
    base0, base1, t, b0, b1 = values
    product0 = a.call("f32_mul_rne", [b0, t])
    status = a.binary("int.shr.checked", product0, a.c("u64", 32))
    a.branch(a.cmp("eq", status, a.c("u64", 0)), "add0",
             [output, base0, base1, t, b1, a.cast("u32", product0, "wrap")], "error", [product0])
    output, base0, base1, t, b1, product0 = a.block("add0", ["mutbuf", "u32", "u32", "u32", "u32", "u32"])
    total0 = a.call("f32_add_rne", [base0, product0])
    status = a.binary("int.shr.checked", total0, a.c("u64", 32))
    a.branch(a.cmp("eq", status, a.c("u64", 0)), "mul1",
             [output, base1, t, b1, a.cast("u32", total0, "wrap")], "error", [total0])
    output, base1, t, b1, total0 = a.block("mul1", ["mutbuf", "u32", "u32", "u32", "u32"])
    product1 = a.call("f32_mul_rne", [b1, t])
    status = a.binary("int.shr.checked", product1, a.c("u64", 32))
    a.branch(a.cmp("eq", status, a.c("u64", 0)), "add1",
             [output, base1, total0, a.cast("u32", product1, "wrap")], "error", [product1])
    output, base1, total0, product1 = a.block("add1", ["mutbuf", "u32", "u32", "u32"])
    total1 = a.call("f32_add_rne", [base1, product1])
    status = a.binary("int.shr.checked", total1, a.c("u64", 32))
    a.branch(a.cmp("eq", status, a.c("u64", 0)), "done",
             [output, total0, a.cast("u32", total1, "wrap")], "error", [total1])
    output, total0, total1 = a.block("done", ["mutbuf", "u32", "u32"])
    for channel, word in enumerate((total0, total1)):
        for index in range(4):
            part = a.binary("int.shr.checked", word, a.c("u32", index * 8))
            byte = a.cast("u8", part, "wrap")
            offset = a.c("usize", channel * 4 + index)
            a.lines.append("  _ = buffer.store(" + a.names([output, offset, byte]) + ")")
    a.ret(a.c("u32", 0))
    error, = a.block("error", ["u64"])
    a.ret(a.cast("u32", a.binary("int.shr.checked", error, a.c("u64", 32))))
    a.block("extent")
    a.ret(a.c("u32", 3))
    a.end()
    if not prefix.endswith("\n"):
        raise ValueError("frozen primitive prefix needs its original final newline")
    return prefix + "\n" + "\n".join(a.lines) + "\n"


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    value = build((here / "reference/PRIMITIVES.hia").read_text(), here / "reference/BUILD_HIA.py")
    with (here / "B2_PROGRAM.hia").open("x") as stream:
        stream.write(value)
