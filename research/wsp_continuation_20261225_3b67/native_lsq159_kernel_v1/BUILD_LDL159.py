#!/usr/bin/env python3
"""Emit one fixed-lambda 3x53 LDL proposal kernel in integer-only HIA.

Source generation executes no matrix or arithmetic qualification. RN order and
scratch writes follow NATIVE_KERNEL_CONTRACT.zh.md section 5.
"""
import hashlib
from pathlib import Path
import types

BASE_PIN = {"bytes": 16108, "sha256": "5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5"}
DIV_PIN = {"bytes": 6523, "sha256": "30ac98a8556e854afba928ddc29a1aa057a548a5ee9f3e924c001546779557ba"}
SIGN = 1 << 63
MAGNITUDE = SIGN - 1
BASE_TYPES = ["readbuf", "mutbuf", "usize", "u64"]


def bound_module(name, filename, identity):
    path = Path(__file__).with_name(filename)
    raw = path.read_bytes()
    if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != identity:
        raise ValueError("unchanged arithmetic source required")
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def addi(a, x, value):
    return a.binary("int.add.checked", x, a.c(x[1], value))


def mulc(a, x, value):
    return a.binary("int.mul.checked", x, a.c(x[1], value))


def byteoff(a, index):
    return mulc(a, index, 8)


def lower_index(a, row, column):
    # Called only in blocks proving 0 <= column < row < 53.
    predecessor = a.binary("int.sub.checked", row, a.c("usize", 1))
    product = a.binary("int.mul.checked", row, predecessor)
    half = a.binary("int.shr.checked", product, a.c("usize", 1))
    return a.binary("int.add.checked", half, column)


def g_index(a, block, row, column):
    index = a.binary("int.add.checked", mulc(a, block, 2809), mulc(a, row, 53))
    return a.binary("int.add.checked", index, column)


def b_index(a, block, row):
    return addi(a, a.binary("int.add.checked", mulc(a, block, 53), row), 8427)


def staged_index(a, block, row):
    return addi(a, a.binary("int.add.checked", mulc(a, block, 53), row), 1484)


def load_input(a, data, index):
    return a.call("load_word64", [data, byteoff(a, index)])


def load_work(a, work, index):
    return a.call("load_mut_word64", [work, byteoff(a, index)])


def store_work(a, work, index, value):
    return a.op("u32", "call", [work, byteoff(a, index), value], function="store_mut_word64")


def flip_sign(a, word):
    return a.binary("bit.xor", word, a.c("u64", SIGN))


def load_mut_word(a):
    data, offset = a.function("load_mut_word64", ["mutbuf", "usize"], result="u64", effects="read,trap")
    value = a.c("u64", 0)
    for index in range(8):
        byte = a.op("u8", "buffer.load", [data, addi(a, offset, index)])
        piece = a.binary("int.shl.checked", a.cast("u64", byte), a.c("u64", index * 8))
        value = a.binary("bit.or", value, piece)
    a.ret(value)
    a.end()


def store_mut_word(a):
    data, offset, value = a.function("store_mut_word64", ["mutbuf", "usize", "u64"],
                                    result="u32", effects="write,trap")
    for index in range(8):
        part = a.binary("int.shr.checked", value, a.c("u64", index * 8))
        byte = a.cast("u8", part, "wrap")
        a.lines.append("  _ = buffer.store(" + a.names([data, addi(a, offset, index), byte]) + ")")
    a.ret(a.c("u32", 0))
    a.end()


def status_word(a):
    word, = a.function("ldl_numeric_status", ["u64"], result="u32")
    invalid = a.cmp("eq", word, a.c("u64", 0x7ff8000000000001))
    overflow = a.cmp("eq", word, a.c("u64", 0x7ff8000000000002))
    zero_divisor = a.cmp("eq", word, a.c("u64", 0x7ff8000000000004))
    a.ret(a.choose(invalid, a.c("u32", 1),
                   a.choose(overflow, a.c("u32", 2),
                            a.choose(zero_divisor, a.c("u32", 4), a.c("u32", 1)))))
    a.end()


