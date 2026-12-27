"""Emit the fixed h<=2 dyadic Core, without importing or executing HIA."""

from pathlib import Path

from emitter import Function
from generate_helpers import (
    B, K, VMAX, add, combine_h1, horizon_one_function, hull_function,
    immediate_function, minimum, mul, numeric_function, predictor_function,
    select_function, sub, successors,
)

MODULE = "cell_moment_horizon_dyadic"
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]


def either(f, *conditions):
    result = conditions[0]
    for condition in conditions[1:]:
        result = f.op("bool", f"bool.or({result},{condition})")
    return result


def one_of(f, value, choices):
    return either(f, *(f.compare("eq", value, f.const(choice)) for choice in choices))


def prediction(f, raw, rows, z):
    return f.multi_call("f4", 14, *rows, raw[13 + 2 * z],
                        *(raw[30 + 2 * i + z] for i in range(12)))


def context(raw):
    return [raw[i] for i in (1, 6, 7, 3, 4, 5)]


def final_args(f, output, raw, scores, denominator):
    mass = add(f, raw[16], raw[23])
    return [output] + list(scores) + [denominator, mass, raw[2], raw[3], raw[5], raw[4]]


def future_block(f, name):
    output, *values = f.block(name, ["mutbuf"] + ["u64"] * 86)
    return output, values[:54], values[54:57], values[57], (values[58:72], values[72:86])


