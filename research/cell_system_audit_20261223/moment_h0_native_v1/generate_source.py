"""Emit exact h=0 values; no observed input, interpreter or host numeric kernel."""

from pathlib import Path

from emitter import Function

MODULE = "cell_moment_h0"
K, B, VMAX = 2048, 1 << 23, 1 << 22
BUFFERS = ["readbuf", "mutbuf", "mutbuf"]
WORDS = ["u64"] * 14


def add(f, *values):
    result = values[0]
    for value in values[1:]:
        result = f.calc("int.add.checked", result, value)
    return result


def mul(f, *values):
    result = values[0]
    for value in values[1:]:
        result = f.calc("int.mul.checked", result, value)
    return result


def select_function():
    f = Function("f1", ["bool", "u64", "u64"], "u64")
    condition, yes, no = f.args
    f.branch(condition, "b1", [yes], "b2", [no])
    f.ret(f.block("b1", ["u64"])[0])
    f.ret(f.block("b2", ["u64"])[0])
    return f.finish()


def hull_function():
    f = Function("f2", ["u64"] * 3, "u64")
    scale, valid, mean = f.args
    f.branch(f.compare("eq", valid, f.const(0)), "b99", [], "b1", f.args)
    scale, valid, mean = f.block("b1", ["u64"] * 3)
    f.branch(f.compare("ge", mean, f.const(B)), "b2", [scale, valid, mean],
             "b3", [scale, valid, mean])
    scale, valid, mean = f.block("b2", ["u64"] * 3)
    magnitude = f.calc("int.sub.checked", mean, f.const(B))
    f.jump("b4", [scale, valid, magnitude])
    scale, valid, mean = f.block("b3", ["u64"] * 3)
    magnitude = f.calc("int.sub.checked", f.const(B), mean)
    f.jump("b4", [scale, valid, magnitude])
    scale, valid, magnitude = f.block("b4", ["u64"] * 3)
    quotient = f.const(0)
    for bit in range(11, -1, -1):
        candidate = add(f, quotient, f.const(1 << bit))
        fits = f.both(f.compare("le", candidate, scale),
                      f.compare("le", mul(f, candidate, valid), magnitude))
        quotient = f.call("f1", fits, candidate, quotient)
    remainder = f.calc("int.sub.checked", magnitude, mul(f, quotient, valid))
    lower = add(f, mul(f, quotient, quotient, valid),
                mul(f, add(f, mul(f, f.const(2), quotient), f.const(1)), remainder))
    f.ret(lower)
    f.block("b99", [])
    f.ret(f.const(0))
    return f.finish()


def numeric_function():
    f = Function("f3", ["u64"] * 4, "u64")
    value, mean, second, mass = f.args
    positive = add(f, mul(f, value, value, mass), mul(f, f.const(K * K), mass),
                   mul(f, f.const(2 * B), value), mul(f, f.const(2 * K), mean), second)
    negative = add(f, mul(f, f.const(2 * K), value, mass),
                   mul(f, f.const(2), value, mean), f.const(2 * K * B))
    f.ret(f.calc("int.sub.checked", positive, negative))
    return f.finish()


def score(f, values, first, latest, valid, calls):
    scale, mass, vf, mf, sf, vl, ml, sl, p, v, *_ = values
    terms = [f.call("f3", x, m, s, mass)
             for x, m, s in ((first, mf, sf), (latest, ml, sl))]
    is_valid = f.compare("eq", valid, f.const(1))
    validity = add(f, *(f.call("f1", is_valid, f.calc("int.sub.checked", mass, vi), vi)
                        for vi in (vf, vl)))
    scale2 = mul(f, scale, scale)
    error = mul(f, v, add(f, *terms, mul(f, scale2, validity)))
    return add(f, error, mul(f, f.const(2), scale2, p, calls, mass))


