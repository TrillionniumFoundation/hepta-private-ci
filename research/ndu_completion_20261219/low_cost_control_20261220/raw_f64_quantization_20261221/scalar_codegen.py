"""Scalar binary64 bits to exact RNE fixed point; constructing Core is separate."""
SCALES = (12, 16, 20, 24, 28)
EXTENT = 8


def values(pairs):
    return [{"name": name, "type": kind} for name, kind in pairs]


def op(code, args=(), out=(), **attrs):
    return dict(op=code, args=list(args), out=values(out), attrs=attrs)


def const(name, kind, value):
    return op("const", out=[(name, kind)], value=value)


def jump(target, *args):
    return dict(op="jump", target=target, args=list(args))


def branch(condition, yes, no):
    return dict(op="branch", cond=condition,
                then=dict(target=yes[0], args=list(yes[1:])),
                **{"else": dict(target=no[0], args=list(no[1:]))})


def block(name, params, ops, term):
    return dict(id=name, params=values(params), ops=ops, term=term)


def export_name(scale):
    if type(scale) is not int or scale not in SCALES:
        raise ValueError("Only the five frozen scales are supported")
    return "ndu_f64_to_fixed_s" + str(scale)


def function(scale):
    name = export_name(scale)
    params = [("source", "readbuf"), ("destination", "mutbuf")]
    blocks = [block("entry", params, [
        op("buffer.len", ["source"], [("input_len", "usize")]), const("eight_in", "usize", 8),
        op("compare.eq", ["input_len", "eight_in"], [("input_ok", "bool")])],
        branch("input_ok", ("check_output", "source", "destination"), ("bad_input",))),
        block("check_output", [("s0", "readbuf"), ("d0", "mutbuf")], [
        op("buffer.len", ["d0"], [("output_len", "usize")]), const("eight_out", "usize", 8),
        op("compare.eq", ["output_len", "eight_out"], [("output_ok", "bool")])],
        branch("output_ok", ("decode", "s0", "d0"), ("bad_output",))),
        block("decode", [("s1", "readbuf"), ("d1", "mutbuf")], [
        const("read_at", "usize", 0), op("buffer.load.u64.le", ["s1", "read_at"], [("raw", "u64")]),
        const("exp_shift", "u64", 52), const("exp_mask", "u64", 2047),
        op("int.shr.checked", ["raw", "exp_shift"], [("exp_high", "u64")]),
        op("bit.and", ["exp_high", "exp_mask"], [("exponent", "u64")]),
        op("compare.eq", ["exponent", "exp_mask"], [("nonfinite", "bool")]),
        const("magnitude_mask", "u64", (1 << 63) - 1),
        op("bit.and", ["raw", "magnitude_mask"], [("magnitude", "u64")])],
        branch("nonfinite", ("bad_nonfinite",), ("domain", "d1", "raw", "exponent", "magnitude"))),
        block("domain", [("d2", "mutbuf"), ("u2", "u64"), ("e2", "u64"), ("v2", "u64")], [
        const("limit_bits", "u64", 0x4090000000000000),
        op("compare.le", ["v2", "limit_bits"], [("domain_ok", "bool")])],
        branch("domain_ok", ("subnormal", "d2", "u2", "e2"), ("bad_domain",))),
        block("subnormal", [("d3", "mutbuf"), ("u3", "u64"), ("e3", "u64")], [
        const("zero_exp", "u64", 0), op("compare.eq", ["e3", "zero_exp"], [("is_subnormal", "bool")])],
        branch("is_subnormal", ("zero", "d3"), ("normal", "d3", "u3", "e3"))),
        block("normal", [("d4", "mutbuf"), ("u4", "u64"), ("e4", "u64")], [
        const("sign_shift", "u64", 63), op("int.shr.checked", ["u4", "sign_shift"], [("sign", "u64")]),
        const("fraction_mask", "u64", (1 << 52) - 1),
        op("bit.and", ["u4", "fraction_mask"], [("fraction", "u64")]),
        const("leading", "u64", 1 << 52), op("int.add.checked", ["fraction", "leading"], [("mantissa", "u64")]),
        const("shift_base", "u64", 1075 - scale),
        op("int.sub.checked", ["shift_base", "e4"], [("shift", "u64")]), const("fifty_four", "u64", 54),
        op("compare.ge", ["shift", "fifty_four"], [("below_half", "bool")])],
        branch("below_half", ("zero", "d4"), ("round", "d4", "sign", "mantissa", "shift")))]
    blocks.append(block("round", [("d5", "mutbuf"), ("s5", "u64"), ("m5", "u64"), ("r5", "u64")], [
        const("one", "u64", 1), op("int.shr.checked", ["m5", "r5"], [("quotient", "u64")]),
        op("int.shl.checked", ["one", "r5"], [("denominator", "u64")]),
        op("int.sub.checked", ["denominator", "one"], [("remainder_mask", "u64")]),
        op("bit.and", ["m5", "remainder_mask"], [("remainder", "u64")]),
        op("int.sub.checked", ["r5", "one"], [("half_shift", "u64")]),
        op("int.shl.checked", ["one", "half_shift"], [("half", "u64")]),
        op("compare.gt", ["remainder", "half"], [("above", "bool")]),
        op("compare.eq", ["remainder", "half"], [("tie", "bool")]),
        op("bit.and", ["quotient", "one"], [("parity", "u64")]),
        op("compare.eq", ["parity", "one"], [("odd", "bool")]),
        op("bool.and", ["tie", "odd"], [("odd_tie", "bool")]),
        op("bool.or", ["above", "odd_tie"], [("round_up", "bool")])],
        branch("round_up", ("increment", "d5", "s5", "quotient"), ("apply_sign", "d5", "s5", "quotient"))))
    blocks += [block("increment", [("d6", "mutbuf"), ("s6", "u64"), ("q6", "u64")], [
        const("increment_one", "u64", 1), op("int.add.checked", ["q6", "increment_one"], [("incremented", "u64")])],
        jump("apply_sign", "d6", "s6", "incremented")),
        block("apply_sign", [("d7", "mutbuf"), ("s7", "u64"), ("q7", "u64")], [
        op("int.cast", ["q7"], [("signed_magnitude", "i64")], mode="checked"), const("sign_zero", "u64", 0),
        op("compare.eq", ["s7", "sign_zero"], [("positive", "bool")])],
        branch("positive", ("store", "d7", "signed_magnitude"), ("negative", "d7", "signed_magnitude"))),
        block("negative", [("d8", "mutbuf"), ("q8", "i64")], [
        op("int.neg.checked", ["q8"], [("negated", "i64")])], jump("store", "d8", "negated")),
        block("zero", [("dz", "mutbuf")], [const("integer_zero", "i64", 0)], jump("store", "dz", "integer_zero")),
        block("store", [("target", "mutbuf"), ("answer", "i64")], [
        op("int.cast", ["answer"], [("answer_bits", "u64")], mode="wrap"), const("write_at", "usize", 0),
        op("buffer.store.u64.le", ["target", "write_at", "answer_bits"]), const("ok", "u32", 0)],
        dict(op="ret", values=["ok"]))]
    for label, status in (("bad_input", 10), ("bad_output", 11), ("bad_nonfinite", 12), ("bad_domain", 13)):
        blocks.append(block(label, [], [const(label + "_status", "u32", status)],
                            dict(op="ret", values=[label + "_status"])))
    return dict(name=name, params=values(params), returns=["u32"], effects=["read", "write", "trap"],
                entry="entry", blocks=blocks)


def program():
    return dict(schema="hepta.hia.program.v9", module="ndu_raw_f64_fixed_scalar",
                functions=[function(scale) for scale in SCALES])


def foreign_exports():
    return tuple((export_name(scale), EXTENT) for scale in SCALES)
