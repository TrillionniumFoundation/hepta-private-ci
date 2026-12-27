"""Generate the A1 fixed-batch 25-parameter projected update kernel."""
from emitter import Function, entry_prefix, entry_finish, header_conditions
from emitter import range_function, render_module, rounding_function
from wire import Q, N, P, PHI_MAX, RECORD_WORDS
from wire import UPDATE_INPUT_MAGIC, UPDATE_OUTPUT_MAGIC, UPDATE_INPUT_WORDS, UPDATE_OUTPUT_WORDS

def record_function():
    f = Function("record_ok", ["readbuf", "u64"], "u64")
    source, base = f.args
    tests = []
    for offset in (0, 4):
        value = f.load_word(source, f.calc("int.add.checked", base, f.const(offset), kind="u64"))
        for j in range(1, 4):
            word = f.load_word(source, f.calc("int.add.checked", base, f.const(offset + j), kind="u64"))
            value = f.calc("bit.or", value, word, kind="u64")
        tests.append(f.compare("ne", value, f.const(0)))
    for j in range(4):
        word = f.load_word(source, f.calc("int.add.checked", base, f.const(8 + j), kind="u64"))
        tests.append(f.compare("eq", word, f.load_word(source, f.const(16 + j))))
    score = f.load_int(source, f.calc("int.add.checked", base, f.const(12), kind="u64"))
    label = f.load_int(source, f.calc("int.add.checked", base, f.const(13), kind="u64"))
    tests += [f.compare("ge", score, f.const(0, "i64")),
              f.compare("le", score, f.const(Q, "i64"))]
    zero_label = f.compare("eq", label, f.const(0, "i64"))
    one_label = f.compare("eq", label, f.const(Q, "i64"))
    tests.append(f.op("bool", f"bool.or({zero_label},{one_label})"))
    first_phi = f.calc("int.add.checked", base, f.const(14), kind="u64")
    valid_phi = f.call("range_ok", source, first_phi, f.const(24),
                       f.const(-PHI_MAX, "i64"), f.const(PHI_MAX, "i64"), kind="u64")
    tests.append(f.compare("eq", valid_phi, f.const(1)))
    last_phi = f.load_int(source, f.calc("int.add.checked", base, f.const(38), kind="u64"))
    tests.append(f.compare("eq", last_phi, f.const(Q, "i64")))
    f.ret(f.select(f.conjunction(tests), f.const(1), f.const(0), kind="u64"))
    return f

def input_function():
    f = Function("input_ok", ["readbuf"], "u64")
    source = f.args[0]
    tests = header_conditions(f, source, UPDATE_INPUT_MAGIC, 2)
    for start, count, low, high in (
        (24, 24, -Q, Q), (48, 1, Q // 4, 3 * Q // 4),
        (49, 24, -Q, Q), (73, 1, Q // 4, 3 * Q // 4),
    ):
        value = f.call("range_ok", source, f.const(start), f.const(count),
                       f.const(low, "i64"), f.const(high, "i64"), kind="u64")
        tests.append(f.compare("eq", value, f.const(1)))
    f.branch(f.conjunction(tests), "b1", [source, f.const(0)], "b_fail", [])
    source, index = f.block("b1", ["readbuf", "u64"])
    f.branch(f.compare("lt", index, f.const(N)), "b2", [source, index], "b_done", [])
    source, index = f.block("b2", ["readbuf", "u64"])
    base = f.calc("int.add.checked", f.const(74),
                  f.calc("int.mul.checked", index, f.const(RECORD_WORDS), kind="u64"),
                  kind="u64")
    valid = f.compare("eq", f.call("record_ok", source, base, kind="u64"), f.const(1))
    following = f.calc("int.add.checked", index, f.const(1), kind="u64")
    f.branch(valid, "b1", [source, following], "b_fail", [])
    f.block("b_done", []); f.ret(f.const(1))
    f.block("b_fail", []); f.ret(f.const(0))
    return f

def gradient_function():
    f = Function("gradient", ["readbuf", "u64"], "i64")
    source, parameter = f.args
    f.jump("b1", [source, parameter, f.const(0), f.const(0, "i64")])
    source, parameter, index, total = f.block("b1", ["readbuf", "u64", "u64", "i64"])
    f.branch(f.compare("lt", index, f.const(N)), "b2",
             [source, parameter, index, total], "b3", [source, parameter, total])
    source, parameter, index, total = f.block("b2", ["readbuf", "u64", "u64", "i64"])
    base = f.calc("int.add.checked", f.const(74),
                  f.calc("int.mul.checked", index, f.const(RECORD_WORDS), kind="u64"),
                  kind="u64")
    score = f.load_int(source, f.calc("int.add.checked", base, f.const(12), kind="u64"))
    label = f.load_int(source, f.calc("int.add.checked", base, f.const(13), kind="u64"))
    phi_word = f.calc("int.add.checked", base,
                      f.calc("int.add.checked", f.const(14), parameter, kind="u64"),
                      kind="u64")
    phi = f.load_int(source, phi_word)
    residual = f.calc("int.sub.checked", score, label)
    product = f.calc("int.mul.checked", residual, phi)
    rounded = f.call("rne", product, f.const(Q, "i64"))
    f.jump("b1", [source, parameter,
                  f.calc("int.add.checked", index, f.const(1), kind="u64"),
                  f.calc("int.add.checked", total, rounded)])
    source, parameter, total = f.block("b3", ["readbuf", "u64", "i64"])
    theta = f.load_int(source, f.calc("int.add.checked", f.const(24), parameter, kind="u64"))
    parent = f.load_int(source, f.calc("int.add.checked", f.const(49), parameter, kind="u64"))
    regularizer = f.call("rne", f.calc("int.sub.checked", theta, parent), f.const(1024, "i64"))
    mean = f.call("rne", total, f.const(N, "i64"))
    f.ret(f.calc("int.add.checked", mean, regularizer))
    return f

def functions():
    f, source, output = entry_prefix(UPDATE_INPUT_WORDS * 8, UPDATE_OUTPUT_WORDS * 8)
    gradients = [f.call("gradient", source, f.const(j)) for j in range(P)]
    candidates = []
    for j, gradient in enumerate(gradients):
        theta = f.load_int(source, f.const(24 + j))
        numerator = f.calc("int.sub.checked",
                           f.calc("int.mul.checked", f.const(2, "i64"), theta), gradient)
        rounded = f.call("rne", numerator, f.const(2, "i64"))
        lower = f.const(Q // 4 if j == 24 else -Q, "i64")
        upper = f.const(3 * Q // 4 if j == 24 else Q, "i64")
        low_clipped = f.select(f.compare("lt", rounded, lower), lower, rounded)
        candidates.append(f.select(f.compare("gt", low_clipped, upper), upper, low_clipped))
    entry_finish(f, source, output, UPDATE_OUTPUT_MAGIC, candidates + gradients,
                 UPDATE_OUTPUT_WORDS * 8)
    return [f, input_function(), record_function(), range_function(),
            rounding_function(), gradient_function()]

def render():
    return render_module(functions(), "learn_update_a1_v1")

if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    with arguments.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(render())
