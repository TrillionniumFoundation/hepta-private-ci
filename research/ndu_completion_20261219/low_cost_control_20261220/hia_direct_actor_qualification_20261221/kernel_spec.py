"""Frozen synthetic integer domain; no trained model is read by this qualification."""
WIDTH = 96
LOW, HIGH = -32768, 32767
WEIGHTS = tuple(tuple(((i + 1) * (j + 3) * 17) % 127 - 63 for i in range(WIDTH)) for j in range(3))
BIASES = (23, -47, 89)
EXPORT = "ndu_dot96x3"
PROBE = "ndu_i64_probe"
EXTENT, OUTPUT_BYTES = 768, 24


def values(pairs):
    return [{"name": name, "type": typ} for name, typ in pairs]


def op(code, args=(), out=(), **attrs):
    return {"op": code, "args": list(args), "out": values(out), "attrs": attrs}


def const(name, typ, value):
    return op("const", out=[(name, typ)], value=value)


def ret(name):
    return {"op": "ret", "values": [name]}


def branch(condition, yes, no):
    return {"op": "branch", "cond": condition,
            "then": {"target": yes[0], "args": list(yes[1:])},
            "else": {"target": no[0], "args": list(no[1:])}}


def block(name, params, ops, term):
    return {"id": name, "params": values(params), "ops": ops, "term": term}


def function(name, params, returns, effects, blocks):
    return {"name": name, "params": values(params), "returns": returns,
            "effects": effects, "entry": "entry", "blocks": blocks}


def reference(vector):
    if len(vector) != WIDTH or any(type(x) is not int or not LOW <= x <= HIGH for x in vector):
        raise ValueError("outside fixed synthetic domain")
    return [bias + sum(w * x for w, x in zip(row, vector)) for row, bias in zip(WEIGHTS, BIASES)]


def program():
    bounds = [abs(b) + sum(abs(w) * max(abs(LOW), abs(HIGH)) for w in row)
              for row, b in zip(WEIGHTS, BIASES)]
    assert all(bound <= (1 << 63) - 1 for bound in bounds)
    params = [("source", "readbuf"), ("destination", "mutbuf")]
    blocks = [block("entry", params, [op("buffer.len", ["source"], [("n", "usize")]),
        const("expected_n", "usize", EXTENT), op("compare.eq", ["n", "expected_n"], [("input_ok", "bool")])],
        branch("input_ok", ("check_output", "source", "destination"), ("bad_input",))),
        block("check_output", [("cs", "readbuf"), ("cd", "mutbuf")], [
            op("buffer.len", ["cd"], [("m", "usize")]), const("expected_m", "usize", OUTPUT_BYTES),
            op("compare.eq", ["m", "expected_m"], [("output_ok", "bool")])],
            branch("output_ok", ("domain", "cs", "cd"), ("bad_output",)))]
    domain = [const("lo", "i64", LOW), const("hi", "i64", HIGH), const("valid0", "bool", True)]
    for i in range(WIDTH):
        domain += [const(f"offset{i}", "usize", i * 8),
            op("buffer.load.u64.le", ["ds", f"offset{i}"], [(f"raw{i}", "u64")]),
            op("int.cast", [f"raw{i}"], [(f"x{i}", "i64")], mode="wrap"),
            op("compare.ge", [f"x{i}", "lo"], [(f"ge{i}", "bool")]),
            op("compare.le", [f"x{i}", "hi"], [(f"le{i}", "bool")]),
            op("bool.and", [f"ge{i}", f"le{i}"], [(f"range{i}", "bool")]),
            op("bool.and", [f"valid{i}", f"range{i}"], [(f"valid{i+1}", "bool")])]
    blocks.append(block("domain", [("ds", "readbuf"), ("dd", "mutbuf")], domain,
        branch(f"valid{WIDTH}", ("dot", "dd", *[f"x{i}" for i in range(WIDTH)]), ("bad_domain",))))
    dot = []
    for j, (row, bias) in enumerate(zip(WEIGHTS, BIASES)):
        dot.append(const(f"s{j}_0", "i64", bias))
        for i, weight in enumerate(row):
            dot += [const(f"w{j}_{i}", "i64", weight),
                op("int.mul.checked", [f"v{i}", f"w{j}_{i}"], [(f"p{j}_{i}", "i64")]),
                op("int.add.checked", [f"s{j}_{i}", f"p{j}_{i}"], [(f"s{j}_{i+1}", "i64")])]
    for j in range(3):
        dot += [op("int.cast", [f"s{j}_{WIDTH}"], [(f"answer{j}", "u64")], mode="wrap"),
                const(f"out_at{j}", "usize", j * 8),
                op("buffer.store.u64.le", ["target", f"out_at{j}", f"answer{j}"])]
    dot.append(const("ok", "u32", 0))
    blocks.append(block("dot", [("target", "mutbuf"), *[(f"v{i}", "i64") for i in range(WIDTH)]], dot, ret("ok")))
    for name, status in [("bad_input", 10), ("bad_output", 11), ("bad_domain", 12)]:
        blocks.append(block(name, [], [const(name + "_status", "u32", status)], ret(name + "_status")))
    probe_params = [("a", "i64"), ("b", "i64"), ("c", "i64")]
    probe = function(PROBE, probe_params, ["i64"], ["trap"], [block("entry", probe_params, [
        op("int.mul.checked", ["a", "b"], [("product", "i64")]),
        op("int.add.checked", ["product", "c"], [("answer", "i64")])], ret("answer"))])
    return {"schema": "hepta.hia.program.v9", "module": "ndu_synthetic_integer_actor",
            "functions": [function(EXPORT, params, ["u32"], ["read", "write", "trap"], blocks), probe]}
