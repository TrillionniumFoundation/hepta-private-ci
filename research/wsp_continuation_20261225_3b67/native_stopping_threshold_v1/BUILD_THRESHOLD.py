#!/usr/bin/env python3
"""Emit a bounded two-RN stopping threshold; no oracle or HIA execution."""
import hashlib
from pathlib import Path
import re
import types

BASE_BYTES = 16108
BASE_SHA256 = "5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5"
ORIGINAL_BYTES = 25241
ORIGINAL_SHA256 = "1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2"
ORIGINAL_FUNCTIONS = ("shr_jam64", "round_pack64", "f64_add_word", "load_word64")
FUNCTION = "first_stopping_threshold_rn64"
SIGN = 1 << 63
MAGNITUDE = SIGN - 1
ONE = 0x3ff0000000000000


def pinned_bytes(name, size, sha256):
    path = Path(__file__).with_name(name)
    raw = path.read_bytes()
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError("original source identity: " + name)
    return path, raw


def original_builder():
    path, raw = pinned_bytes("BASE_GENERATOR.py", BASE_BYTES, BASE_SHA256)
    module = types.ModuleType("threshold_original_assembly_scaffold")
    module.__file__ = str(path)
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def original_function_texts():
    _, raw = pinned_bytes("RN64_ORIGINAL.hia", ORIGINAL_BYTES, ORIGINAL_SHA256)
    functions = {}
    current = None
    pieces = []
    for line in raw.decode("utf-8").splitlines(keepends=True):
        if line.startswith("fn "):
            if current is not None:
                raise ValueError("nested original function")
            current = line[3:].split("(", 1)[0]
            pieces = [line]
        elif current is not None:
            pieces.append(line)
            if line == "end\n":
                if current in functions:
                    raise ValueError("duplicate original function")
                functions[current] = "".join(pieces)
                current = None
    if current is not None or any(name not in functions for name in ORIGINAL_FUNCTIONS):
        raise ValueError("incomplete original helpers")
    return [functions[name] for name in ORIGINAL_FUNCTIONS]


def shifted(a, value, distance):
    return a.binary("int.shr.checked", value, a.c("u64", distance))


def magnitude(a, word):
    return a.binary("bit.and", word, a.c("u64", MAGNITUDE))


def finite(a, word):
    exponent = a.binary("bit.and", shifted(a, word, 52), a.c("u64", 2047))
    return a.cmp("ne", exponent, a.c("u64", 2047))


def predicate(a):
    u, bias, terminal, strict, parameter = a.function(
        "stopping_predicate_word", ["u64"] * 5, result="u64", effects="trap")
    negated = a.binary("bit.xor", parameter, a.c("u64", SIGN))
    changed = a.call("f64_add_word", [bias, negated])
    a.branch(finite(a, changed), "outer", [u, terminal, strict, changed], "internal", [])
    u, terminal, strict, changed = a.block("outer", ["u64"] * 4)
    score = a.call("f64_add_word", [u, changed])
    a.branch(finite(a, score), "compare", [terminal, strict, score], "internal", [])
    terminal, strict, score = a.block("compare", ["u64"] * 3)
    absolute = magnitude(a, score)
    nonzero = a.cmp("ne", absolute, a.c("u64", 0))
    negative = a.both(nonzero, a.cmp("ne", shifted(a, score, 63), a.c("u64", 0)))
    # -0 and +0 compare identically. A negative nonzero score always beats T>=0.
    canonical = a.choose(nonzero, score, a.c("u64", 0))
    strict_result = a.either(negative, a.cmp("lt", canonical, terminal))
    weak_result = a.either(negative, a.cmp("le", canonical, terminal))
    accepted = a.choose(a.cmp("eq", strict, a.c("u64", 1)), strict_result, weak_result)
    a.ret(a.choose(accepted, a.c("u64", 1), a.c("u64", 0)))
    a.block("internal")
    a.ret(a.c("u64", 2))
    a.end()


def store_output_word(a, output, value, start):
    for i in range(8):
        part = shifted(a, value, 8 * i)
        byte = a.cast("u8", part, "wrap")
        index = a.c("usize", start + i)
        a.lines.append("  _ = buffer.store(" + a.names([output, index, byte]) + ")")