def schur_word(a, b):
    total, left, diagonal, right = a.function("ldl_schur_word", ["u64"] * 4)
    first = a.call("f64_mul_word", [left, diagonal])
    a.branch(b.numeric_ok(a, first), "second", [total, first, right], "error", [first])
    total, first, right = a.block("second", ["u64"] * 3)
    product = a.call("f64_mul_word", [first, right])
    a.branch(b.numeric_ok(a, product), "subtract", [total, product], "error", [product])
    total, product = a.block("subtract", ["u64"] * 2)
    a.ret(a.call("f64_add_word", [total, flip_sign(a, product)]))
    word, = a.block("error", ["u64"])
    a.ret(word)
    a.end()


def axpy_sub_word(a, b):
    total, left, right = a.function("ldl_axpy_sub_word", ["u64"] * 3)
    product = a.call("f64_mul_word", [left, right])
    a.branch(b.numeric_ok(a, product), "subtract", [total, product], "error", [product])
    total, product = a.block("subtract", ["u64"] * 2)
    a.ret(a.call("f64_add_word", [total, flip_sign(a, product)]))
    word, = a.block("error", ["u64"])
    a.ret(word)
    a.end()


def validate_packet(a, b):
    data, = a.function("ldl_validate_input", ["readbuf"], result="u32", effects="read,trap")
    a.jump("finite_loop", [data, a.c("usize", 0)])
    data, index = a.block("finite_loop", ["readbuf", "usize"])
    a.branch(a.cmp("lt", index, a.c("usize", 8587)), "finite_word", [data, index], "lambda_check", [data])
    data, index = a.block("finite_word", ["readbuf", "usize"])
    word = load_input(a, data, index)
    a.branch(b.numeric_ok(a, word), "finite_loop", [data, addi(a, index, 1)], "nonfinite", [])
    data, = a.block("lambda_check", ["readbuf"])
    lam = load_input(a, data, a.c("usize", 8586))
    negative = a.both(a.cmp("ne", a.binary("bit.and", lam, a.c("u64", SIGN)), a.c("u64", 0)),
                      a.cmp("ne", a.binary("bit.and", lam, a.c("u64", MAGNITUDE)), a.c("u64", 0)))
    a.branch(negative, "negative_lambda", [], "matrix_loop", [data, a.c("usize", 0)])
    data, block = a.block("matrix_loop", ["readbuf", "usize"])
    a.branch(a.cmp("lt", block, a.c("usize", 3)), "row_loop", [data, block, a.c("usize", 1)], "valid", [])
    data, block, row = a.block("row_loop", ["readbuf", "usize", "usize"])
    a.branch(a.cmp("lt", row, a.c("usize", 53)), "column_loop",
             [data, block, row, a.c("usize", 0)], "matrix_loop", [data, addi(a, block, 1)])
    data, block, row, column = a.block("column_loop", ["readbuf"] + ["usize"] * 3)
    a.branch(a.cmp("lt", column, row), "pair", [data, block, row, column], "row_loop", [data, block, addi(a, row, 1)])
    data, block, row, column = a.block("pair", ["readbuf"] + ["usize"] * 3)
    left = load_input(a, data, g_index(a, block, row, column))
    right = load_input(a, data, g_index(a, block, column, row))
    both_zero = a.both(a.cmp("eq", a.binary("bit.and", left, a.c("u64", MAGNITUDE)), a.c("u64", 0)),
                       a.cmp("eq", a.binary("bit.and", right, a.c("u64", MAGNITUDE)), a.c("u64", 0)))
    a.branch(a.either(a.cmp("eq", left, right), both_zero), "column_loop",
             [data, block, row, addi(a, column, 1)], "asymmetric", [])
    for label, status in (("valid", 0), ("nonfinite", 1), ("negative_lambda", 5), ("asymmetric", 6)):
        a.block(label)
        a.ret(a.c("u32", status))
    a.end()


