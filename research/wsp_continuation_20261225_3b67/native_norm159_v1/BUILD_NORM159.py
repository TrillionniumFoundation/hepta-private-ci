#!/usr/bin/env python3
"""Emit an integer-only exact norm/ball gate; no oracle or VM is executed."""
import hashlib
from pathlib import Path
import types

BASE_BYTES = 16108
BASE_SHA256 = "5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5"
MASK = (1 << 32) - 1
SIGN = 1 << 63
LIMBS = 132


def original_builder():
    path = Path(__file__).with_name("BASE_GENERATOR.py")
    raw = path.read_bytes()
    if len(raw) != BASE_BYTES or hashlib.sha256(raw).hexdigest() != BASE_SHA256:
        raise ValueError("original RN64 assembly scaffold identity")
    module = types.ModuleType("norm159_original_scaffold")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def addc(a, value, constant):
    return a.binary("int.add.checked", value, a.c(value[1], constant))


def shift(a, op, value, distance):
    return a.binary(op, value, a.c("u64", distance))


def offset(a, index):
    return a.binary("int.mul.checked", index, a.c("usize", 8))


def load_input(a, data, index):
    return a.call("load_word64", [data, offset(a, index)])


def load_work(a, work, index):
    return a.call("norm_load_mut64", [work, offset(a, index)])


def store_work(a, work, index, value):
    return a.op("u32", "call", [work, offset(a, index), value],
                function="norm_store_mut64")


def mut_load(a):
    data, start = a.function("norm_load_mut64", ["mutbuf", "usize"],
                             result="u64", effects="read,trap")
    value = a.c("u64", 0)
    for i in range(8):
        byte = a.op("u8", "buffer.load", [data, addc(a, start, i)])
        piece = shift(a, "int.shl.checked", a.cast("u64", byte), 8 * i)
        value = a.binary("bit.or", value, piece)
    a.ret(value)
    a.end()


def entry(a):
    data, work, output = a.function("exact_norm159_ball", ["readbuf", "mutbuf", "mutbuf"],
                                    result="u32", effects="read,write,trap")
    valid = a.cmp("eq", a.op("usize", "buffer.len", [data]), a.c("usize", 1280))
    valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [work]), a.c("usize", 2112)))
    valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [output]), a.c("usize", 8)))
    a.branch(valid, "finite_loop", [data, work, output, a.c("usize", 0)], "extent", [])
    row_types = ["readbuf", "mutbuf", "mutbuf", "usize"]
    data, work, output, index = a.block("finite_loop", row_types)
    a.branch(a.cmp("lt", index, a.c("usize", 160)), "finite_word",
             [data, work, output, index], "radius", [data, work, output])
    data, work, output, index = a.block("finite_word", row_types)
    word = load_input(a, data, index)
    exponent = a.binary("bit.and", shift(a, "int.shr.checked", word, 52), a.c("u64", 2047))
    a.branch(a.cmp("ne", exponent, a.c("u64", 2047)), "finite_loop",
             [data, work, output, addc(a, index, 1)], "nonfinite", [])
    data, work, output = a.block("radius", ["readbuf", "mutbuf", "mutbuf"])
    radius = load_input(a, data, a.c("usize", 159))
    positive = a.both(a.cmp("gt", radius, a.c("u64", 0)),
                      a.cmp("lt", radius, a.c("u64", SIGN)))
    a.branch(positive, "clear", [data, work, output, a.c("usize", 0)], "radius_domain", [])
    data, work, output, index = a.block("clear", row_types)
    a.branch(a.cmp("lt", index, a.c("usize", 264)), "clear_word",
             [data, work, output, index], "sum", [data, work, output, a.c("usize", 0)])
    data, work, output, index = a.block("clear_word", row_types)
    store_work(a, work, index, a.c("u64", 0))
    a.jump("clear", [data, work, output, addc(a, index, 1)])
    data, work, output, index = a.block("sum", row_types)
    a.branch(a.cmp("lt", index, a.c("usize", 160)), "square",
             [data, work, output, index], "compare", [work, output, a.c("usize", 132)])
    data, work, output, index = a.block("square", row_types)
    base = a.choose(a.cmp("eq", index, a.c("usize", 159)),
                    a.c("usize", 132), a.c("usize", 0))
    status = a.op("u32", "call", [work, base, load_input(a, data, index)],
                  function="norm_square_add")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "sum",
             [data, work, output, addc(a, index, 1)], "error", [status])
    work, output, remaining = a.block("compare", ["mutbuf", "mutbuf", "usize"])
    a.branch(a.cmp("gt", remaining, a.c("usize", 0)), "compare_word",
             [work, output, remaining], "write_result", [output, a.c("u64", 1)])
    work, output, remaining = a.block("compare_word", ["mutbuf", "mutbuf", "usize"])
    index = a.binary("int.sub.checked", remaining, a.c("usize", 1))
    left = load_work(a, work, index)
    right = load_work(a, work, addc(a, index, 132))
    less = a.choose(a.cmp("lt", left, right), a.c("u64", 1), a.c("u64", 0))
    a.branch(a.cmp("eq", left, right), "compare", [work, output, index],
             "write_result", [output, less])
    output, value = a.block("write_result", ["mutbuf", "u64"])
    store_work(a, output, a.c("usize", 0), value)
    a.ret(a.c("u32", 0))
    for label, status in (("extent", 3), ("nonfinite", 1), ("radius_domain", 4)):
        a.block(label)
        a.ret(a.c("u32", status))
    status, = a.block("error", ["u32"])
    a.ret(status)
    a.end()


