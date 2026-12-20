"""Emit IV192 with distinct drive U and instrument W; HIA computes every moment."""

BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
PREFLIGHT = BUFFERS + ["u64", "u64", "i64", "u64", "i64", "u64"]
FOLD = BUFFERS + ["u64", "u64"]
OUTPUT_BYTES = 240


def norm(f, op, x, y):
    return op.signed(
        f,
        "int.add.checked",
        op.signed(f, "int.mul.checked", x, x),
        op.signed(f, "int.mul.checked", y, y),
    )


def dot(f, op, x, y, u, v):
    return op.signed(
        f,
        "int.add.checked",
        op.signed(f, "int.mul.checked", x, u),
        op.signed(f, "int.mul.checked", y, v),
    )


def cross(f, op, x, y, u, v):
    return op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.mul.checked", x, v),
        op.signed(f, "int.mul.checked", y, u),
    )


def add32(f, op, high, low, term):
    """Inline HIA SSA arithmetic; no output-buffer store or host evaluation."""
    bits = f.cast(term)
    term_low = f.calc("bit.and", bits, f.const((1 << 32) - 1))
    term_high = f.cast(
        f.cast(f.calc("int.shr.checked", bits, f.const(32)), "i32"), "i64"
    )
    total_low = f.calc("int.add.checked", low, term_low)
    carry = f.cast(f.calc("int.shr.checked", total_low, f.const(32)), "i64")
    result_high = op.signed(
        f, "int.add.checked", op.signed(f, "int.add.checked", high, term_high), carry
    )
    result_low = f.calc("bit.and", total_low, f.const((1 << 32) - 1))
    return result_high, result_low


def complete(f, op, output, count):
    for magnitude in (24, 56):
        f.call(
            "f17",
            output,
            f.const(152),
            f.const(magnitude),
            f.const(magnitude),
            f.const(0),
        )
    a, b, c, e = [
        f.cast(f.call("f3", output, f.const(offset)), "i64")
        for offset in (16, 48, 80, 112)
    ]
    ac = op.signed(f, "int.mul.checked", a, c)
    be = op.signed(
        f, "int.sub.checked", op.integer(f, 0), op.signed(f, "int.mul.checked", b, e)
    )
    bc = op.signed(f, "int.mul.checked", b, c)
    ae = op.signed(f, "int.mul.checked", a, e)
    for destination, sign_offset, left, right, sign in (
        (184, 176, 24, 88, ac),
        (184, 176, 56, 120, be),
        (216, 208, 56, 88, bc),
        (216, 208, 24, 120, ae),
    ):
        f.call(
            "f18",
            output,
            f.const(destination),
            f.const(sign_offset),
            f.const(left),
            f.const(right),
            sign,
        )
    lam = op.call(
        f,
        "i64",
        "f15",
        output,
        f.const(152),
        f.const(184),
        f.const(176),
        op.integer(f, 64),
        op.integer(f, 512),
    )
    omg = op.call(
        f,
        "i64",
        "f15",
        output,
        f.const(152),
        f.const(216),
        f.const(208),
        op.integer(f, -768),
        op.integer(f, 768),
    )
    for offset, value in ((0, f.const(1)), (4, f.const(1)), (12, count)):
        f.call("f7", output, f.const(offset), value)
    f.call("f6", output, f.const(8), f.cast(lam))
    f.call("f6", output, f.const(10), f.cast(omg))
    f.ret(f.cast(f.const(OUTPUT_BYTES), "u32"))


