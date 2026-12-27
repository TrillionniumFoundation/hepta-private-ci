#!/usr/bin/env python3
"""Emit exact old/new bias distance; no cases, oracle, Core or native execute."""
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
        raise ValueError("original RN64 source assembly scaffold identity")
    module = types.ModuleType("bias3_original_scaffold")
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
    return a.call("distance_load_mut64", [work, offset(a, index)])


def store_work(a, work, index, value):
    return a.op("u32", "call", [work, offset(a, index), value],
                function="distance_store_mut64")


def mut_load(a):
    data, start = a.function("distance_load_mut64", ["mutbuf", "usize"],
                            result="u64", effects="read,trap")
    value = a.c("u64", 0)
    for i in range(8):
        byte = a.op("u8", "buffer.load", [data, addc(a, start, i)])
        part = shift(a, "int.shl.checked", a.cast("u64", byte), 8 * i)
        value = a.binary("bit.or", value, part)
    a.ret(value)
    a.end()


def mut_store(a):
    data, start, value = a.function("distance_store_mut64", ["mutbuf", "usize", "u64"],
                                   result="u32", effects="write,trap")
    for i in range(8):
        byte = a.cast("u8", shift(a, "int.shr.checked", value, 8 * i), "wrap")
        a.lines.append("  _ = buffer.store(" + a.names([data, addc(a, start, i), byte]) + ")")
    a.ret(a.c("u32", 0))
    a.end()


def decode_magnitude(a, word):
    exponent = a.binary("bit.and", shift(a, "int.shr.checked", word, 52), a.c("u64", 2047))
    fraction = a.binary("bit.and", word, a.c("u64", (1 << 52) - 1))
    normal = a.cmp("ne", exponent, a.c("u64", 0))
    mantissa = a.binary("bit.or", fraction,
                        a.choose(normal, a.c("u64", 1 << 52), a.c("u64", 0)))
    effective = a.choose(normal, exponent, a.c("u64", 1))
    height = a.binary("int.sub.checked", effective, a.c("u64", 1))
    return mantissa, height


def product_add(a):
    """Entry-enforced finite words, base in {0,132,264}, twice in {0,1}."""
    work, base, left, right, twice = a.function("distance_product_add",
        ["mutbuf", "usize", "u64", "u64", "u64"], result="u32", effects="read,write,trap")
    ml, hl = decode_magnitude(a, left)
    mr, hr = decode_magnitude(a, right)
    zero = a.either(a.cmp("eq", ml, a.c("u64", 0)), a.cmp("eq", mr, a.c("u64", 0)))
    distance = a.binary("int.add.checked", a.binary("int.add.checked", hl, hr), twice)
    a.branch(zero, "done", [], "product", [work, base, ml, mr, distance])

    work, base, ml, mr, distance = a.block("product", ["mutbuf", "usize", "u64", "u64", "u64"])
    al = a.binary("bit.and", ml, a.c("u64", MASK))
    ah = shift(a, "int.shr.checked", ml, 32)
    bl = a.binary("bit.and", mr, a.c("u64", MASK))
    bh = shift(a, "int.shr.checked", mr, 32)
    p00 = a.binary("int.mul.checked", al, bl)
    p01 = a.binary("int.mul.checked", al, bh)
    p10 = a.binary("int.mul.checked", ah, bl)
    p11 = a.binary("int.mul.checked", ah, bh)
    cross = a.binary("int.add.checked", p01, p10)
    middle = a.binary("int.add.checked", shift(a, "int.shr.checked", p00, 32),
                      a.binary("bit.and", cross, a.c("u64", MASK)))
    lo = a.binary("bit.or", a.binary("bit.and", p00, a.c("u64", MASK)),
                   shift(a, "int.shl.checked", a.binary("bit.and", middle, a.c("u64", MASK)), 32))
    hi = a.binary("int.add.checked", p11, shift(a, "int.shr.checked", cross, 32))
    hi = a.binary("int.add.checked", hi, shift(a, "int.shr.checked", middle, 32))
    pieces = [a.binary("bit.and", lo, a.c("u64", MASK)), shift(a, "int.shr.checked", lo, 32),
              a.binary("bit.and", hi, a.c("u64", MASK)), shift(a, "int.shr.checked", hi, 32)]
    first = a.cast("usize", shift(a, "int.shr.checked", distance, 5))
    subshift = a.binary("bit.and", distance, a.c("u64", 31))
    complement = a.binary("int.sub.checked", a.c("u64", 32), subshift)
    digits = []
    for i in range(4):
        part = a.binary("bit.and", a.binary("int.shl.checked", pieces[i], subshift), a.c("u64", MASK))
        if i:
            part = a.binary("bit.or", part, a.binary("int.shr.checked", pieces[i - 1], complement))
        digits.append(part)
    digits.append(a.binary("int.shr.checked", pieces[3], complement))
    types_ = ["mutbuf", "usize", "usize", "usize"] + ["u64"] * 6
    a.jump("digits", [work, base, first, first, a.c("u64", 0)] + digits)

    values = a.block("digits", types_)
    work, base, first, index, carry = values[:5]
    a.branch(a.cmp("lt", index, a.c("usize", LIMBS)), "digit", values, "carry_check", [carry])
    values = a.block("digit", types_)
    work, base, first, index, carry = values[:5]
    digits = values[5:]
    relative = a.binary("int.sub.checked", index, first)
    term = a.c("u64", 0)
    for i in range(5):
        term = a.choose(a.cmp("eq", relative, a.c("usize", i)), digits[i], term)
    actual = a.binary("int.add.checked", base, index)
    current = load_work(a, work, actual)
    a.branch(a.cmp("le", current, a.c("u64", MASK)), "add_digit",
             values + [term, actual, current], "internal", [])
    values = a.block("add_digit", types_ + ["u64", "usize", "u64"])
    work, base, first, index, carry = values[:5]
    digits = values[5:10]
    term, actual, current = values[10:]
    total = a.binary("int.add.checked", a.binary("int.add.checked", current, term), carry)
    store_work(a, work, actual, a.binary("bit.and", total, a.c("u64", MASK)))
    a.jump("digits", [work, base, first, addc(a, index, 1), shift(a, "int.shr.checked", total, 32)] + digits)
    carry, = a.block("carry_check", ["u64"])
    a.branch(a.cmp("eq", carry, a.c("u64", 0)), "done", [], "internal", [])
    a.block("internal")
    a.ret(a.c("u32", 2))
    a.block("done")
    a.ret(a.c("u32", 0))
    a.end()


