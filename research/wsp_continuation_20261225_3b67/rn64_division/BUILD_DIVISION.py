#!/usr/bin/env python3
"""Emit a finite binary64 division primitive using bounded integer HIA.
The unchanged project's RN64 generator supplies only assembly, jam, pack and
byte I/O scaffolding. This emitter performs no numeric qualification.
"""
import hashlib
import importlib.util
from pathlib import Path

BASE_PIN = {"bytes": 16108, "sha256": "5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5"}


def original_generator():
    path = Path(__file__).with_name("BASE_GENERATOR.py")
    raw = path.read_bytes()
    assert {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} == BASE_PIN
    spec = importlib.util.spec_from_file_location("frozen_rn64_scaffold", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def division_word(a, b):
    x, y = a.function("f64_div_word", ["u64", "u64"])
    ex, ea, ma = b.decode(a, x)
    ey, eb, mb = b.decode(a, y)
    finite = a.both(a.cmp("ne", ex, a.c("u64", 2047)),
                    a.cmp("ne", ey, a.c("u64", 2047)))
    sign = a.binary("int.shr.checked", a.binary("bit.xor", x, y), a.c("u64", 63))
    a.branch(finite, "finite", [sign, ea, ma, eb, mb], "invalid", [])
    sign, ea, ma, eb, mb = a.block("finite", ["u64"] * 5)
    a.branch(a.cmp("eq", mb, a.c("u64", 0)), "zero_denominator", [ma],
             "numerator", [sign, ea, ma, eb, mb])
    ma, = a.block("zero_denominator", ["u64"])
    a.branch(a.cmp("eq", ma, a.c("u64", 0)), "invalid", [], "division_by_zero", [])
    sign, ea, ma, eb, mb = a.block("numerator", ["u64"] * 5)
    a.branch(a.cmp("eq", ma, a.c("u64", 0)), "zero", [sign],
             "normal_a", [sign, a.cast("i32", ea), ma, a.cast("i32", eb), mb])
    sign, = a.block("zero", ["u64"])
    a.ret(a.binary("int.shl.checked", sign, a.c("u64", 63)))
    normalized_types = ["u64", "i32", "u64", "i32", "u64"]
    sign, ea, ma, eb, mb = a.block("normal_a", normalized_types)
    a.branch(a.cmp("lt", ma, a.c("u64", 1 << 52)), "step_a", [sign, ea, ma, eb, mb],
             "normal_b", [sign, ea, ma, eb, mb])
    sign, ea, ma, eb, mb = a.block("step_a", normalized_types)
    a.jump("normal_a", [sign, a.binary("int.sub.checked", ea, a.c("i32", 1)),
                        a.binary("int.shl.checked", ma, a.c("u64", 1)), eb, mb])
    sign, ea, ma, eb, mb = a.block("normal_b", normalized_types)
    a.branch(a.cmp("lt", mb, a.c("u64", 1 << 52)), "step_b", [sign, ea, ma, eb, mb],
             "prepare", [sign, ea, ma, eb, mb])
    sign, ea, ma, eb, mb = a.block("step_b", normalized_types)
    a.jump("normal_b", [sign, ea, ma,
                        a.binary("int.sub.checked", eb, a.c("i32", 1)),
                        a.binary("int.shl.checked", mb, a.c("u64", 1))])
    sign, ea, ma, eb, mb = a.block("prepare", normalized_types)
    below = a.cmp("lt", ma, mb)
    numerator = a.choose(below, a.binary("int.shl.checked", ma, a.c("u64", 1)), ma)
    exponent = a.binary("int.add.checked", a.binary("int.sub.checked", ea, eb), a.c("i32", 1023))
    exponent = a.binary("int.sub.checked", exponent, a.choose(below, a.c("i32", 1), a.c("i32", 0)))
    remainder = a.binary("int.sub.checked", numerator, mb)
    loop_types = ["u64", "i32", "u64", "u64", "u64", "u32"]
    a.jump("quotient_loop", [sign, exponent, mb, a.c("u64", 1), remainder, a.c("u32", 0)])
    sign, exponent, denominator, quotient, remainder, index = a.block("quotient_loop", loop_types)
    a.branch(a.cmp("lt", index, a.c("u32", 54)), "quotient_step",
             [sign, exponent, denominator, quotient, remainder, index], "pack",
             [sign, exponent, quotient, remainder])
    sign, exponent, denominator, quotient, remainder, index = a.block("quotient_step", loop_types)
    twice = a.binary("int.shl.checked", remainder, a.c("u64", 1))
    bit = a.cmp("ge", twice, denominator)
    subtractor = a.choose(bit, denominator, a.c("u64", 0))
    remainder = a.binary("int.sub.checked", twice, subtractor)
    quotient = a.binary("bit.or", a.binary("int.shl.checked", quotient, a.c("u64", 1)),
                        a.choose(bit, a.c("u64", 1), a.c("u64", 0)))
    a.jump("quotient_loop", [sign, exponent, denominator, quotient, remainder,
                             a.binary("int.add.checked", index, a.c("u32", 1))])
    sign, exponent, quotient, remainder = a.block("pack", ["u64", "i32", "u64", "u64"])
    sticky = a.choose(a.cmp("ne", remainder, a.c("u64", 0)), a.c("u64", 1), a.c("u64", 0))
    extended = a.binary("bit.or", a.binary("int.shl.checked", quotient, a.c("u64", 1)), sticky)
    a.ret(a.call("round_pack64", [sign, exponent, extended]))
    a.error("invalid", 1)
    a.error("division_by_zero", 4)
    a.end()


def division_entry(a, b):
    data, output = a.function("f64_div_rne", ["readbuf", "mutbuf"],
                              result="u32", effects="read,write,trap")
    valid = a.both(a.cmp("eq", a.op("usize", "buffer.len", [data]), a.c("usize", 16)),
                   a.cmp("eq", a.op("usize", "buffer.len", [output]), a.c("usize", 8)))
    a.branch(valid, "compute", [data, output], "extent", [])
    data, output = a.block("compute", ["readbuf", "mutbuf"])
    left = a.call("load_word64", [data, a.c("usize", 0)])
    right = a.call("load_word64", [data, a.c("usize", 8)])
    result = a.call("f64_div_word", [left, right])
    a.branch(b.numeric_ok(a, result), "success", [output, result], "error", [result])
    output, result = a.block("success", ["mutbuf", "u64"])
    b.store_word(a, output, result)
    a.ret(a.c("u32", 0))
    result, = a.block("error", ["u64"])
    # Explicit status4 mapping. The earlier scalar '&3' decoder is not used.
    invalid = a.cmp("eq", result, a.c("u64", 0x7ff8000000000001))
    overflow = a.cmp("eq", result, a.c("u64", 0x7ff8000000000002))
    zero_divisor = a.cmp("eq", result, a.c("u64", 0x7ff8000000000004))
    status = a.choose(invalid, a.c("u32", 1),
             a.choose(overflow, a.c("u32", 2),
             a.choose(zero_divisor, a.c("u32", 4), a.c("u32", 1))))
    a.ret(status)
    a.block("extent")
    a.ret(a.c("u32", 3))
    a.end()


def build():
    b = original_generator()
    a = b.Assembly()
    a.lines[0] = "hia-asm.v1 hepta.hia.program.v8 restricted_rn_binary64_division_v1"
    for emitter in (b.jam, b.pack, b.load_word):
        emitter(a)
    division_word(a, b)
    division_entry(a, b)
    return "\n".join(a.lines) + "\n"


if __name__ == "__main__":
    with Path(__file__).with_name("PRIMITIVES_DIVISION.hia").open("x") as stream:
        stream.write(build())