def entry(function, op):
    f = function("f0", BUFFERS, "u32")
    source, output, workspace = f.args
    exact = [
        f.compare("eq", f.cast(f.op("usize", f"buffer.len({buffer})")), f.const(size))
        for buffer, size in ((workspace, 16), (output, OUTPUT_BYTES))
    ]
    f.branch(f.both(*exact), "b1", f.args, "b99", [])
    source, output, workspace = f.block("b1", BUFFERS)
    count = f.call("f3", workspace, f.const(0))
    lam = f.call("f4", workspace, f.const(8))
    omg = f.cast(f.cast(f.call("f4", workspace, f.const(10)), "i16"), "i64")
    version = f.call("f5", workspace, f.const(12))
    valid = f.both(
        f.compare("le", count, f.const(512)),
        f.compare("ge", lam, f.const(64)),
        f.compare("le", lam, f.const(512)),
        f.compare("le", f.call("f9", omg), f.const(768)),
        f.compare("eq", version, f.const(1)),
    )
    f.branch(valid, "b2", [source, output, workspace, count], "b99", [])
    source, output, workspace, count = f.block("b2", BUFFERS + ["u64"])
    actual = f.cast(f.op("usize", f"buffer.len({source})"))
    valid = f.compare("eq", actual, f.calc("int.mul.checked", count, f.const(26)))
    initial = [
        source,
        output,
        workspace,
        count,
        f.const(0),
        op.integer(f, 0),
        f.const(0),
        op.integer(f, 0),
        f.const(0),
    ]
    f.branch(valid, "b3", initial, "b99", [])
    source, output, workspace, count, index, ah, al, bh, bl = f.block("b3", PREFLIGHT)
    state = [source, output, workspace, count, index, ah, al, bh, bl]
    f.branch(f.compare("ge", index, count), "b5", state, "b4", state)
    source, output, workspace, count, index, ah, al, bh, bl = f.block("b4", PREFLIGHT)
    hx, hy, zx, zy, tick, ux, uy, wx, wy = op.row(f, source, index)
    valid = f.both(
        *[
            f.compare("le", f.call("f9", value), f.const(bound))
            for value, bound in (
                (hx, 1 << 27),
                (hy, 1 << 27),
                (zx, 1 << 27),
                (zy, 1 << 27),
                (ux, 4096),
                (uy, 4096),
                (wx, 4096),
                (wy, 4096),
            )
        ],
        f.compare("le", tick, f.const(512)),
    )
    state = [source, output, workspace, count, index, ah, al, bh, bl]
    f.branch(valid, "b41", state, "b99", [])
    source, output, workspace, count, index, ah, al, bh, bl = f.block("b41", PREFLIGHT)
    hx, hy, zx, zy, _, _, _, _, _ = op.row(f, source, index)
    valid = f.both(
        f.compare("le", norm(f, op, hx, hy), op.integer(f, 1 << 54)),
        f.compare("le", norm(f, op, zx, zy), op.integer(f, 1 << 54)),
    )
    state = [source, output, workspace, count, index, ah, al, bh, bl]
    f.branch(valid, "b42", state, "b99", [])
    source, output, workspace, count, index, ah, al, bh, bl = f.block("b42", PREFLIGHT)
    _, _, zx, zy, tick, _, _, wx, wy = op.row(f, source, index)
    t2 = f.cast(f.calc("int.mul.checked", tick, tick), "i64")
    aterm = op.signed(f, "int.mul.checked", dot(f, op, wx, wy, zx, zy), t2)
    bterm = op.signed(f, "int.mul.checked", cross(f, op, wx, wy, zx, zy), t2)
    ah, al = add32(f, op, ah, al, aterm)
    bh, bl = add32(f, op, bh, bl, bterm)
    f.jump(
        "b3",
        [
            source,
            output,
            workspace,
            count,
            f.calc("int.add.checked", index, f.const(1)),
            ah,
            al,
            bh,
            bl,
        ],
    )
    source, output, workspace, count, index, ah, al, bh, bl = f.block("b5", PREFLIGHT)
    zero = f.both(
        f.compare("eq", ah, op.integer(f, 0)),
        f.compare("eq", al, f.const(0)),
        f.compare("eq", bh, op.integer(f, 0)),
        f.compare("eq", bl, f.const(0)),
    )
    f.branch(zero, "b98", [], "b6", [source, output, workspace, count])
    source, output, workspace, count = f.block("b6", BUFFERS + ["u64"])
    for offset in range(0, OUTPUT_BYTES, 8):
        f.call("f8", output, f.const(offset), f.const(0))
    f.jump("b7", [source, output, workspace, count, f.const(0)])
    source, output, workspace, count, index = f.block("b7", FOLD)
    f.branch(
        f.compare("ge", index, count),
        "b9",
        [output, count],
        "b8",
        [source, output, workspace, count, index],
    )
    source, output, workspace, count, index = f.block("b8", FOLD)
    hx, hy, zx, zy, tick, ux, uy, wx, wy = op.row(f, source, index)
    scale = op.signed(f, "int.mul.checked", f.cast(tick, "i64"), op.integer(f, 16))
    rx = op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.sub.checked", zx, hx),
        op.signed(f, "int.mul.checked", scale, ux),
    )
    ry = op.signed(
        f,
        "int.sub.checked",
        op.signed(f, "int.sub.checked", zy, hy),
        op.signed(f, "int.mul.checked", scale, uy),
    )
    t2 = f.calc("int.mul.checked", tick, tick)
    t16 = f.calc("int.mul.checked", tick, f.const(65536))
    cterm = op.signed(
        f, "int.sub.checked", op.integer(f, 0), dot(f, op, wx, wy, rx, ry)
    )
    for magnitude, sign, value, factor in (
        (24, 16, dot(f, op, wx, wy, zx, zy), t2),
        (56, 48, cross(f, op, wx, wy, zx, zy), t2),
        (88, 80, cterm, t16),
        (120, 112, cross(f, op, wx, wy, rx, ry), t16),
    ):
        f.call("f12", output, f.const(magnitude), f.const(sign), value, factor)
    energy = f.calc("int.mul.checked", t2, f.cast(norm(f, op, wx, wy)))
    energy = f.calc("int.add.checked", f.call("f3", output, f.const(144)), energy)
    f.call("f8", output, f.const(144), energy)
    f.jump(
        "b7",
        [
            source,
            output,
            workspace,
            count,
            f.calc("int.add.checked", index, f.const(1)),
        ],
    )
    output, count = f.block("b9", ["mutbuf", "u64"])
    complete(f, op, output, count)
    f.block("b98", [])
    f.ret(f.cast(f.const(0), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    return f.finish()