def entry(a):
    data, work, output = a.function("exact_bias3_distance_ball", ["readbuf", "mutbuf", "mutbuf"],
                                    result="u32", effects="read,write,trap")
    valid = a.cmp("eq", a.op("usize", "buffer.len", [data]), a.c("usize", 56))
    valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [work]), a.c("usize", 3168)))
    valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [output]), a.c("usize", 8)))
    row_types = ["readbuf", "mutbuf", "mutbuf", "usize"]
    pair_types = row_types + ["u64", "u64"]
    a.branch(valid, "finite_loop", [data, work, output, a.c("usize", 0)], "extent", [])
    data, work, output, index = a.block("finite_loop", row_types)
    a.branch(a.cmp("lt", index, a.c("usize", 7)), "finite_word", [data, work, output, index],
             "radius", [data, work, output])
    data, work, output, index = a.block("finite_word", row_types)
    word = load_input(a, data, index)
    exponent = a.binary("bit.and", shift(a, "int.shr.checked", word, 52), a.c("u64", 2047))
    a.branch(a.cmp("ne", exponent, a.c("u64", 2047)), "finite_loop",
             [data, work, output, addc(a, index, 1)], "nonfinite", [])
    data, work, output = a.block("radius", ["readbuf", "mutbuf", "mutbuf"])
    radius = load_input(a, data, a.c("usize", 6))
    # New API: canonical +0 is a valid radius; -0 is deliberately refused.
    a.branch(a.cmp("lt", radius, a.c("u64", SIGN)), "clear",
             [data, work, output, a.c("usize", 0)], "radius_domain", [])
    data, work, output, index = a.block("clear", row_types)
    a.branch(a.cmp("lt", index, a.c("usize", 396)), "clear_word", [data, work, output, index],
             "pair_loop", [data, work, output, a.c("usize", 0)])
    data, work, output, index = a.block("clear_word", row_types)
    store_work(a, work, index, a.c("u64", 0))
    a.jump("clear", [data, work, output, addc(a, index, 1)])

    data, work, output, index = a.block("pair_loop", row_types)
    a.branch(a.cmp("lt", index, a.c("usize", 3)), "pair_load", [data, work, output, index],
             "radius_square", [data, work, output])
    data, work, output, index = a.block("pair_load", row_types)
    at = a.binary("int.mul.checked", index, a.c("usize", 2))
    old = load_input(a, data, at)
    new = load_input(a, data, addc(a, at, 1))
    status = a.op("u32", "call", [work, a.c("usize", 0), old, old, a.c("u64", 0)],
                  function="distance_product_add")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "new_square",
             [data, work, output, index, old, new], "error", [status])
    data, work, output, index, old, new = a.block("new_square", pair_types)
    status = a.op("u32", "call", [work, a.c("usize", 0), new, new, a.c("u64", 0)],
                  function="distance_product_add")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "cross_term",
             [data, work, output, index, old, new], "error", [status])
    data, work, output, index, old, new = a.block("cross_term", pair_types)
    different = a.cmp("ne", a.binary("bit.and", a.binary("bit.xor", old, new),
                                     a.c("u64", SIGN)), a.c("u64", 0))
    base = a.choose(different, a.c("usize", 0), a.c("usize", 132))
    status = a.op("u32", "call", [work, base, old, new, a.c("u64", 1)],
                  function="distance_product_add")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "pair_loop",
             [data, work, output, addc(a, index, 1)], "error", [status])

    data, work, output = a.block("radius_square", ["readbuf", "mutbuf", "mutbuf"])
    radius = load_input(a, data, a.c("usize", 6))
    status = a.op("u32", "call", [work, a.c("usize", 264), radius, radius, a.c("u64", 0)],
                  function="distance_product_add")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "subtract",
             [work, output, a.c("usize", 0), a.c("u64", 0)], "error", [status])
    subtract_types = ["mutbuf", "mutbuf", "usize", "u64"]
    work, output, index, borrow = a.block("subtract", subtract_types)
    a.branch(a.cmp("lt", index, a.c("usize", LIMBS)), "subtract_word",
             [work, output, index, borrow], "borrow_check", [work, output, borrow])
    work, output, index, borrow = a.block("subtract_word", subtract_types)
    positive = load_work(a, work, index)
    negative = load_work(a, work, addc(a, index, 132))
    valid = a.both(a.cmp("le", positive, a.c("u64", MASK)),
                   a.cmp("le", negative, a.c("u64", MASK)))
    valid = a.both(valid, a.cmp("le", borrow, a.c("u64", 1)))
    a.branch(valid, "subtract_digit", [work, output, index, borrow, positive, negative], "internal", [])
    work, output, index, borrow, positive, negative = a.block("subtract_digit", subtract_types + ["u64", "u64"])
    right = a.binary("int.add.checked", negative, borrow)
    under = a.cmp("lt", positive, right)
    # Select a safe minuend before checked subtraction: never evaluate an underflow arm.
    minuend = a.choose(under, addc(a, positive, 1 << 32), positive)
    digit = a.binary("int.sub.checked", minuend, right)
    store_work(a, work, index, digit)
    next_borrow = a.choose(under, a.c("u64", 1), a.c("u64", 0))
    a.jump("subtract", [work, output, addc(a, index, 1), next_borrow])
    work, output, borrow = a.block("borrow_check", ["mutbuf", "mutbuf", "u64"])
    a.branch(a.cmp("eq", borrow, a.c("u64", 0)), "compare",
             [work, output, a.c("usize", LIMBS)], "internal", [])

    work, output, remaining = a.block("compare", ["mutbuf", "mutbuf", "usize"])
    a.branch(a.cmp("gt", remaining, a.c("usize", 0)), "compare_word",
             [work, output, remaining], "write_result", [output, a.c("u64", 1)])
    work, output, remaining = a.block("compare_word", ["mutbuf", "mutbuf", "usize"])
    index = a.binary("int.sub.checked", remaining, a.c("usize", 1))
    left = load_work(a, work, index)
    right = load_work(a, work, addc(a, index, 264))
    within = a.choose(a.cmp("lt", left, right), a.c("u64", 1), a.c("u64", 0))
    a.branch(a.cmp("eq", left, right), "compare", [work, output, index],
             "write_result", [output, within])
    output, value = a.block("write_result", ["mutbuf", "u64"])
    store_work(a, output, a.c("usize", 0), value)
    a.ret(a.c("u32", 0))
    for name, status in (("extent", 3), ("nonfinite", 1), ("radius_domain", 4), ("internal", 2)):
        a.block(name)
        a.ret(a.c("u32", status))
    status, = a.block("error", ["u32"])
    a.ret(status)
    a.end()


def build():
    original = original_builder()
    a = original.Assembly()
    a.lines[0] = "hia-asm.v1 hepta.hia.program.v8 exact_f64_bias3_distance_v1"
    original.load_word(a)
    mut_load(a)
    mut_store(a)
    product_add(a)
    entry(a)
    return "\n".join(a.lines) + "\n"


if __name__ == "__main__":
    with Path(__file__).with_name("BIAS3_DISTANCE.hia").open("x") as stream:
        stream.write(build())
