"""Same finite bucket gate with explicit domain, gap and bucket control flow."""
from .native_q15 import MAX_K, MAX_N, MAX_T, SCALE
from .native_q15_bucket import FUNCTION, PARAMETERS, prepare
from .native_q15_bucket_guard import FACTOR, reference


def core_program():
    blocks = []

    def block(name, names=()):
        params = [{"name": item if name == "entry" else name + "_" + item,
                   "type": "u64"} for item in names]
        value = {"id": name, "params": params, "ops": []}
        blocks.append(value)
        return value, {key: p["name"] for key, p in zip(names, params)}

    def op(b, code, args, name, typ="u64", attrs=None):
        name = b["id"] + "_" + name
        b["ops"].append({"op": code, "args": list(args),
                         "out": [{"name": name, "type": typ}],
                         "attrs": {} if attrs is None else attrs})
        return name

    def const(b, name, value):
        return op(b, "const", (), name, attrs={"value": value})

    def edge(target, args=()):
        return {"target": target, "args": list(args)}

    def branch(b, cond, yes, no):
        b["term"] = {"op": "branch", "cond": cond, "then": yes, "else": no}

    b, raw = block("entry", PARAMETERS)
    constants = {name: const(b, name, value) for name, value in
                 (("one", 1), ("t_max", MAX_T), ("k_max", MAX_K),
                  ("n_max", MAX_N), ("twice_scale", 2 * SCALE))}
    total_max = op(b, "int.mul.wrap", (raw["n"], constants["twice_scale"]), "total_max")
    checks = ((raw["t"], constants["one"]), (constants["t_max"], raw["t"]),
              (raw["comparisons"], constants["one"]), (constants["k_max"], raw["comparisons"]),
              (raw["n"], constants["one"]), (constants["n_max"], raw["n"]),
              (constants["twice_scale"], raw["delta_plus"]), (total_max, raw["sum_plus"]))
    valid = [op(b, "compare.ge", pair, "valid_" + str(i), "bool")
             for i, pair in enumerate(checks)]
    combined = valid[0]
    for i, value in enumerate(valid[1:], 1):
        combined = op(b, "bool.and", (combined, value), "all_" + str(i), "bool")
    branch(b, combined, edge("bounded", [raw[p] for p in PARAMETERS]), edge("invalid"))

    b, _ = block("invalid")
    b["term"] = {"op": "trap", "code": "overflow"}
    b, raw = block("bounded", PARAMETERS)
    bounded = {}
    for name, mask in zip(PARAMETERS, (65535, 127, 32767, 2147483647, 131071)):
        constant = const(b, "mask_" + name, mask)
        bounded[name] = op(b, "bit.and", (raw[name], constant), "masked_" + name)
    threshold = op(b, "int.mul.wrap", (bounded["n"], bounded["delta_plus"]), "threshold")
    positive = op(b, "compare.gt", (bounded["sum_plus"], threshold), "positive", "bool")
    branch(b, positive, edge("positive", [bounded[p] for p in PARAMETERS[:-1]] + [threshold]),
           edge("reject"))

    b, v = block("positive", ("t", "comparisons", "n", "sum_plus", "threshold"))
    one, twenty = const(b, "one", 1), const(b, "twenty", 20)
    next_t = op(b, "int.add.wrap", (v["t"], one), "next_t")
    product = op(b, "int.mul.wrap", (v["t"], next_t), "round_product")
    product = op(b, "int.mul.wrap", (product, v["comparisons"]), "allocation_product")
    q = op(b, "int.mul.wrap", (product, twenty), "q")
    gap = op(b, "int.sub.wrap", (v["sum_plus"], v["threshold"]), "gap")
    square = op(b, "int.mul.wrap", (gap, gap), "square")
    q8 = const(b, "q8", 256)
    in8 = op(b, "compare.ge", (q8, q), "in8", "bool")
    branch(b, in8, edge("k8", (v["n"], square)), edge("test16", (q, v["n"], square)))
    for bits, later in ((16, "test32"), (32, "k43")):
        b, v = block("test" + str(bits), ("q", "n", "square"))
        bound = const(b, "bound", 1 << bits)
        inside = op(b, "compare.ge", (bound, v["q"]), "inside", "bool")
        otherwise = (v["q"], v["n"], v["square"]) if bits == 16 else (v["n"], v["square"])
        branch(b, inside, edge("k" + str(bits), (v["n"], v["square"])), edge(later, otherwise))
    for bits in (8, 16, 32, 43):
        b, v = block("k" + str(bits), ("n", "square"))
        factor = const(b, "factor", bits * FACTOR)
        b["term"] = {"op": "jump", **edge("compare", (v["n"], v["square"], factor))}
    b, v = block("compare", ("n", "square", "factor"))
    rhs = op(b, "int.mul.wrap", (v["n"], v["factor"]), "rhs")
    accepts = op(b, "compare.ge", (v["square"], rhs), "accepts", "bool")
    branch(b, accepts, edge("accept"), edge("reject"))
    for name, value in (("accept", 1), ("reject", 0)):
        b, _ = block(name)
        answer = const(b, "answer", value)
        b["term"] = {"op": "ret", "values": [answer]}
    assert len(blocks) == 13 and sum(len(b["ops"]) for b in blocks) == 55
    return {"schema": "hepta.hia.program.v8", "module": "rsi_acceptance_q15_bucket_cfg_v1",
            "functions": [{"name": FUNCTION, "params": blocks[0]["params"], "returns": ["u64"],
                           "effects": ["trap"], "entry": "entry", "blocks": blocks}]}
