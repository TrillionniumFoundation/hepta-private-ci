"""Emit the fixed, bounded four-phase arithmetic and time-conversion functions."""

from .native_full_ssa import Function


def lift_sources():
    f = Function("full_lift_f32", ["u64"], ["u64"])
    bits, = f.args
    exponent = f.op("int.shr.checked", (bits, f.const(23)))
    exponent = f.op("int.add.wrap", (exponent, f.const(896)))
    exponent = f.op("int.shl.checked", (exponent, f.const(52)))
    fraction = f.op("bit.and", (bits, f.const(0x7fffff)))
    fraction = f.op("int.shl.checked", (fraction, f.const(29)))
    f.ret([f.op("bit.or", (exponent, fraction))])
    lift = f.text()
    f = Function("full_u53_bits", ["u64"], ["u64"])
    n, = f.args
    zero = f.const(0)
    f.branch(f.compare("eq", n, zero), "zero", (), "loop", [n, n, zero])
    f.block("zero")
    f.ret([f.const(0)])
    n, shifted, exponent = f.block("loop", ["u64"] * 3)
    f.branch(f.compare("gt", shifted, f.const(1)), "shift", [n, shifted, exponent],
             "pack", [n, exponent])
    n, shifted, exponent = f.block("shift", ["u64"] * 3)
    one = f.const(1)
    f.jump("loop", [n, f.op("int.shr.checked", (shifted, one)),
                     f.op("int.add.wrap", (exponent, one))])
    n, exponent = f.block("pack", ["u64"] * 2)
    shift = f.op("int.sub.checked", (f.const(52), exponent))
    fraction = f.op("int.shl.checked", (n, shift))
    fraction = f.op("bit.and", (fraction, f.const((1 << 52) - 1)))
    exponent = f.op("int.add.wrap", (exponent, f.const(1023)))
    exponent = f.op("int.shl.checked", (exponent, f.const(52)))
    f.ret([f.op("bit.or", (exponent, fraction))])
    return lift + f.text()


def normalize_source():
    f = Function("full_normalize4", ["u64"] * 4, ["u64"] * 4)
    mass = f.call("sum4_64", f.args)
    f.ret([f.call("divide_positive64", [value, mass]) for value in f.args])
    return f.text()


def convolution_source():
    f = Function("full_convolve4", ["u64"] * 8, ["u64"] * 4)
    left, right = f.args[:4], f.args[4:]
    result = []
    for k in range(4):
        terms = [f.call("mul64", [left[i], right[(k - i) % 4]]) for i in range(4)]
        result.append(f.call("sum4_64", terms))
    f.ret(f.call("full_normalize4", result, count=4))
    return f.text()


def poisson_source():
    f = Function("full_poisson4", ["u64"], ["u64"] * 4)
    x, = f.args
    one, zero, one_bits = f.const(1), f.const(0), f.real(1.0)
    f.jump("loop", [x, one, one_bits, one_bits, zero, zero, zero])
    x, n, term, *weights = f.block("loop", ["u64"] * 7)
    f.branch(f.compare("le", n, f.const(32)), "next", [x, n, term] + weights,
             "done", weights)
    x, n, term, *weights = f.block("next", ["u64"] * 7)
    ratio = f.call("divide_positive64", [x, f.call("full_u53_bits", [n])])
    term = f.call("mul64", [term, ratio])
    residue = f.op("bit.and", [n, f.const(3)])
    updated = []
    for index, value in enumerate(weights):
        test = f.compare("eq", residue, f.const(index))
        added = f.call("add64", [value, term])
        updated.append(f.op("select", [test, added, value]))
    n = f.op("int.add.wrap", [n, f.const(1)])
    f.jump("loop", [x, n, term] + updated)
    weights = f.block("done", ["u64"] * 4)
    f.ret(f.call("full_normalize4", weights, count=4))
    return f.text()


def propagate_source():
    f = Function("full_propagate4", ["u64"] * 6, ["u64"] * 4)
    prior, rate, micros = f.args[:4], f.args[4], f.args[5]
    f.branch(f.compare("eq", micros, f.const(0)), "unchanged", prior,
             "time", prior + [rate, micros])
    prior = f.block("unchanged", ["u64"] * 4)
    f.ret(prior)
    *prior, rate, micros = f.block("time", ["u64"] * 6)
    numerator = f.call("mul64", [rate, f.call("full_u53_bits", [micros])])
    f.branch(f.compare("ge", numerator, f.real(40_000_000.0)), "uniform", (),
             "divide_time", prior + [numerator])
    f.block("uniform")
    quarter = f.real(.25)
    f.ret([quarter] * 4)
    *prior, numerator = f.block("divide_time", ["u64"] * 5)
    ratio = f.call("divide_positive64", [numerator, f.real(64_000_000.0)])
    a = f.call("mul64", [ratio, f.real(64.0)])
    f.branch(f.compare("ge", a, f.real(40.0)), "uniform", (),
             "scale", prior + [a, f.const(0)])
    *prior, a, squares = f.block("scale", ["u64"] * 6)
    f.branch(f.compare("gt", a, f.real(.5)), "halve", prior + [a, squares],
             "residues", prior + [a, squares])
    *prior, a, squares = f.block("halve", ["u64"] * 6)
    a = f.call("mul64", [a, f.real(.5)])
    squares = f.op("int.add.wrap", [squares, f.const(1)])
    f.jump("scale", prior + [a, squares])
    *prior, a, squares = f.block("residues", ["u64"] * 6)
    weights = f.call("full_poisson4", [a], count=4)
    f.jump("square_loop", prior + weights + [squares])
    values = f.block("square_loop", ["u64"] * 9)
    prior, weights, squares = values[:4], values[4:8], values[8]
    f.branch(f.compare("eq", squares, f.const(0)), "apply", prior + weights,
             "square", values)
    values = f.block("square", ["u64"] * 9)
    prior, weights, squares = values[:4], values[4:8], values[8]
    weights = f.call("full_convolve4", weights + weights, count=4)
    squares = f.op("int.sub.checked", [squares, f.const(1)])
    f.jump("square_loop", prior + weights + [squares])
    values = f.block("apply", ["u64"] * 8)
    f.ret(f.call("full_convolve4", values, count=4))
    return f.text()


def math_source():
    return (lift_sources() + normalize_source() + convolution_source()
            + poisson_source() + propagate_source())
