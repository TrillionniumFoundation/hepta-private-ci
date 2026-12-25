"""Shared internal RNE routine, called only after all 96 fields pass validation."""
from core_templates import Ops, SCALES, block, branch, function, jump, require, ret


def rne_name(scale):
    require(type(scale) is int and scale in SCALES, "Only retained s20/s24 formats")
    return "ndu_raw_rne_read_s" + str(scale)


def rne_function(scale):
    """readbuf parameter prevents admission as an automatic scalar C export.

    Private immutable input was checked by the public vector entry. Its finite
    magnitude is <=1024; E==0 rounds to zero and every normal shift is >=14.
    """
    name = rne_name(scale)
    params = [("source", "readbuf"), ("offset", "usize")]
    ops = Ops("e")
    raw = ops.emit("buffer.load.u64.le", ["source", "offset"], "u64")
    high = ops.emit("int.shr.checked", [raw, ops.constant("u64", 52)], "u64")
    exponent = ops.emit("bit.and", [high, ops.constant("u64", 2047)], "u64")
    subnormal = ops.emit("compare.eq", [exponent, ops.constant("u64", 0)], "bool")
    blocks = [block("entry", params, ops.ops,
                    branch(subnormal, ("zero",), ("normal", raw, exponent)))]
    ops = Ops("n")
    sign = ops.emit("int.shr.checked", ["raw_n", ops.constant("u64", 63)], "u64")
    fraction = ops.emit("bit.and", ["raw_n", ops.constant("u64", (1 << 52) - 1)], "u64")
    mantissa = ops.emit("int.add.checked", [fraction, ops.constant("u64", 1 << 52)], "u64")
    shift = ops.emit("int.sub.checked", [ops.constant("u64", 1075 - scale), "exp_n"], "u64")
    below_half = ops.emit("compare.ge", [shift, ops.constant("u64", 54)], "bool")
    blocks.append(block("normal", [("raw_n", "u64"), ("exp_n", "u64")], ops.ops,
                        branch(below_half, ("zero",), ("round", sign, mantissa, shift))))
    ops = Ops("r")
    one = ops.constant("u64", 1)
    quotient = ops.emit("int.shr.checked", ["mantissa_r", "shift_r"], "u64")
    denominator = ops.emit("int.shl.checked", [one, "shift_r"], "u64")
    remainder_mask = ops.emit("int.sub.checked", [denominator, one], "u64")
    remainder = ops.emit("bit.and", ["mantissa_r", remainder_mask], "u64")
    half_shift = ops.emit("int.sub.checked", ["shift_r", one], "u64")
    half = ops.emit("int.shl.checked", [one, half_shift], "u64")
    above = ops.emit("compare.gt", [remainder, half], "bool")
    tie = ops.emit("compare.eq", [remainder, half], "bool")
    parity = ops.emit("bit.and", [quotient, one], "u64")
    odd = ops.emit("compare.eq", [parity, one], "bool")
    odd_tie = ops.emit("bool.and", [tie, odd], "bool")
    round_up = ops.emit("bool.or", [above, odd_tie], "bool")
    blocks.append(block("round", [("sign_r", "u64"), ("mantissa_r", "u64"), ("shift_r", "u64")],
                        ops.ops, branch(round_up, ("increment", "sign_r", quotient),
                                        ("apply_sign", "sign_r", quotient))))
    ops = Ops("i")
    incremented = ops.emit("int.add.checked", ["q_i", ops.constant("u64", 1)], "u64")
    blocks.append(block("increment", [("sign_i", "u64"), ("q_i", "u64")], ops.ops,
                        jump("apply_sign", "sign_i", incremented)))
    ops = Ops("a")
    signed = ops.emit("int.cast", ["q_a"], "i64", mode="checked")
    positive = ops.emit("compare.eq", ["sign_a", ops.constant("u64", 0)], "bool")
    blocks.append(block("apply_sign", [("sign_a", "u64"), ("q_a", "u64")], ops.ops,
                        branch(positive, ("done", signed), ("negative", signed))))
    ops = Ops("m")
    negative = ops.emit("int.neg.checked", ["q_m"], "i64")
    blocks.append(block("negative", [("q_m", "i64")], ops.ops, jump("done", negative)))
    ops = Ops("z")
    zero = ops.constant("i64", 0)
    blocks.append(block("zero", [], ops.ops, ret(zero)))
    blocks.append(block("done", [("answer", "i64")], [], ret("answer")))
    return function(name, params, ["i64"], ["read", "trap"], blocks)


def convert_vector(ops, source, scale):
    """All 96 internal calls finish before caller emits any output store."""
    callee = rne_name(scale)
    result = []
    for index in range(96):
        offset = ops.constant("usize", index * 8)
        result.append(ops.emit("call", [source, offset], "i64", function=callee))
    return result