def render():
    f = Function("f0", BUFFERS, "u32")
    lengths = [f.compare("eq", f.cast(f.op("usize", f"buffer.len({buffer})")), f.const(size))
               for buffer, size in zip(f.args, (432, 96, 0), strict=True)]
    f.branch(f.both(*lengths), "b1", f.args, "b99", [])

    source, output, _ = f.block("b1", BUFFERS)
    raw = [f.op("u64", f"buffer.load.u64.le({source},{f.cast(f.const(i * 8), 'usize')})")
           for i in range(54)]
    limits = ([1, K, 2, 4, 2, 2, VMAX, VMAX, 2*K, 2*K, 1, 2*K, 15, 2*K, 15, 2*K]
              + [16, 16, 2*B, 16*K*K, 16, 2*B, 16*K*K] * 2 + [4] * 24)
    checks = [f.compare("eq", raw[0], f.const(1)), f.compare("ge", raw[1], f.const(1)),
              f.compare("ge", raw[7], f.const(1)), one_of(f, raw[3], (1, 2, 4)),
              one_of(f, raw[5], (1, 2))]
    checks += [f.compare("le", value, f.const(limit)) for value, limit in zip(raw, limits, strict=True)]
    f.branch(f.both(*checks), "b2", [output] + raw, "b99", [])

    output, *raw = f.block("b2", ["mutbuf"] + ["u64"] * 54)
    scale, q = raw[1], raw[3]
    checks = [f.compare("le", raw[6], raw[7]), f.compare("le", raw[4], raw[5]),
              f.compare("le", add(f, raw[16], raw[23]), f.const(16))]
    for start in (16, 23):
        w, vf, mf, sf, vl, ml, sl = raw[start:start + 7]
        checks += [f.compare("le", vf, w), f.compare("eq", vf, vl)]
        for valid, mean, second in ((vf, mf, sf), (vl, ml, sl)):
            bound = mul(f, scale, valid)
            checks += [f.compare("ge", mean, sub(f, f.const(B), bound)),
                       f.compare("le", mean, add(f, f.const(B), bound)),
                       f.compare("le", second, mul(f, scale, scale, valid))]
    for position in (8, 9, 11, 13, 15):
        checks += [f.compare("ge", raw[position], sub(f, f.const(K), scale)),
                   f.compare("le", raw[position], add(f, f.const(K), scale))]
    actual_valid = f.compare("eq", raw[10], f.const(1))
    checks += [f.compare("eq", raw[position], f.call("f1", actual_valid, raw[position], f.const(K)))
               for position in (8, 9)]
    checks += [either(f, f.compare("lt", raw[12], raw[14]),
                      f.both(f.compare("eq", raw[12], raw[14]), f.compare("lt", raw[13], raw[15])))]
    checks += [f.compare("le", weight, q) for weight in raw[30:]]
    checks += [f.compare("eq", add(f, *raw[start:start + 12]), q) for start in (30, 42)]
    f.branch(f.both(*checks), "b3", [output] + raw, "b99", [])

    output, *raw = f.block("b3", ["mutbuf"] + ["u64"] * 54)
    checks = [f.compare("ge", raw[start + offset + 2],
                        f.call("f2", raw[1], raw[start + offset], raw[start + offset + 1]))
              for start in (16, 23) for offset in (1, 4)]
    f.branch(f.both(*checks), "b4", [output] + raw, "b99", [])

    output, *raw = f.block("b4", ["mutbuf"] + ["u64"] * 54)
    immediate = f.multi_call("f5", 3, *context(raw)[:3], *raw[16:30], *raw[8:11], raw[11])
    a = mul(f, raw[3], raw[5])
    factor = f.call("f1", f.compare("eq", raw[2], f.const(0)), f.const(1),
                    f.call("f1", f.compare("eq", raw[2], f.const(1)), a, mul(f, a, a)))
    denominator = mul(f, f.const(10), raw[1], raw[1], raw[7], factor)
    scaled = [mul(f, factor, value) for value in immediate]
    stop = either(f, f.compare("eq", raw[2], f.const(0)), f.compare("eq", raw[4], f.const(0)),
                  f.compare("eq", add(f, raw[16], raw[23]), f.const(0)))
    f.branch(stop, "b5", final_args(f, output, raw, scaled, denominator),
             "b6", [output] + raw + immediate + [denominator])

    output, *values = f.block("b6", ["mutbuf"] + ["u64"] * 58)
    raw, immediate, denominator = values[:54], values[54:57], values[57]
    children = [prediction(f, raw, raw[16:30], z) for z in range(2)]
    arguments = [output] + raw + immediate + [denominator] + children[0] + children[1]
    f.branch(f.compare("eq", raw[2], f.const(1)), "b8", arguments, "b7", arguments)

    output, raw, immediate, denominator, children = future_block(f, "b8")
    scores = combine_h1(f, context(raw), children, raw[8:11], raw[11], [raw[13], raw[15]], immediate)
    f.jump("b5", final_args(f, output, raw, scores, denominator))

    output, raw, immediate, denominator, children = future_block(f, "b7")
    grandchildren = [[prediction(f, raw, children[z], next_z) for next_z in range(2)] for z in range(2)]
    after = successors(f, raw[8:11], raw[11])
    scores = []
    for action in range(3):
        future = []
        for z in range(2):
            child_scores = f.multi_call("f6", 3, *context(raw), *children[z],
                                        *grandchildren[z][0], *grandchildren[z][1],
                                        *after[action], raw[13 + 2*z], raw[13], raw[15])
            future.append(minimum(f, child_scores))
        scores.append(add(f, mul(f, raw[3], raw[5], raw[3], raw[5], immediate[action]),
                          mul(f, raw[4], add(f, *future))))
    f.jump("b5", final_args(f, output, raw, scores, denominator))

    output, hold, write, reset, denominator, mass, horizon, q, r, g = f.block("b5", ["mutbuf"] + ["u64"] * 9)
    take_write = f.compare("lt", write, hold)
    best = f.call("f1", take_write, write, hold)
    action = f.call("f1", take_write, f.const(1), f.const(0))
    action = f.call("f1", f.compare("lt", reset, best), f.const(2), action)
    positive = f.call("f1", f.compare("gt", mass, f.const(0)), f.const(1), f.const(0))
    f.jump("b9", [output, f.const(1), action, hold, write, reset, denominator, mass, positive, horizon, q, r, g])
    output, *result = f.block("b9", ["mutbuf"] + ["u64"] * 12)
    for position, value in enumerate(result):
        offset = f.cast(f.const(position * 8), "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({output},{offset},{value})")
    f.ret(f.cast(f.const(96), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))

    functions = (f.finish(), select_function(), hull_function(), numeric_function(),
                 predictor_function(), immediate_function(), horizon_one_function())
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


if __name__ == "__main__":
    destination = Path(__file__).with_name(MODULE + ".hepta")
    if destination.exists():
        raise FileExistsError("create-only generated source; preserve an earlier freeze")
    destination.write_text(render())