def render():
    f = Function("f0", BUFFERS, "u32")
    lengths = [f.compare("eq", f.cast(f.op("usize", f"buffer.len({buf})")), f.const(size))
               for buf, size in zip(f.args, (120, 64, 0), strict=True)]
    f.branch(f.both(*lengths), "b1", f.args, "b99", [])
    source, output, _ = f.block("b1", BUFFERS)
    raw = [f.op("u64", f"buffer.load.u64.le({source},{f.cast(f.const(i * 8), 'usize')})")
           for i in range(15)]
    limits = [K, 4096, 4096, 2 * B, 1 << 34, 4096, 2 * B, 1 << 34,
              VMAX, VMAX, 2 * K, 2 * K, 1, 2 * K]
    checks = [f.compare("eq", raw[0], f.const(1)),
              f.compare("ge", raw[1], f.const(1)), f.compare("ge", raw[10], f.const(1))]
    checks += [f.compare("le", word, f.const(limit))
               for word, limit in zip(raw[1:], limits, strict=True)]
    f.branch(f.both(*checks), "b2", [output] + raw[1:], "b99", [])
    output, *values = f.block("b2", ["mutbuf"] + WORDS)
    scale, mass, vf, mf, sf, vl, ml, sl, p, v, first, latest, valid, payload = values
    checks = [f.compare("le", vf, mass), f.compare("le", vl, mass),
              f.compare("eq", vf, vl), f.compare("le", p, v)]
    for vi, mi, si in ((vf, mf, sf), (vl, ml, sl)):
        bound = mul(f, scale, vi)
        checks += [f.compare("ge", mi, f.calc("int.sub.checked", f.const(B), bound)),
                   f.compare("le", mi, add(f, f.const(B), bound)),
                   f.compare("le", si, mul(f, scale, scale, vi))]
    for value in (first, latest, payload):
        checks += [f.compare("ge", value, f.calc("int.sub.checked", f.const(K), scale)),
                   f.compare("le", value, add(f, f.const(K), scale))]
    actual_valid = f.compare("eq", valid, f.const(1))
    checks += [f.compare("eq", value, f.call("f1", actual_valid, value, f.const(K)))
               for value in (first, latest)]
    f.branch(f.both(*checks), "b3", [output] + values, "b99", [])
    output, *values = f.block("b3", ["mutbuf"] + WORDS)
    scale, mass, vf, mf, sf, vl, ml, sl, p, v, first, latest, valid, payload = values
    hull = [f.compare("ge", si, f.call("f2", scale, vi, mi))
            for vi, mi, si in ((vf, mf, sf), (vl, ml, sl))]
    f.branch(f.both(*hull), "b4", [output] + values, "b99", [])
    output, *values = f.block("b4", ["mutbuf"] + WORDS)
    scale, mass, _, _, _, _, _, _, _, v, first, latest, valid, payload = values
    write_first = f.call("f1", f.compare("eq", valid, f.const(1)), first, payload)
    write_calls = f.calc("int.sub.checked", f.const(5), valid)
    scores = [score(f, values, first, latest, valid, f.const(2)),
              score(f, values, write_first, payload, f.const(1), write_calls),
              score(f, values, f.const(K), f.const(K), f.const(0), f.const(4))]
    take_write = f.compare("lt", scores[1], scores[0])
    best = f.call("f1", take_write, scores[1], scores[0])
    action = f.call("f1", take_write, f.const(1), f.const(0))
    action = f.call("f1", f.compare("lt", scores[2], best), f.const(2), action)
    denominator = mul(f, f.const(10), scale, scale, v)
    positive = f.call("f1", f.compare("gt", mass, f.const(0)), f.const(1), f.const(0))
    result = [f.const(1), action] + scores + [denominator, mass, positive]
    f.jump("b5", [output] + result)
    output, *result = f.block("b5", ["mutbuf"] + ["u64"] * 8)
    for index, value in enumerate(result):
        offset = f.cast(f.const(index * 8), "usize")
        f.lines.append(f"  _ = buffer.store.u64.le({output},{offset},{value})")
    f.ret(f.cast(f.const(64), "u32"))
    f.block("b99", [])
    f.ret(f.cast(f.const(0xFFFFFFFF), "u32"))
    functions = (f.finish(), select_function(), hull_function(), numeric_function())
    return f"hia-asm.v1 hepta.hia.program.v9 {MODULE}\n" + "\n".join(functions) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name(MODULE + ".hepta").write_text(render())