def entry(a):
    data, output = a.function(FUNCTION, ["readbuf", "mutbuf"], result="u32",
                              effects="read,write,trap")
    extents = a.both(a.cmp("eq", a.op("usize", "buffer.len", [data]), a.c("usize", 40)),
                     a.cmp("eq", a.op("usize", "buffer.len", [output]), a.c("usize", 16)))
    a.branch(extents, "load", [data, output], "extent", [])
    data, output = a.block("load", ["readbuf", "mutbuf"])
    u, bias, terminal, strict, exponent = [
        a.call("load_word64", [data, a.c("usize", i * 8)]) for i in range(5)]
    numbers_finite = a.both(a.both(finite(a, u), finite(a, bias)), finite(a, terminal))
    a.branch(numbers_finite, "integer_domain",
             [output, u, bias, terminal, strict, exponent], "nonfinite", [])

    types6 = ["mutbuf"] + ["u64"] * 5
    output, u, bias, terminal, strict, exponent = a.block("integer_domain", types6)
    # Do not evaluate exponent additions/shifts until both integer fields pass.
    integer_domain = a.both(a.cmp("le", strict, a.c("u64", 1)),
                            a.cmp("le", exponent, a.c("u64", 1020)))
    a.branch(integer_domain, "magnitude_domain",
             [output, u, bias, terminal, strict, exponent], "domain", [])

    output, u, bias, terminal, strict, exponent = a.block("magnitude_domain", types6)
    scale = a.binary("int.shl.checked",
                     a.binary("int.add.checked", exponent, a.c("u64", 1023)), a.c("u64", 52))
    terminal_absolute = magnitude(a, terminal)
    terminal_nonnegative = a.either(
        a.cmp("eq", shifted(a, terminal, 63), a.c("u64", 0)),
        a.cmp("eq", terminal_absolute, a.c("u64", 0)))
    bounded = a.both(a.cmp("le", magnitude(a, u), scale),
                     a.cmp("le", magnitude(a, bias), scale))
    bounded = a.both(bounded, a.both(terminal_nonnegative,
                                   a.cmp("le", terminal_absolute, a.c("u64", ONE))))
    last = a.binary("int.shl.checked",
                    a.binary("int.add.checked", exponent, a.c("u64", 1026)), a.c("u64", 52))
    a.branch(bounded, "endpoint", [output, u, bias, terminal_absolute, strict, last],
             "domain", [])

    output, u, bias, terminal, strict, last = a.block("endpoint", types6)
    endpoint = a.call("stopping_predicate_word", [u, bias, terminal, strict, last])
    loop_types = ["mutbuf"] + ["u64"] * 7
    a.branch(a.cmp("eq", endpoint, a.c("u64", 1)), "loop",
             [output, u, bias, terminal, strict, a.c("u64", 0), last, a.c("u64", 1)],
             "internal", [])
    output, u, bias, terminal, strict, lower, upper, queries = a.block("loop", loop_types)
    a.branch(a.cmp("lt", lower, upper), "query_guard",
             [output, u, bias, terminal, strict, lower, upper, queries],
             "success", [output, lower, queries])
    output, u, bias, terminal, strict, lower, upper, queries = a.block("query_guard", loop_types)
    a.branch(a.cmp("lt", queries, a.c("u64", 64)), "middle",
             [output, u, bias, terminal, strict, lower, upper, queries], "internal", [])
    output, u, bias, terminal, strict, lower, upper, queries = a.block("middle", loop_types)
    midpoint = shifted(a, a.binary("int.add.checked", lower, upper), 1)
    value = a.call("stopping_predicate_word", [u, bias, terminal, strict, midpoint])
    queries = a.binary("int.add.checked", queries, a.c("u64", 1))
    update_types = loop_types + ["u64", "u64"]
    a.branch(a.cmp("le", value, a.c("u64", 1)), "update",
             [output, u, bias, terminal, strict, lower, upper, queries, midpoint, value],
             "internal", [])
    output, u, bias, terminal, strict, lower, upper, queries, midpoint, value = a.block(
        "update", update_types)
    accepted = a.cmp("eq", value, a.c("u64", 1))
    # midpoint < upper on every loop path, so both eager select operands are safe.
    next_lower = a.choose(accepted, lower,
                          a.binary("int.add.checked", midpoint, a.c("u64", 1)))
    next_upper = a.choose(accepted, midpoint, upper)
    a.jump("loop", [output, u, bias, terminal, strict, next_lower, next_upper, queries])

    output, first, queries = a.block("success", ["mutbuf", "u64", "u64"])
    store_output_word(a, output, first, 0)
    store_output_word(a, output, queries, 8)
    a.ret(a.c("u32", 0))
    for label, status in (("extent", 3), ("nonfinite", 1), ("domain", 4), ("internal", 2)):
        a.block(label)
        a.ret(a.c("u32", status))
    a.end()


def build():
    scaffold = original_builder()
    original = original_function_texts()
    assembly = scaffold.Assembly()
    assembly.lines = []
    assembly.number = max(int(x) for text in original for x in re.findall(r"\bv([0-9]+)\b", text))
    predicate(assembly)
    entry(assembly)
    header = "hia-asm.v1 hepta.hia.program.v8 stopping_threshold_binary64_v1\n"
    # These four functions are copied from qualified HIA bytes, not regenerated.
    return header + "".join(original) + "\n".join(assembly.lines) + "\n"


if __name__ == "__main__":
    target = Path(__file__).with_name("STOPPING_THRESHOLD.hia")
    with target.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(build())
