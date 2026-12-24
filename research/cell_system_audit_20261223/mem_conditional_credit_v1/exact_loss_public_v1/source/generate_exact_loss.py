"""Static Core emitter for a new exact same-prefix loss delta; no implicit calls."""
from emitter import Function, render_module

Q = 1 << 24
FRAME_BYTES = 192
MODULE = "mem_direct_quarter_exact_loss_v1"


def _load(f, source, index):
    return f.load_word(source, f.const(index))


def _nonzero(f, words):
    value = words[0]
    for word in words[1:]:
        value = f.calc("bit.or", value, word, kind="u64")
    return f.compare("ne", value, f.const(0))


def entry():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    source, output, workspace = f.args
    lengths = [f.cast(f.op("usize", f"buffer.len({buf})"), "u64")
               for buf in (source, output, workspace)]
    shape = f.conjunction([
        f.compare("eq", lengths[0], f.const(FRAME_BYTES)),
        f.compare("eq", lengths[2], f.const(0)),
    ])
    f.branch(shape, "b_capacity", [source, output, lengths[1]], "b_reject", [])
    source, output, capacity = f.block("b_capacity", ["readbuf", "mutbuf", "u64"])
    f.branch(f.compare("ge", capacity, f.const(FRAME_BYTES)),
             "b_header", [source, output], "b_reject", [])

    source, output = f.block("b_header", ["readbuf", "mutbuf"])
    words = [_load(f, source, i) for i in range(24)]
    checks = [
        f.compare("eq", words[0], f.const(int.from_bytes(b"HPMCLI01", "little"))),
        f.compare("eq", words[1], f.const(1)),
        _nonzero(f, words[6:10]),
        _nonzero(f, words[10:14]),
    ]
    checks.extend(f.compare("eq", words[i], f.const(0)) for i in range(14, 24))
    f.branch(f.conjunction(checks), "b_scalars", [source, output], "b_reject", [])

    source, output = f.block("b_scalars", ["readbuf", "mutbuf"])
    n = _load(f, source, 2)
    old = f.cast(_load(f, source, 3), "i64")
    new = f.cast(_load(f, source, 4), "i64")
    targets = f.cast(_load(f, source, 5), "i64")
    domain = f.conjunction([
        f.compare("ge", n, f.const(1)),
        f.compare("le", n, f.const(256)),
        f.compare("ge", old, f.const(-Q, "i64")),
        f.compare("le", old, f.const(Q, "i64")),
        f.compare("ge", new, f.const(-Q, "i64")),
        f.compare("le", new, f.const(Q, "i64")),
    ])
    f.branch(domain, "b_grid", [source, output, n, old, new, targets], "b_reject", [])

    source, output, n, old, new, targets = f.block(
        "b_grid", ["readbuf", "mutbuf", "u64", "i64", "i64", "i64"])
    old_rem = f.calc("int.rem.checked", old, f.const(4, "i64"))
    new_rem = f.calc("int.rem.checked", new, f.const(4, "i64"))
    grid = f.conjunction([
        f.compare("eq", old_rem, f.const(0, "i64")),
        f.compare("eq", new_rem, f.const(0, "i64")),
    ])
    f.branch(grid, "b_sum", [source, output, n, old, new, targets], "b_reject", [])

    source, output, n, old, new, targets = f.block(
        "b_sum", ["readbuf", "mutbuf", "u64", "i64", "i64", "i64"])
    n_signed = f.cast(n, "i64")
    bound = f.calc("int.mul.checked", n_signed, f.const(Q // 4, "i64"))
    lower = f.calc("int.neg.checked", bound)
    valid_sum = f.conjunction([
        f.compare("ge", targets, lower),
        f.compare("le", targets, bound),
    ])
    # No abs/negation or arithmetic on untrusted targets occurs before this branch.
    f.branch(valid_sum, "b_values",
             [source, output, n_signed, old, new, targets], "b_reject", [])

    source, output, n, old, new, targets = f.block(
        "b_values", ["readbuf", "mutbuf", "i64", "i64", "i64", "i64"])
    old_value = f.calc("int.div.checked", old, f.const(4, "i64"))
    new_value = f.calc("int.div.checked", new, f.const(4, "i64"))
    change = f.calc("int.sub.checked", new_value, old_value)
    total = f.calc("int.add.checked", new_value, old_value)
    weighted = f.calc("int.mul.checked", n, total)
    doubled = f.calc("int.mul.checked", targets, f.const(2, "i64"))
    factor = f.calc("int.sub.checked", weighted, doubled)
    delta = f.calc("int.mul.checked", change, factor)
    negative = f.compare("lt", delta, f.const(0, "i64"))
    positive = f.compare("gt", delta, f.const(0, "i64"))
    nonnegative = f.select(positive, f.const(2), f.const(0), kind="u64")
    relation = f.select(negative, f.const(1), nonnegative, kind="u64")
    result = [_load(f, source, i) for i in range(24)]
    result[0] = f.const(int.from_bytes(b"HPMCLO01", "little"))
    result[14] = f.cast(delta, "u64")
    result[15] = relation
    # All loads, guards and bounded signed arithmetic finish before any store.
    for index, word in enumerate(result):
        f.store_word(output, index, word)
    f.ret(f.cast(f.const(FRAME_BYTES), "u32"))

    f.block("b_reject", [])
    f.ret(f.cast(f.const(0), "u32"))
    return f


def render():
    return render_module([entry()], MODULE)


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(render())
