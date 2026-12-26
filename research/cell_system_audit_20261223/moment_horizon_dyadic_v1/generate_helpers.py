"""Source emitters for bounded internal helpers; no runtime arithmetic oracle.

f1/f2/f3 follow the frozen H0 select, integer-hull and biased quadratic formulas.
f4/f5/f6 return tuples only to other Core functions, not to the external C ABI.
"""

from emitter import Function

K, B, VMAX = 2048, 1 << 23, 1 << 22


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


def sub(f, left, right):
    return f.calc("int.sub.checked", left, right)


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
    f.jump("b4", [scale, valid, sub(f, mean, f.const(B))])
    scale, valid, mean = f.block("b3", ["u64"] * 3)
    f.jump("b4", [scale, valid, sub(f, f.const(B), mean)])
    scale, valid, magnitude = f.block("b4", ["u64"] * 3)
    quotient = f.const(0)
    for bit in range(11, -1, -1):
        candidate = add(f, quotient, f.const(1 << bit))
        fits = f.both(f.compare("le", candidate, scale),
                     f.compare("le", mul(f, candidate, valid), magnitude))
        quotient = f.call("f1", fits, candidate, quotient)
    remainder = sub(f, magnitude, mul(f, quotient, valid))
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
    f.ret(sub(f, positive, negative))
    return f.finish()


def split_signed(f, encoded, bias):
    center = f.const(bias)
    positive = f.compare("ge", encoded, center)
    upper = f.call("f1", positive, encoded, center)
    lower = f.call("f1", positive, center, encoded)
    # Selection happens before either subtraction; eager branch operands are safe.
    return sub(f, upper, center), sub(f, center, lower)


def predictor_function():
    f = Function("f4", ["u64"] * 27, ",".join(["u64"] * 14))
    raw, payload, weights = f.args[:14], f.args[14], f.args[15:]
    positive, negative = split_signed(f, payload, K)
    magnitude = add(f, positive, negative)
    square = mul(f, magnitude, magnitude)
    moved = []
    for source in range(2):
        w, vf, mf, sf, vl, ml, sl = raw[source * 7:source * 7 + 7]
        fp, fn = split_signed(f, mf, B)
        lp, ln = split_signed(f, ml, B)
        zero = f.const(0)
        invalid = sub(f, w, vf)
        moved.append((
            (w, vf, fp, fn, sf, vl, lp, ln, sl),
            (w, w, add(f, fp, mul(f, positive, invalid)),
             add(f, fn, mul(f, negative, invalid)), add(f, sf, mul(f, square, invalid)),
             w, mul(f, positive, w), mul(f, negative, w), mul(f, square, w)),
            (w, zero, zero, zero, zero, zero, zero, zero, zero),
        ))
    result = []
    for target in range(2):
        summed = [add(f, *(mul(f, weights[(source * 2 + target) * 3 + event],
                                    moved[source][event][component])
                          for source in range(2) for event in range(3)))
                  for component in range(9)]
        w, vf, fp, fn, sf, vl, lp, ln, sl = summed
        result += [w, vf, sub(f, add(f, f.const(B), fp), fn), sf,
                   vl, sub(f, add(f, f.const(B), lp), ln), sl]
    f.ret(*result)
    return f.finish()


def successors(f, actual, payload):
    first, latest, valid = actual
    first_written = f.call("f1", f.compare("eq", valid, f.const(1)), first, payload)
    return ((first, latest, valid), (first_written, payload, f.const(1)),
            (f.const(K), f.const(K), f.const(0)))


def score(f, context, raw, actual, calls):
    scale, p, v = context
    aggregate = [add(f, raw[j], raw[j + 7]) for j in range(7)]
    aggregate[2] = sub(f, aggregate[2], f.const(B))
    aggregate[5] = sub(f, aggregate[5], f.const(B))
    mass, vf, mf, sf, vl, ml, sl = aggregate
    first, latest, valid = actual
    numeric = [f.call("f3", x, m, s, mass)
               for x, m, s in ((first, mf, sf), (latest, ml, sl))]
    is_valid = f.compare("eq", valid, f.const(1))
    validity = add(f, *(f.call("f1", is_valid, sub(f, mass, vi), vi) for vi in (vf, vl)))
    scale2 = mul(f, scale, scale)
    error = mul(f, v, add(f, *numeric, mul(f, scale2, validity)))
    return add(f, error, mul(f, f.const(2), scale2, p, calls, mass))


def immediate_function():
    f = Function("f5", ["u64"] * 21, "u64,u64,u64")
    context, raw, actual, payload = f.args[:3], f.args[3:17], f.args[17:20], f.args[20]
    after = successors(f, actual, payload)
    calls = (f.const(2), sub(f, f.const(5), actual[2]), f.const(4))
    f.ret(*(score(f, context, raw, memory, count) for memory, count in zip(after, calls, strict=True)))
    return f.finish()


def minimum(f, scores):
    best = f.call("f1", f.compare("lt", scores[1], scores[0]), scores[1], scores[0])
    return f.call("f1", f.compare("lt", scores[2], best), scores[2], best)


def combine_h1(f, context, children, actual, payload, next_payloads, immediate):
    scale, p, v, q, g, r = context
    after = successors(f, actual, payload)
    result = []
    for action in range(3):
        future = []
        for z in range(2):
            scores = f.multi_call("f5", 3, scale, p, v, *children[z], *after[action], next_payloads[z])
            future.append(minimum(f, scores))
        result.append(add(f, mul(f, q, r, immediate[action]), mul(f, g, add(f, *future))))
    return result


def horizon_one_function():
    f = Function("f6", ["u64"] * 54, "u64,u64,u64")
    context, raw = f.args[:6], f.args[6:20]
    children = (f.args[20:34], f.args[34:48])
    actual, payload, next_payloads = f.args[48:51], f.args[51], f.args[52:54]
    immediate = f.multi_call("f5", 3, *context[:3], *raw, *actual, payload)
    f.ret(*combine_h1(f, context, children, actual, payload, next_payloads, immediate))
    return f.finish()