def solve_block(a, b):
    data, work, block, lam = a.function("ldl_solve_block", BASE_TYPES, result="u32", effects="read,write,trap")
    a.jump("factor_column", [data, work, block, lam, a.c("usize", 0)])
    data, work, block, lam, column = a.block("factor_column", BASE_TYPES + ["usize"])
    a.branch(a.cmp("lt", column, a.c("usize", 53)), "diagonal_init",
             [data, work, block, lam, column], "forward_outer", [data, work, block, lam, a.c("usize", 0)])
    data, work, block, lam, column = a.block("diagonal_init", BASE_TYPES + ["usize"])
    diagonal = load_input(a, data, g_index(a, block, column, column))
    total = a.call("f64_add_word", [diagonal, lam])
    a.branch(b.numeric_ok(a, total), "diagonal_loop",
             [data, work, block, lam, column, a.c("usize", 0), total], "arithmetic_error", [total])
    diag_types = BASE_TYPES + ["usize", "usize", "u64"]
    data, work, block, lam, column, k, total = a.block("diagonal_loop", diag_types)
    a.branch(a.cmp("lt", k, column), "diagonal_step",
             [data, work, block, lam, column, k, total], "positive_pivot", [data, work, block, lam, column, total])
    data, work, block, lam, column, k, total = a.block("diagonal_step", diag_types)
    left = load_work(a, work, lower_index(a, column, k))
    diagonal = load_work(a, work, addi(a, k, 1378))
    updated = a.call("ldl_schur_word", [total, left, diagonal, left])
    a.branch(b.numeric_ok(a, updated), "diagonal_loop",
             [data, work, block, lam, column, addi(a, k, 1), updated], "arithmetic_error", [updated])
    data, work, block, lam, column, pivot = a.block("positive_pivot", BASE_TYPES + ["usize", "u64"])
    positive = a.both(a.cmp("gt", pivot, a.c("u64", 0)), a.cmp("lt", pivot, a.c("u64", SIGN)))
    a.branch(positive, "store_pivot", [data, work, block, lam, column, pivot], "nonpositive_pivot", [])
    data, work, block, lam, column, pivot = a.block("store_pivot", BASE_TYPES + ["usize", "u64"])
    store_work(a, work, addi(a, column, 1378), pivot)
    a.jump("lower_row", [data, work, block, lam, column, addi(a, column, 1)])
    data, work, block, lam, column, row = a.block("lower_row", BASE_TYPES + ["usize", "usize"])
    a.branch(a.cmp("lt", row, a.c("usize", 53)), "lower_init",
             [data, work, block, lam, column, row], "factor_column", [data, work, block, lam, addi(a, column, 1)])
    data, work, block, lam, column, row = a.block("lower_init", BASE_TYPES + ["usize", "usize"])
    total = load_input(a, data, g_index(a, block, row, column))
    a.jump("lower_loop", [data, work, block, lam, column, row, a.c("usize", 0), total])
    lower_types = BASE_TYPES + ["usize", "usize", "usize", "u64"]
    data, work, block, lam, column, row, k, total = a.block("lower_loop", lower_types)
    a.branch(a.cmp("lt", k, column), "lower_step",
             [data, work, block, lam, column, row, k, total], "lower_divide", [data, work, block, lam, column, row, total])
    data, work, block, lam, column, row, k, total = a.block("lower_step", lower_types)
    left = load_work(a, work, lower_index(a, row, k))
    diagonal = load_work(a, work, addi(a, k, 1378))
    right = load_work(a, work, lower_index(a, column, k))
    updated = a.call("ldl_schur_word", [total, left, diagonal, right])
    a.branch(b.numeric_ok(a, updated), "lower_loop",
             [data, work, block, lam, column, row, addi(a, k, 1), updated], "arithmetic_error", [updated])
    data, work, block, lam, column, row, total = a.block("lower_divide", BASE_TYPES + ["usize", "usize", "u64"])
    value = a.call("f64_div_word", [total, load_work(a, work, addi(a, column, 1378))])
    a.branch(b.numeric_ok(a, value), "store_lower",
             [data, work, block, lam, column, row, value], "arithmetic_error", [value])
    data, work, block, lam, column, row, value = a.block("store_lower", BASE_TYPES + ["usize", "usize", "u64"])
    store_work(a, work, lower_index(a, row, column), value)
    a.jump("lower_row", [data, work, block, lam, column, addi(a, row, 1)])

    data, work, block, lam, row = a.block("forward_outer", BASE_TYPES + ["usize"])
    a.branch(a.cmp("lt", row, a.c("usize", 53)), "forward_init",
             [data, work, block, lam, row], "diagonal_solve", [data, work, block, lam, a.c("usize", 0)])
    data, work, block, lam, row = a.block("forward_init", BASE_TYPES + ["usize"])
    total = load_input(a, data, b_index(a, block, row))
    a.jump("forward_loop", [data, work, block, lam, row, a.c("usize", 0), total])
    forward_types = BASE_TYPES + ["usize", "usize", "u64"]
    data, work, block, lam, row, column, total = a.block("forward_loop", forward_types)
    a.branch(a.cmp("lt", column, row), "forward_step",
             [data, work, block, lam, row, column, total], "store_forward", [data, work, block, lam, row, total])
    data, work, block, lam, row, column, total = a.block("forward_step", forward_types)
    left = load_work(a, work, lower_index(a, row, column))
    right = load_work(a, work, addi(a, column, 1431))
    updated = a.call("ldl_axpy_sub_word", [total, left, right])
    a.branch(b.numeric_ok(a, updated), "forward_loop",
             [data, work, block, lam, row, addi(a, column, 1), updated], "arithmetic_error", [updated])
    data, work, block, lam, row, value = a.block("store_forward", BASE_TYPES + ["usize", "u64"])
    store_work(a, work, addi(a, row, 1431), value)
    a.jump("forward_outer", [data, work, block, lam, addi(a, row, 1)])

    data, work, block, lam, row = a.block("diagonal_solve", BASE_TYPES + ["usize"])
    a.branch(a.cmp("lt", row, a.c("usize", 53)), "diagonal_solve_step",
             [data, work, block, lam, row], "back_outer", [data, work, block, lam, a.c("usize", 53)])
    data, work, block, lam, row = a.block("diagonal_solve_step", BASE_TYPES + ["usize"])
    value = load_work(a, work, addi(a, row, 1431))
    pivot = load_work(a, work, addi(a, row, 1378))
    result = a.call("f64_div_word", [value, pivot])
    a.branch(b.numeric_ok(a, result), "store_diagonal_solve",
             [data, work, block, lam, row, result], "arithmetic_error", [result])
    data, work, block, lam, row, result = a.block("store_diagonal_solve", BASE_TYPES + ["usize", "u64"])
    store_work(a, work, addi(a, row, 1431), result)
    a.jump("diagonal_solve", [data, work, block, lam, addi(a, row, 1)])

    data, work, block, lam, remaining = a.block("back_outer", BASE_TYPES + ["usize"])
    a.branch(a.cmp("gt", remaining, a.c("usize", 0)), "back_init", [data, work, block, lam, remaining], "complete", [])
    data, work, block, lam, remaining = a.block("back_init", BASE_TYPES + ["usize"])
    row = a.binary("int.sub.checked", remaining, a.c("usize", 1))
    total = load_work(a, work, addi(a, row, 1431))
    a.jump("back_loop", [data, work, block, lam, row, addi(a, row, 1), total])
    back_types = BASE_TYPES + ["usize", "usize", "u64"]
    data, work, block, lam, row, column, total = a.block("back_loop", back_types)
    a.branch(a.cmp("lt", column, a.c("usize", 53)), "back_step",
             [data, work, block, lam, row, column, total], "store_back", [data, work, block, lam, row, total])
    data, work, block, lam, row, column, total = a.block("back_step", back_types)
    left = load_work(a, work, lower_index(a, column, row))
    right = load_work(a, work, staged_index(a, block, column))
    updated = a.call("ldl_axpy_sub_word", [total, left, right])
    a.branch(b.numeric_ok(a, updated), "back_loop",
             [data, work, block, lam, row, addi(a, column, 1), updated], "arithmetic_error", [updated])
    data, work, block, lam, row, value = a.block("store_back", BASE_TYPES + ["usize", "u64"])
    store_work(a, work, staged_index(a, block, row), value)
    a.jump("back_outer", [data, work, block, lam, row])
    a.block("complete")
    a.ret(a.c("u32", 0))
    a.block("nonpositive_pivot")
    a.ret(a.c("u32", 7))
    word, = a.block("arithmetic_error", ["u64"])
    a.ret(a.op("u32", "call", [word], function="ldl_numeric_status"))
    a.end()