def build():
    original = original_builder()
    a = original.Assembly()
    a.lines[0] = "hia-asm.v1 hepta.hia.program.v8 exact_f64_norm159_ball_v1"
    original.load_word(a)
    mut_load(a)
    mut_store(a)
    square_add(a)
    entry(a)
    return "\n".join(a.lines) + "\n"


def mut_store(a):
    data, start, value = a.function("norm_store_mut64", ["mutbuf", "usize", "u64"],
                                   result="u32", effects="write,trap")
    for i in range(8):
        byte = a.cast("u8", shift(a, "int.shr.checked", value, 8 * i), "wrap")
        a.lines.append("  _ = buffer.store(" + a.names([data, addc(a, start, i), byte]) + ")")
    a.ret(a.c("u32", 0))
    a.end()


def square_add(a):
    """Add one exact word square to array at base 0 or 132 (entry-enforced)."""
    work, base, word = a.function("norm_square_add", ["mutbuf", "usize", "u64"],
                                  result="u32", effects="read,write,trap")
    exponent = a.binary("bit.and", shift(a, "int.shr.checked", word, 52), a.c("u64", 2047))
    fraction = a.binary("bit.and", word, a.c("u64", (1 << 52) - 1))
    normal = a.cmp("ne", exponent, a.c("u64", 0))
    mantissa = a.binary("bit.or", fraction,
                        a.choose(normal, a.c("u64", 1 << 52), a.c("u64", 0)))
    effective = a.choose(normal, exponent, a.c("u64", 1))
    height = a.binary("int.sub.checked", effective, a.c("u64", 1))
    a.branch(a.cmp("eq", mantissa, a.c("u64", 0)), "done", [],
             "product", [work, base, mantissa, height])

    work, base, mantissa, height = a.block("product", ["mutbuf", "usize", "u64", "u64"])
    low = a.binary("bit.and", mantissa, a.c("u64", MASK))
    high = shift(a, "int.shr.checked", mantissa, 32)
    p00 = a.binary("int.mul.checked", low, low)
    p01 = a.binary("int.mul.checked", low, high)
    p11 = a.binary("int.mul.checked", high, high)
    cross = a.binary("int.add.checked", p01, p01)
    middle = a.binary("int.add.checked", shift(a, "int.shr.checked", p00, 32),
                      a.binary("bit.and", cross, a.c("u64", MASK)))
    product_low = a.binary("bit.or", a.binary("bit.and", p00, a.c("u64", MASK)),
                           shift(a, "int.shl.checked", a.binary("bit.and", middle, a.c("u64", MASK)), 32))
    product_high = a.binary("int.add.checked", p11, shift(a, "int.shr.checked", cross, 32))
    product_high = a.binary("int.add.checked", product_high, shift(a, "int.shr.checked", middle, 32))
    pieces = [a.binary("bit.and", product_low, a.c("u64", MASK)),
              shift(a, "int.shr.checked", product_low, 32),
              a.binary("bit.and", product_high, a.c("u64", MASK)),
              shift(a, "int.shr.checked", product_high, 32)]
    distance = a.binary("int.mul.checked", height, a.c("u64", 2))
    first = a.cast("usize", shift(a, "int.shr.checked", distance, 5))
    subshift = a.binary("bit.and", distance, a.c("u64", 31))
    complement = a.binary("int.sub.checked", a.c("u64", 32), subshift)
    digits = []
    for i in range(4):
        part = a.binary("bit.and", a.binary("int.shl.checked", pieces[i], subshift),
                        a.c("u64", MASK))
        if i:
            part = a.binary("bit.or", part,
                            a.binary("int.shr.checked", pieces[i - 1], complement))
        digits.append(part)
    digits.append(a.binary("int.shr.checked", pieces[3], complement))
    loop_types = ["mutbuf", "usize", "usize", "usize"] + ["u64"] * 6
    a.jump("digits", [work, base, first, first, a.c("u64", 0)] + digits)

    values = a.block("digits", loop_types)
    work, base, first, index, carry = values[:5]
    a.branch(a.cmp("lt", index, a.c("usize", LIMBS)), "digit", values,
             "carry_check", [carry])
    values = a.block("digit", loop_types)
    work, base, first, index, carry = values[:5]
    digits = values[5:]
    relative = a.binary("int.sub.checked", index, first)
    term = a.c("u64", 0)
    for i in range(5):
        term = a.choose(a.cmp("eq", relative, a.c("usize", i)), digits[i], term)
    actual_index = a.binary("int.add.checked", base, index)
    current = load_work(a, work, actual_index)
    a.branch(a.cmp("le", current, a.c("u64", MASK)), "add_digit",
             values + [term, actual_index, current], "internal", [])
    values = a.block("add_digit", loop_types + ["u64", "usize", "u64"])
    work, base, first, index, carry = values[:5]
    digits = values[5:10]
    term, actual_index, current = values[10:]
    total = a.binary("int.add.checked", a.binary("int.add.checked", current, term), carry)
    store_work(a, work, actual_index, a.binary("bit.and", total, a.c("u64", MASK)))
    next_carry = shift(a, "int.shr.checked", total, 32)
    a.jump("digits", [work, base, first, addc(a, index, 1), next_carry] + digits)
    carry, = a.block("carry_check", ["u64"])
    a.branch(a.cmp("eq", carry, a.c("u64", 0)), "done", [], "internal", [])
    a.block("internal")
    a.ret(a.c("u32", 2))
    a.block("done")
    a.ret(a.c("u32", 0))
    a.end()


if __name__ == "__main__":
    with Path(__file__).with_name("NORM159.hia").open("x") as stream:
        stream.write(build())
