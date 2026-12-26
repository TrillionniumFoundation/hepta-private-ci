"""Text-only direct-quarter Core generator; importing never renders or executes."""
from emitter import Function, render_module

Q = 1 << 24
INPUT_MAGIC = b"HPMDWI01"
OUTPUT_MAGIC = b"HPMDWO01"
FRAME_BYTES = 128
INVALID_FRAME = 0xffffffff
SHORT_OUTPUT = 0xfffffffe
INVALID_PARAMETER = 0xfffffffd


def _load(function, source, index):
    return function.load_word(source, function.const(index))


def _nonzero_id(function, words):
    value = words[0]
    for word in words[1:]:
        value = function.calc("bit.or", value, word, kind="u64")
    return function.compare("ne", value, function.const(0))


def entry():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    source, output, workspace = f.args
    lengths = [f.cast(f.op("usize", f"buffer.len({buf})"), "u64")
               for buf in (source, output, workspace)]
    shape = f.conjunction([
        f.compare("eq", lengths[0], f.const(FRAME_BYTES)),
        f.compare("eq", lengths[2], f.const(0)),
    ])
    f.branch(shape, "b_capacity", [source, output, lengths[1]], "b_bad_frame", [])
    source, output, capacity = f.block("b_capacity", ["readbuf", "mutbuf", "u64"])
    f.branch(f.compare("ge", capacity, f.const(FRAME_BYTES)),
             "b_header", [source, output], "b_short", [])

    source, output = f.block("b_header", ["readbuf", "mutbuf"])
    words = [_load(f, source, i) for i in range(16)]
    checks = [
        f.compare("eq", words[0], f.const(int.from_bytes(INPUT_MAGIC, "little"))),
        f.compare("eq", words[1], f.const(1)),
        _nonzero_id(f, words[4:8]),
        _nonzero_id(f, words[8:12]),
    ]
    checks.extend(f.compare("eq", words[i], f.const(0)) for i in (3, 12, 13, 14, 15))
    f.branch(f.conjunction(checks), "b_parameter", [source, output], "b_bad_frame", [])

    source, output = f.block("b_parameter", ["readbuf", "mutbuf"])
    theta = f.cast(_load(f, source, 2), "i64")
    bounded = f.conjunction([
        f.compare("ge", theta, f.const(-Q, "i64")),
        f.compare("le", theta, f.const(Q, "i64")),
    ])
    f.branch(bounded, "b_grid", [source, output, theta], "b_bad_parameter", [])

    source, output, theta = f.block("b_grid", ["readbuf", "mutbuf", "i64"])
    remainder = f.calc("int.rem.checked", theta, f.const(4, "i64"))
    f.branch(f.compare("eq", remainder, f.const(0, "i64")),
             "b_values", [source, output, theta], "b_bad_parameter", [])

    source, output, theta = f.block("b_values", ["readbuf", "mutbuf", "i64"])
    # |theta| <= Q; divisor 4; theta is on 4Z. No overflow, rounding or saturation.
    value = f.calc("int.div.checked", theta, f.const(4, "i64"))
    result = [_load(f, source, i) for i in range(16)]
    result[0] = f.const(int.from_bytes(OUTPUT_MAGIC, "little"))
    result[3] = f.cast(value, "u64")
    # All validation, loads and arithmetic precede every output store.
    for i, word in enumerate(result):
        f.store_word(output, i, word)
    f.ret(f.cast(f.const(FRAME_BYTES), "u32"))

    for label, status in [
        ("b_bad_frame", INVALID_FRAME),
        ("b_short", SHORT_OUTPUT),
        ("b_bad_parameter", INVALID_PARAMETER),
    ]:
        f.block(label, [])
        f.ret(f.cast(f.const(status), "u32"))
    return f


def render():
    return render_module([entry()], "mem_direct_bias_quarter_q24_v1")


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    options = parser.parse_args()
    with options.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(render())