def entry(a, b):
    data, work, output = a.function("ldl159_rne", ["readbuf", "mutbuf", "mutbuf"],
                                    result="u32", effects="read,write,trap")
    valid = a.cmp("eq", a.op("usize", "buffer.len", [data]), a.c("usize", 68696))
    valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [work]), a.c("usize", 13144)))
    valid = a.both(valid, a.cmp("eq", a.op("usize", "buffer.len", [output]), a.c("usize", 1272)))
    a.branch(valid, "validate", [data, work, output], "extent", [])
    data, work, output = a.block("validate", ["readbuf", "mutbuf", "mutbuf"])
    status = a.op("u32", "call", [data], function="ldl_validate_input")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "solve_init", [data, work, output], "error", [status])
    data, work, output = a.block("solve_init", ["readbuf", "mutbuf", "mutbuf"])
    lam = load_input(a, data, a.c("usize", 8586))
    a.jump("blocks", [data, work, output, lam, a.c("usize", 0)])
    types = ["readbuf", "mutbuf", "mutbuf", "u64", "usize"]
    data, work, output, lam, block = a.block("blocks", types)
    a.branch(a.cmp("lt", block, a.c("usize", 3)), "solve_one",
             [data, work, output, lam, block], "check_output", [work, output, a.c("usize", 0)])
    data, work, output, lam, block = a.block("solve_one", types)
    status = a.op("u32", "call", [data, work, block, lam], function="ldl_solve_block")
    a.branch(a.cmp("eq", status, a.c("u32", 0)), "blocks",
             [data, work, output, lam, addi(a, block, 1)], "error", [status])
    work, output, index = a.block("check_output", ["mutbuf", "mutbuf", "usize"])
    a.branch(a.cmp("lt", index, a.c("usize", 159)), "check_word",
             [work, output, index], "copy_loop", [work, output, a.c("usize", 0)])
    work, output, index = a.block("check_word", ["mutbuf", "mutbuf", "usize"])
    word = load_work(a, work, addi(a, index, 1484))
    a.branch(b.numeric_ok(a, word), "check_output", [work, output, addi(a, index, 1)], "error", [a.c("u32", 1)])
    work, output, index = a.block("copy_loop", ["mutbuf", "mutbuf", "usize"])
    a.branch(a.cmp("lt", index, a.c("usize", 159)), "copy_word", [work, output, index], "complete", [])
    work, output, index = a.block("copy_word", ["mutbuf", "mutbuf", "usize"])
    store_work(a, output, index, load_work(a, work, addi(a, index, 1484)))
    a.jump("copy_loop", [work, output, addi(a, index, 1)])
    a.block("complete")
    a.ret(a.c("u32", 0))
    a.block("extent")
    a.ret(a.c("u32", 3))
    status, = a.block("error", ["u32"])
    a.ret(status)
    a.end()


def build():
    b = bound_module("bound_rn64", "BASE_GENERATOR.py", BASE_PIN)
    d = bound_module("bound_division", "DIVISION_GENERATOR.py", DIV_PIN)
    a = b.Assembly()
    a.lines[0] = "hia-asm.v1 hepta.hia.program.v8 fixed_lambda_ldl159_rne_v1"
    for emitter in (b.jam, b.pack, b.addition, b.multiplication, b.load_word):
        emitter(a)
    d.division_word(a, b)
    load_mut_word(a)
    store_mut_word(a)
    status_word(a)
    schur_word(a, b)
    axpy_sub_word(a, b)
    validate_packet(a, b)
    solve_block(a, b)
    entry(a, b)
    return "\n".join(a.lines) + "\n"


if __name__ == "__main__":
    with Path(__file__).with_name("LDL159.hia").open("x") as stream:
        stream.write(build())
