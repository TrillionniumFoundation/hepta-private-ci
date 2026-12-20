"""Small HIA emission helpers. No estimator runs in this Python module."""


def signed(f, operation, *values):
    return f.op("i64", f"{operation}({','.join(values)})")


def integer(f, value):
    raw = f.cast(f.const(abs(value)), "i64")
    return (
        raw
        if value >= 0
        else signed(f, "int.sub.checked", f.cast(f.const(0), "i64"), raw)
    )


def call(f, kind, name, *values):
    return f.op(kind, f'call({",".join(values)}) {{"function":"{name}"}}')


def choose(f, kind, condition, yes, no):
    return f.op(kind, f"select({condition},{yes},{no})")


def either(f, left, right):
    return f.op("bool", f"bool.or({left},{right})")


def compare_digit(f, left, right, previous):
    greater = choose(f, "i64", f.compare("gt", left, right), integer(f, 1), previous)
    return choose(f, "i64", f.compare("lt", left, right), integer(f, -1), greater)


def row(f, source, index):
    offset = f.calc("int.mul.checked", index, f.const(26))
    fields = [
        call(f, "i64", "f1", source, f.calc("int.add.checked", offset, f.const(j)))
        for j in (0, 4, 8, 12)
    ]
    ticks = f.call("f2", source, f.calc("int.add.checked", offset, f.const(16)))
    drive_and_instrument = [
        f.cast(
            f.cast(
                f.call("f2", source, f.calc("int.add.checked", offset, f.const(j))),
                "i16",
            ),
            "i64",
        )
        for j in (18, 20, 22, 24)
    ]
    return *fields, ticks, *drive_and_instrument


def load_integer(function, name, buffer_kind, width, signed_kind=None):
    returns = "i64" if signed_kind else "u64"
    f = function(name, [buffer_kind, "u64"], returns)
    buffer, offset = f.args
    raw = f.const(0)
    for index in range(width):
        position = f.cast(f.calc("int.add.checked", offset, f.const(index)), "usize")
        byte = f.cast(f.op("u8", f"buffer.load({buffer},{position})"))
        shifted = f.calc("int.shl.checked", byte, f.const(8 * index))
        raw = f.calc("bit.or", raw, shifted)
    f.ret(f.cast(f.cast(raw, signed_kind), "i64") if signed_kind else raw)
    return f.finish()


def store_integer(function, name, width):
    f = function(name, ["mutbuf", "u64", "u64"], "u64")
    buffer, offset, raw = f.args
    for index in range(width):
        shifted = f.calc("int.shr.checked", raw, f.const(8 * index))
        byte = f.cast(f.calc("bit.and", shifted, f.const(255)), "u8")
        position = f.cast(f.calc("int.add.checked", offset, f.const(index)), "usize")
        f.lines.append(f"  _ = buffer.store({buffer},{position},{byte})")
    f.ret(raw)
    return f.finish()


def absolute(function):
    f = function("f9", ["i64"], "u64")
    value = f.args[0]
    zero = integer(f, 0)
    magnitude = signed(f, "int.sub.checked", zero, value)
    f.ret(f.cast(choose(f, "i64", f.compare("lt", value, zero), magnitude, value)))
    return f.finish()


def functions(function):
    return [
        load_integer(function, "f1", "readbuf", 4, "i32"),
        load_integer(function, "f2", "readbuf", 2),
        load_integer(function, "f3", "mutbuf", 8),
        load_integer(function, "f4", "mutbuf", 2),
        load_integer(function, "f5", "mutbuf", 4),
        store_integer(function, "f6", 2),
        store_integer(function, "f7", 4),
        store_integer(function, "f8", 8),
        absolute(function),
    ]
