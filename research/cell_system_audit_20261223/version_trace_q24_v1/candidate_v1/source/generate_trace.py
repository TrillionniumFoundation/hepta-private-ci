"""Generate the bounded eight-slot kernel. Importing does not render or execute it."""
from emitter import Function, render_module, rounding_function
from generate_validation import load, scalar_function, state_function, slot_function
from generate_validation import transition_function
from wire import Q, MAX_WORD, BIRTH, ADVANCE, READ, FRAME_BYTES, OUTPUT_MAGIC
from wire import INVALID, SHORT_OUTPUT


def entry():
    f = Function("f0", ["readbuf", "mutbuf", "mutbuf"], "u32")
    source, output, workspace = f.args
    lengths = [f.cast(f.op("usize", f"buffer.len({x})"), "u64")
               for x in (source, output, workspace)]
    good = f.conjunction([
        f.compare("eq", lengths[0], f.const(FRAME_BYTES)),
        f.compare("eq", lengths[2], f.const(0)),
    ])
    f.branch(good, "b_capacity", [source, output, workspace, lengths[1]], "b_invalid", [])
    source, output, workspace, capacity = f.block(
        "b_capacity", ["readbuf", "mutbuf", "mutbuf", "u64"]
    )
    f.branch(f.compare("ge", capacity, f.const(FRAME_BYTES)),
             "b_scalar", [source, output, workspace], "b_short", [])
    for block, checker, following in (
        ("b_scalar", "scalar_ok", "b_state"),
        ("b_state", "state_ok", "b_transition"),
    ):
        source, output, workspace = f.block(block, ["readbuf", "mutbuf", "mutbuf"])
        valid = f.compare("eq", f.call(checker, source, kind="u64"), f.const(1))
        f.branch(valid, following, [source, output, workspace], "b_invalid", [])
    source, output, workspace = f.block("b_transition", ["readbuf", "mutbuf", "mutbuf"])
    status = f.call("transition_status", source, kind="u64")
    f.branch(f.compare("eq", status, f.const(0)), "b_values", [source, output],
             "b_status", [status])
    source, output = f.block("b_values", ["readbuf", "mutbuf"])
    operation = load(f, source, 24)
    b, g = load(f, source, 28, signed=True), load(f, source, 29, signed=True)
    birth = f.compare("eq", operation, f.const(BIRTH))
    advance = f.compare("eq", operation, f.const(ADVANCE))
    read = f.compare("eq", operation, f.const(READ))
    state = [load(f, source, 32 + k) for k in range(72)]
    t, revision, v = state[3:6]
    increment = lambda x: f.calc("int.add.checked", x, f.const(1), kind="u64")
    new_version = increment(v)
    result = state[:3] + [
        f.select(advance, increment(t), t, kind="u64"),
        f.select(read, revision, increment(revision), kind="u64"),
        f.select(birth, new_version, v, kind="u64"),
        f.select(birth, v, state[6], kind="u64"),
        f.select(birth, v, state[7], kind="u64"),
    ]
    credits = []
    for j in range(8):
        old = state[8 + 8 * j:16 + 8 * j]
        occupied = f.compare("lt", f.const(j), v)
        e = f.cast(old[5], "i64")
        numerator = f.calc("int.mul.checked", f.const(3, "i64"), e)
        if j == 0:
            numerator = f.calc("int.add.checked", numerator,
                               f.calc("int.mul.checked", f.const(4, "i64"), b))
        updated = list(old)
        updated[3] = increment(old[3]) if j else old[3]
        updated[4] = increment(old[4]) if not j else old[4]
        updated[5] = f.cast(f.call("rne", numerator, f.const(4, "i64")), "u64")
        updated = [f.select(occupied, x, f.const(0), kind="u64") for x in updated]
        if j == 0:
            born = [new_version, t, f.const(MAX_WORD), f.const(0), f.const(0),
                    f.const(0), f.const(1), f.const(0)]
        elif j == 1:
            born = [v, state[9], t, f.const(0), state[12], state[13], f.const(2), f.const(0)]
            existed = f.compare("ne", v, f.const(0))
            born = [f.select(existed, x, f.const(0), kind="u64") for x in born]
        else:
            born = state[8 * j:8 + 8 * j]
        result += [
            f.select(birth, a, f.select(advance, u, x, kind="u64"), kind="u64")
            for a, u, x in zip(born, updated, old, strict=True)
        ]
        product = f.calc("int.mul.checked", e, g)
        credits.append(f.cast(f.call("rne", product, f.const(Q, "i64")), "u64"))
    headers = [f.const(int.from_bytes(OUTPUT_MAGIC, "little"))]
    headers += [load(f, source, k) for k in range(1, 24)]
    # Every value and potential arithmetic failure precedes the sole store block.
    output_values = headers + result + credits
    if len(output_values) != 104:
        raise ValueError("fixed output shape differs")
    for k, value in enumerate(output_values):
        f.store_word(output, k, value)
    f.ret(f.cast(f.const(FRAME_BYTES), "u32"))
    status, = f.block("b_status", ["u64"]); f.ret(f.cast(status, "u32"))
    f.block("b_invalid", []); f.ret(f.cast(f.const(INVALID), "u32"))
    f.block("b_short", []); f.ret(f.cast(f.const(SHORT_OUTPUT), "u32"))
    return f


def functions():
    return [entry(), scalar_function(), state_function(), slot_function(),
            transition_function(), rounding_function()]


def render():
    return render_module(functions(), "version_trace_q24_v1")


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(render())
