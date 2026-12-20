"""Emit exact 12x16-bit accumulation/comparison; helpers execute only in HIA."""


def product_digit(f, remaining, factor, carry):
    low = f.calc("bit.and", remaining, f.const(65535))
    full = f.calc("int.add.checked", f.calc("int.mul.checked", low, factor), carry)
    return (
        f.calc("bit.and", full, f.const(65535)),
        f.calc("int.shr.checked", remaining, f.const(16)),
        f.calc("int.shr.checked", full, f.const(16)),
    )


def magnitude_compare(function, op):
    f = function("f10", ["mutbuf", "u64", "u64", "u64"], "i64")
    buffer, offset, remaining, factor = f.args
    carry, comparison = f.const(0), op.integer(f, 0)
    for limb in range(12):
        old = f.call("f4", buffer, f.calc("int.add.checked", offset, f.const(2 * limb)))
        digit, remaining, carry = product_digit(f, remaining, factor, carry)
        comparison = op.compare_digit(f, old, digit, comparison)
    f.ret(comparison)
    return f.finish()


def magnitude_apply(function, op):
    f = function("f11", ["mutbuf", "u64", "u64", "u64", "u64"], "u64")
    buffer, offset, remaining, factor, mode = f.args
    product_carry, arithmetic_carry = f.const(0), f.const(0)
    addition = f.compare("eq", mode, f.const(0))
    reverse = f.compare("eq", mode, f.const(2))
    for limb in range(12):
        position = f.calc("int.add.checked", offset, f.const(2 * limb))
        old = f.call("f4", buffer, position)
        digit, remaining, product_carry = product_digit(
            f, remaining, factor, product_carry
        )
        added = f.calc(
            "int.add.checked", f.calc("int.add.checked", old, digit), arithmetic_carry
        )
        left = op.choose(f, "u64", reverse, digit, old)
        right = op.choose(f, "u64", reverse, old, digit)
        difference = op.signed(
            f, "int.sub.checked", f.cast(left, "i64"), f.cast(right, "i64")
        )
        difference = op.signed(
            f, "int.sub.checked", difference, f.cast(arithmetic_carry, "i64")
        )
        negative = f.compare("lt", difference, op.integer(f, 0))
        wrapped = op.signed(f, "int.add.checked", difference, op.integer(f, 65536))
        subtracted = f.cast(op.choose(f, "i64", negative, wrapped, difference))
        result = op.choose(
            f, "u64", addition, f.calc("bit.and", added, f.const(65535)), subtracted
        )
        borrow = op.choose(f, "u64", negative, f.const(1), f.const(0))
        arithmetic_carry = op.choose(
            f, "u64", addition, f.calc("int.shr.checked", added, f.const(16)), borrow
        )
        f.call("f6", buffer, position, result)
    f.ret(f.const(0))
    return f.finish()


def signed_accumulate(function, op):
    types = ["mutbuf", "u64", "u64", "i64", "u64"]
    f = function("f12", types, "u64")
    buffer, magnitude_offset, sign_offset, value, factor = f.args
    empty = op.either(
        f, f.compare("eq", value, op.integer(f, 0)), f.compare("eq", factor, f.const(0))
    )
    f.branch(empty, "b9", [], "b1", f.args)
    buffer, magnitude_offset, sign_offset, value, factor = f.block("b1", types)
    magnitude = f.call("f9", value)
    sign = op.choose(
        f,
        "i64",
        f.compare("lt", value, op.integer(f, 0)),
        op.integer(f, -1),
        op.integer(f, 1),
    )
    previous = f.cast(f.call("f3", buffer, sign_offset), "i64")
    regular = op.either(
        f, f.compare("eq", previous, op.integer(f, 0)), f.compare("eq", previous, sign)
    )
    comparison = op.call(f, "i64", "f10", buffer, magnitude_offset, magnitude, factor)
    greater = f.compare("gt", comparison, op.integer(f, 0))
    equal = f.compare("eq", comparison, op.integer(f, 0))
    difference_mode = op.choose(f, "u64", greater, f.const(1), f.const(2))
    difference_mode = op.choose(f, "u64", equal, f.const(1), difference_mode)
    mode = op.choose(f, "u64", regular, f.const(0), difference_mode)
    result_sign = op.choose(f, "i64", greater, previous, sign)
    result_sign = op.choose(f, "i64", equal, op.integer(f, 0), result_sign)
    result_sign = op.choose(f, "i64", regular, sign, result_sign)
    f.call("f11", buffer, magnitude_offset, magnitude, factor, mode)
    f.call("f8", buffer, sign_offset, f.cast(result_sign))
    f.jump("b9", [])
    f.block("b9", [])
    f.ret(f.const(0))
    return f.finish()


