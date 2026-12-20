"""Emit 12-limb Comba products and signed accumulation, executed only by HIA.

Operands are internally formed IV moments (<75 magnitude bits). This does not
claim arbitrary 192x192 products fit192. Sources and destination are disjoint.
"""


def product_column(f, buffer, left_offset, right_offset, column, carry):
    full = carry
    for index in range(column + 1):
        left = f.call(
            "f4", buffer, f.calc("int.add.checked", left_offset, f.const(2 * index))
        )
        right = f.call(
            "f4",
            buffer,
            f.calc("int.add.checked", right_offset, f.const(2 * (column - index))),
        )
        full = f.calc("int.add.checked", full, f.calc("int.mul.checked", left, right))
    return f.calc("bit.and", full, f.const(65535)), f.calc(
        "int.shr.checked", full, f.const(16)
    )


def magnitude_compare(function, op):
    f = function("f16", ["mutbuf", "u64", "u64", "u64"], "i64")
    buffer, destination, left, right = f.args
    carry, comparison = f.const(0), op.integer(f, 0)
    for column in range(12):
        old = f.call(
            "f4", buffer, f.calc("int.add.checked", destination, f.const(2 * column))
        )
        digit, carry = product_column(f, buffer, left, right, column, carry)
        comparison = op.compare_digit(f, old, digit, comparison)
    f.ret(comparison)
    return f.finish()


def magnitude_apply(function, op):
    f = function("f17", ["mutbuf", "u64", "u64", "u64", "u64"], "u64")
    buffer, destination, left, right, mode = f.args
    product_carry, arithmetic_carry = f.const(0), f.const(0)
    addition = f.compare("eq", mode, f.const(0))
    reverse = f.compare("eq", mode, f.const(2))
    for column in range(12):
        position = f.calc("int.add.checked", destination, f.const(2 * column))
        old = f.call("f4", buffer, position)
        digit, product_carry = product_column(
            f, buffer, left, right, column, product_carry
        )
        added = f.calc(
            "int.add.checked", f.calc("int.add.checked", old, digit), arithmetic_carry
        )
        minuend = op.choose(f, "u64", reverse, digit, old)
        subtrahend = op.choose(f, "u64", reverse, old, digit)
        difference = op.signed(
            f, "int.sub.checked", f.cast(minuend, "i64"), f.cast(subtrahend, "i64")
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
    types = ["mutbuf", "u64", "u64", "u64", "u64", "i64"]
    f = function("f18", types, "u64")
    buffer, magnitude_offset, sign_offset, left, right, sign = f.args
    f.branch(f.compare("eq", sign, op.integer(f, 0)), "b9", [], "b1", f.args)
    buffer, magnitude_offset, sign_offset, left, right, sign = f.block("b1", types)
    previous = f.cast(f.call("f3", buffer, sign_offset), "i64")
    regular = op.either(
        f, f.compare("eq", previous, op.integer(f, 0)), f.compare("eq", previous, sign)
    )
    comparison = op.call(f, "i64", "f16", buffer, magnitude_offset, left, right)
    greater = f.compare("gt", comparison, op.integer(f, 0))
    equal = f.compare("eq", comparison, op.integer(f, 0))
    difference_mode = op.choose(f, "u64", greater, f.const(1), f.const(2))
    difference_mode = op.choose(f, "u64", equal, f.const(1), difference_mode)
    mode = op.choose(f, "u64", regular, f.const(0), difference_mode)
    result_sign = op.choose(f, "i64", greater, previous, sign)
    result_sign = op.choose(f, "i64", equal, op.integer(f, 0), result_sign)
    result_sign = op.choose(f, "i64", regular, sign, result_sign)
    f.call("f17", buffer, magnitude_offset, left, right, mode)
    f.call("f8", buffer, sign_offset, f.cast(result_sign))
    f.jump("b9", [])
    f.block("b9", [])
    f.ret(f.const(0))
    return f.finish()


def functions(function, op):
    return [
        magnitude_compare(function, op),
        magnitude_apply(function, op),
        signed_accumulate(function, op),
    ]
