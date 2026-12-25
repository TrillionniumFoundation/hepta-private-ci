"""Generate the independently versioned, fixed 16x12 A1 eligibility kernel."""
from emitter import (
    Function, entry_prefix, entry_finish, header_conditions, range_function,
    render_module, rounding_function,
)
from wire import Q, N, D, X_MAX, ELIG_INPUT_MAGIC, ELIG_OUTPUT_MAGIC
from wire import ELIG_INPUT_WORDS, ELIG_OUTPUT_WORDS

def input_function():
    f = Function("input_ok", ["readbuf"], "u64")
    source = f.args[0]
    tests = header_conditions(f, source, ELIG_INPUT_MAGIC, 1)
    for start, count, lower, upper in (
        (24, 48, -Q, Q), (72, 1, Q // 4, 3 * Q // 4),
        (73, N * D, -X_MAX, X_MAX),
    ):
        result = f.call("range_ok", source, f.const(start), f.const(count),
                        f.const(lower, "i64"), f.const(upper, "i64"), kind="u64")
        tests.append(f.compare("eq", result, f.const(1)))
    f.ret(f.select(f.conjunction(tests), f.const(1), f.const(0), kind="u64"))
    return f

def dot_function():
    f = Function("dot", ["readbuf", "u64", "u64"], "i64")
    source, row, parameter_base = f.args
    f.jump("b1", [source, row, parameter_base, f.const(0), f.const(0, "i64")])
    source, row, parameter_base, j, total = f.block(
        "b1", ["readbuf", "u64", "u64", "u64", "i64"]
    )
    f.branch(f.compare("lt", j, f.const(D)), "b2",
             [source, row, parameter_base, j, total], "b3", [total])
    source, row, parameter_base, j, total = f.block(
        "b2", ["readbuf", "u64", "u64", "u64", "i64"]
    )
    weight_word = f.calc("int.add.checked", parameter_base, j, kind="u64")
    source_word = f.calc("int.add.checked", f.const(73),
                        f.calc("int.add.checked",
                               f.calc("int.mul.checked", row, f.const(D), kind="u64"),
                               j, kind="u64"), kind="u64")
    product = f.calc("int.mul.checked", f.load_int(source, weight_word),
                     f.load_int(source, source_word))
    following = f.calc("int.add.checked", j, f.const(1), kind="u64")
    f.jump("b1", [source, row, parameter_base, following,
                  f.calc("int.add.checked", total, product)])
    total, = f.block("b3", ["i64"])
    f.ret(f.call("rne", total, f.const(Q, "i64")))
    return f

def weight_function():
    f = Function("weight", ["readbuf", "u64", "u64"], "i64")
    source, row, predecessor = f.args
    query = f.call("dot", source, row, f.const(24))
    key = f.call("dot", source, predecessor, f.const(36))
    score = f.call("rne", f.calc("int.mul.checked", query, key), f.const(Q, "i64"))
    # The declared domain proves -Q/16 <= score <= Q/16, so clamp is inactive.
    positive = f.calc("int.add.checked", f.const(Q, "i64"), score)
    separation = f.calc("int.sub.checked", row, predecessor, kind="u64")
    elapsed = f.calc("int.mul.checked", separation, f.const(160000), kind="u64")
    distance = f.calc("int.add.checked", f.const(1),
                      f.calc("int.div.checked", elapsed, f.const(100000), kind="u64"),
                      kind="u64")
    f.ret(f.calc("int.div.checked", positive, f.cast(distance, "i64")))
    return f

def mu_function():
    f = Function("mu", ["readbuf", "u64", "u64"], "i64")
    source, row, column = f.args
    zero = f.const(0, "i64")
    f.jump("b1", [source, row, column, f.const(0), zero, zero])
    source, row, column, predecessor, numerator, denominator = f.block(
        "b1", ["readbuf", "u64", "u64", "u64", "i64", "i64"]
    )
    f.branch(f.compare("le", predecessor, row), "b2",
             [source, row, column, predecessor, numerator, denominator],
             "b3", [numerator, denominator])
    source, row, column, predecessor, numerator, denominator = f.block(
        "b2", ["readbuf", "u64", "u64", "u64", "i64", "i64"]
    )
    weight = f.call("weight", source, row, predecessor)
    word = f.calc("int.add.checked", f.const(73),
                  f.calc("int.add.checked",
                         f.calc("int.mul.checked", predecessor, f.const(D), kind="u64"),
                         column, kind="u64"), kind="u64")
    product = f.calc("int.mul.checked", weight, f.load_int(source, word))
    f.jump("b1", [source, row, column,
                  f.calc("int.add.checked", predecessor, f.const(1), kind="u64"),
                  f.calc("int.add.checked", numerator, product),
                  f.calc("int.add.checked", denominator, weight)])
    numerator, denominator = f.block("b3", ["i64", "i64"])
    f.ret(f.call("rne", numerator, denominator))
    return f

def phi_function(name, value_path):
    f = Function(name, ["readbuf", "u64"], "i64")
    source, column = f.args
    f.jump("b1", [source, column, f.const(0), f.const(0, "i64")])
    source, column, row, total = f.block("b1", ["readbuf", "u64", "u64", "i64"])
    f.branch(f.compare("lt", row, f.const(N)), "b2", [source, column, row, total],
             "b3", [total])
    source, column, row, total = f.block("b2", ["readbuf", "u64", "u64", "i64"])
    if value_path:
        value = f.call("mu", source, row, column)
    else:
        word = f.calc("int.add.checked", f.const(73),
                      f.calc("int.add.checked",
                             f.calc("int.mul.checked", row, f.const(D), kind="u64"),
                             column, kind="u64"), kind="u64")
        value = f.load_int(source, word)
    f.jump("b1", [source, column,
                  f.calc("int.add.checked", row, f.const(1), kind="u64"),
                  f.calc("int.add.checked", total, value)])
    total, = f.block("b3", ["i64"])
    f.ret(f.call("rne", total, f.const(2 * N, "i64")))
    return f

def functions():
    f, source, output = entry_prefix(ELIG_INPUT_WORDS * 8, ELIG_OUTPUT_WORDS * 8)
    values = [f.call("phi_value", source, f.const(j)) for j in range(D)]
    values += [f.call("phi_local", source, f.const(j)) for j in range(D)]
    values.append(f.const(Q, "i64"))
    values += [f.call("dot", source, f.const(i), f.const(24)) for i in range(N)]
    values += [f.call("dot", source, f.const(i), f.const(36)) for i in range(N)]
    values += [f.call("weight", source, f.const(i), f.const(k))
               for i in range(N) for k in range(i + 1)]
    entry_finish(f, source, output, ELIG_OUTPUT_MAGIC, values, ELIG_OUTPUT_WORDS * 8)
    return [f, input_function(), range_function(), rounding_function(),
            dot_function(), weight_function(), mu_function(),
            phi_function("phi_value", True), phi_function("phi_local", False)]

def render():
    return render_module(functions(), "learn_eligibility_a1_v1")

if __name__ == "__main__":
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    with arguments.output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(render())