def scaled_compare(function, op):
    f = function("f13", ["mutbuf", "u64", "u64", "u64", "u64"], "i64")
    buffer, left_offset, left_scale, right_offset, right_scale = f.args
    left_carry, right_carry, comparison = f.const(0), f.const(0), op.integer(f, 0)
    for limb in range(12):
        left = f.call(
            "f4", buffer, f.calc("int.add.checked", left_offset, f.const(2 * limb))
        )
        right = f.call(
            "f4", buffer, f.calc("int.add.checked", right_offset, f.const(2 * limb))
        )
        left_full = f.calc(
            "int.add.checked", f.calc("int.mul.checked", left, left_scale), left_carry
        )
        right_full = f.calc(
            "int.add.checked",
            f.calc("int.mul.checked", right, right_scale),
            right_carry,
        )
        comparison = op.compare_digit(
            f,
            f.calc("bit.and", left_full, f.const(65535)),
            f.calc("bit.and", right_full, f.const(65535)),
            comparison,
        )
        left_carry = f.calc("int.shr.checked", left_full, f.const(16))
        right_carry = f.calc("int.shr.checked", right_full, f.const(16))
    f.ret(comparison)
    return f.finish()


def above_threshold(function, op):
    f = function("f14", ["mutbuf", "u64", "u64", "u64", "i64"], "bool")
    buffer, denominator_offset, magnitude_offset, sign_offset, candidate = f.args
    odd = op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.mul.checked", candidate, op.integer(f, 2)),
        op.integer(f, 1),
    )
    negative = f.compare("lt", odd, op.integer(f, 0))
    threshold_sign = op.choose(f, "i64", negative, op.integer(f, -1), op.integer(f, 1))
    numerator_sign = f.cast(f.call("f3", buffer, sign_offset), "i64")
    comparison = op.call(
        f,
        "i64",
        "f13",
        buffer,
        magnitude_offset,
        f.const(2),
        denominator_offset,
        f.call("f9", odd),
    )
    magnitude_ok = op.choose(
        f,
        "bool",
        negative,
        f.compare("le", comparison, op.integer(f, 0)),
        f.compare("ge", comparison, op.integer(f, 0)),
    )
    same_sign = f.compare("eq", numerator_sign, threshold_sign)
    f.ret(
        op.choose(
            f,
            "bool",
            same_sign,
            magnitude_ok,
            f.compare("gt", numerator_sign, threshold_sign),
        )
    )
    return f.finish()


def quantize(function, op):
    types = ["mutbuf", "u64", "u64", "u64", "i64", "i64"]
    f = function("f15", types, "i64")
    f.jump("b1", f.args)
    buffer, denominator_offset, magnitude_offset, sign_offset, lower, upper = f.block(
        "b1", types
    )
    base = [buffer, denominator_offset, magnitude_offset, sign_offset]
    f.branch(f.compare("ge", lower, upper), "b9", [lower], "b2", base + [lower, upper])
    buffer, denominator_offset, magnitude_offset, sign_offset, lower, upper = f.block(
        "b2", types
    )
    span = op.signed(
        f,
        "int.add.checked",
        op.signed(f, "int.sub.checked", upper, lower),
        op.integer(f, 1),
    )
    midpoint = op.signed(
        f,
        "int.add.checked",
        lower,
        op.signed(f, "int.div.checked", span, op.integer(f, 2)),
    )
    passed = op.call(
        f,
        "bool",
        "f14",
        buffer,
        denominator_offset,
        magnitude_offset,
        sign_offset,
        midpoint,
    )
    next_lower = op.choose(f, "i64", passed, midpoint, lower)
    next_upper = op.choose(
        f,
        "i64",
        passed,
        upper,
        op.signed(f, "int.sub.checked", midpoint, op.integer(f, 1)),
    )
    f.jump(
        "b1",
        [
            buffer,
            denominator_offset,
            magnitude_offset,
            sign_offset,
            next_lower,
            next_upper,
        ],
    )
    (result,) = f.block("b9", ["i64"])
    f.ret(result)
    return f.finish()


def functions(function, op):
    return [
        magnitude_compare(function, op),
        magnitude_apply(function, op),
        signed_accumulate(function, op),
        scaled_compare(function, op),
        above_threshold(function, op),
        quantize(function, op),
    ]
