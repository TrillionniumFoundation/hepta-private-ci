"""Emit profile-specific HIA Core v9; coefficients remain exact signed integers."""
from native_identity import require

EXPORT = "ndu_quantized_dot96x3"
WIDTH, INPUT_BYTES, OUTPUT_BYTES = 96, 768, 24


def values(pairs):
    return [{"name": name, "type": kind} for name, kind in pairs]


def op(code, args=(), out=(), **attrs):
    return dict(op=code, args=list(args), out=values(out), attrs=attrs)


def const(name, kind, value):
    return op("const", out=[(name, kind)], value=value)


def branch(condition, yes, no):
    return {"op": "branch", "cond": condition,
            "then": {"target": yes[0], "args": list(yes[1:])},
            "else": {"target": no[0], "args": list(no[1:])}}


def block(name, params, ops, term):
    return dict(id=name, params=values(params), ops=ops, term=term)


def program(profile, profile_sha256):
    weight, bias, limits = (profile[k] for k in ("integer_weight", "integer_bias", "input_abs_limits"))
    require(len(weight) == WIDTH and all(len(row) == 3 for row in weight)
            and len(bias) == 3 and len(limits) == WIDTH, "Native actor shape")
    require(all(type(v) is int and -(1 << 63) <= v < (1 << 63) for row in weight for v in row)
            and all(type(v) is int and -(1 << 63) <= v < (1 << 63) for v in bias), "Signed i64 coefficient")
    require(all(type(v) is int and 0 <= v <= (1 << 38) for v in limits), "Integer input bound")
    bounds = [abs(bias[j]) + sum(limits[i] * abs(weight[i][j]) for i in range(WIDTH)) for j in range(3)]
    require(bounds == profile["accumulator_abs_bounds"] and max(bounds) <= (1 << 62) - 1,
            "Every product and accumulation prefix must fit the fixed proof")
    params = [("source", "readbuf"), ("destination", "mutbuf")]
    blocks = [block("entry", params, [op("buffer.len", ["source"], [("n", "usize")]),
        const("expected_n", "usize", INPUT_BYTES), op("compare.eq", ["n", "expected_n"], [("input_ok", "bool")])],
        branch("input_ok", ("check_output", "source", "destination"), ("bad_input",))),
        block("check_output", [("cs", "readbuf"), ("cd", "mutbuf")], [
            op("buffer.len", ["cd"], [("m", "usize")]), const("expected_m", "usize", OUTPUT_BYTES),
            op("compare.eq", ["m", "expected_m"], [("output_ok", "bool")])],
            branch("output_ok", ("domain", "cs", "cd"), ("bad_output",)))]
    checks = [const("valid0", "bool", True)]
    for i, limit in enumerate(limits):
        checks += [const(f"offset{i}", "usize", i * 8),
            op("buffer.load.u64.le", ["ds", f"offset{i}"], [(f"raw{i}", "u64")]),
            op("int.cast", [f"raw{i}"], [(f"x{i}", "i64")], mode="wrap"),
            const(f"lo{i}", "i64", -limit), const(f"hi{i}", "i64", limit),
            op("compare.ge", [f"x{i}", f"lo{i}"], [(f"ge{i}", "bool")]),
            op("compare.le", [f"x{i}", f"hi{i}"], [(f"le{i}", "bool")]),
            op("bool.and", [f"ge{i}", f"le{i}"], [(f"range{i}", "bool")]),
            op("bool.and", [f"valid{i}", f"range{i}"], [(f"valid{i+1}", "bool")])]
    blocks.append(block("domain", [("ds", "readbuf"), ("dd", "mutbuf")], checks,
        branch("valid96", ("dot", "dd", *[f"x{i}" for i in range(WIDTH)]), ("bad_domain",))))
    dot = []
    for j in range(3):
        dot.append(const(f"sum{j}_0", "i64", bias[j]))
        for i in range(WIDTH):
            dot += [const(f"weight{j}_{i}", "i64", weight[i][j]),
                op("int.mul.checked", [f"v{i}", f"weight{j}_{i}"], [(f"product{j}_{i}", "i64")]),
                op("int.add.checked", [f"sum{j}_{i}", f"product{j}_{i}"], [(f"sum{j}_{i+1}", "i64")])]
    for j in range(3):
        dot += [op("int.cast", [f"sum{j}_{WIDTH}"], [(f"answer{j}", "u64")], mode="wrap"),
                const(f"out_at{j}", "usize", j * 8),
                op("buffer.store.u64.le", ["target", f"out_at{j}", f"answer{j}"])]
    dot.append(const("ok", "u32", 0))
    blocks.append(block("dot", [("target", "mutbuf"), *[(f"v{i}", "i64") for i in range(WIDTH)]],
                        dot, {"op": "ret", "values": ["ok"]}))
    for name, status in (("bad_input", 10), ("bad_output", 11), ("bad_domain", 12)):
        blocks.append(block(name, [], [const(name + "_status", "u32", status)],
                            {"op": "ret", "values": [name + "_status"]}))
    function = dict(name=EXPORT, params=values(params), returns=["u32"],
                    effects=["read", "write", "trap"], entry="entry", blocks=blocks)
    return dict(schema="hepta.hia.program.v9", module="ndu_quantized_" + profile_sha256,
                functions=[function])
