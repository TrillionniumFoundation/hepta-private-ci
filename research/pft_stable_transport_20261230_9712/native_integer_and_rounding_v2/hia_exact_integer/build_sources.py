"""Build immutable HIA inputs; no HIA, native, model or network execution."""
from pathlib import Path
import hashlib
import json
import random

ROOT = Path(__file__).resolve().parent


def value(name, typ):
    return {"name": name, "type": typ}


def op(name, args, out, typ, **attrs):
    return {"op": name, "args": args, "out": [value(out, typ)], "attrs": attrs}


def function(name, params, result, ops, answer, effects=()):
    args = [value(n, t) for n, t in params]
    return {"name": name, "params": args, "returns": [result],
            "effects": list(effects), "entry": "entry", "blocks": [
                {"id": "entry", "params": args, "ops": ops,
                 "term": {"op": "ret", "values": [answer]}}]}


def compare_tail(left, right):
    return [op("const", [], "zero", "u32", value=0),
            op("const", [], "one", "u32", value=1),
            op("const", [], "two", "u32", value=2),
            op("compare.lt", [left, right], "less", "bool"),
            op("compare.eq", [left, right], "equal", "bool"),
            op("select", ["equal", "one", "two"], "not_less", "u32"),
            op("select", ["less", "zero", "not_less"], "answer", "u32")]


def u32_source():
    helper = function("multiply_u32_exact", [("x", "u32"), ("y", "u32")], "u64", [
        op("int.cast", ["x"], "x64", "u64", mode="wrap"),
        op("int.cast", ["y"], "y64", "u64", mode="wrap"),
        op("int.mul.wrap", ["x64", "y64"], "product", "u64")], "product")
    main = function("compare_u32_products", [(x, "u32") for x in "abcd"], "u32", [
        op("call", ["a", "b"], "left", "u64", function="multiply_u32_exact"),
        op("call", ["c", "d"], "right", "u64", function="multiply_u32_exact"),
        *compare_tail("left", "right")], "answer")
    return {"schema": "hepta.hia.program.v8", "module": "pft971240_u32_product_compare",
            "functions": [helper, main], "exports": ["compare_u32_products"]}


def u64_proposal():
    ops = [op("const", [], "mask", "u64", value=(1 << 32)-1),
           op("const", [], "shift", "u64", value=32)]
    ops += [op("bit.and", [x, "mask"], x+"0", "u64") for x in ["x", "y"]]
    ops += [op("int.shr.checked", [x, "shift"], x+"1", "u64") for x in ["x", "y"]]
    ops += [op("int.mul.wrap", ["x0", "y0"], "p0", "u64"),
            op("int.shr.checked", ["p0", "shift"], "carry0", "u64"),
            op("int.mul.wrap", ["x1", "y0"], "cross0", "u64"),
            op("int.add.wrap", ["cross0", "carry0"], "t", "u64"),
            op("bit.and", ["t", "mask"], "r0", "u64"),
            op("int.shr.checked", ["t", "shift"], "r1", "u64"),
            op("int.mul.wrap", ["x0", "y1"], "cross1", "u64"),
            op("int.add.wrap", ["cross1", "r0"], "t2", "u64"),
            op("int.shr.checked", ["t2", "shift"], "carry1", "u64"),
            op("int.mul.wrap", ["x1", "y1"], "p1", "u64"),
            op("int.add.wrap", ["p1", "r1"], "high0", "u64"),
            op("int.add.wrap", ["high0", "carry1"], "high", "u64")]
    helper = function("multiply_high_u64", [("x", "u64"), ("y", "u64")],
                      "u64", ops, "high", effects=["trap"])
    ops = [op("call", ["a", "b"], "lh", "u64", function="multiply_high_u64"),
           op("call", ["c", "d"], "rh", "u64", function="multiply_high_u64"),
           op("int.mul.wrap", ["a", "b"], "ll", "u64"),
           op("int.mul.wrap", ["c", "d"], "rl", "u64"),
           op("compare.lt", ["lh", "rh"], "high_less", "bool"),
           op("compare.eq", ["lh", "rh"], "high_equal", "bool"),
           op("compare.lt", ["ll", "rl"], "low_less", "bool"),
           op("compare.eq", ["ll", "rl"], "low_equal", "bool"),
           op("bool.and", ["high_equal", "low_less"], "equal_high_less_low", "bool"),
           op("bool.or", ["high_less", "equal_high_less_low"], "less", "bool"),
           op("bool.and", ["high_equal", "low_equal"], "equal", "bool"),
           op("const", [], "zero", "u32", value=0),
           op("const", [], "one", "u32", value=1),
           op("const", [], "two", "u32", value=2),
           op("select", ["equal", "one", "two"], "not_less", "u32"),
           op("select", ["less", "zero", "not_less"], "answer", "u32")]
    main = function("compare_u64_products", [(x, "u64") for x in "abcd"],
                    "u32", ops, "answer", effects=["trap"])
    return {"schema": "hepta.hia.program.v8", "module": "pft971240_u64_product_compare_proposal",
            "functions": [helper, main], "exports": ["compare_u64_products"]}


def workload():
    m = (1 << 32)-1
    fixed = [(0, 0, 0, 0), (0, m, 0, 1), (1, 1, 0, m), (0, m, 1, 1),
             (m, m, m, m), (m, m, m, m-1), (m, m-1, m, m),
             (1 << 16, 1 << 16, 0, 0), (m, 2, m, 1), (m, 1, m, 2),
             (1 << 31, 2, m, 1), (m, 1, 1 << 31, 2),
             (1 << 31, m, (1 << 31)-1, m), (m, m, 1, 1),
             (65535, 65537, m, 1), (65536, 65536, m, 1)]
    rng = random.Random(971240)
    cases = fixed + [tuple(rng.getrandbits(32) for _ in range(4)) for _ in range(64)]
    for _ in range(16):
        a, b = rng.getrandbits(32), rng.getrandbits(32)
        cases.append((a, b, b, a))
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1, "cases": [
                {"function": "compare_u32_products", "arguments": list(z), "expected": {
                    "status": "returned", "values": [0 if z[0]*z[1] < z[2]*z[3] else
                                                       1 if z[0]*z[1] == z[2]*z[3] else 2]}}
                for z in cases]}


def write_json(name, x):
    data = (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with (ROOT / name).open("xb") as f:
        f.write(data)
    return {"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def main():
    files = [write_json("COMPARE_U32_PRODUCTS.core.json", u32_source()),
             write_json("COMPARE_U64_PRODUCTS_PROPOSAL.core.json", u64_proposal()),
             write_json("WORKLOAD_U32_V1.json", workload()),
             write_json("OBJECTIVE_V1.json", {"schema": "hepta.hia.agent.objective.v1",
                 "allow_unchanged": True, "metric": "artifact_bytes", "min_improvement_ratio": 0,
                 "require_net_benefit": False, "required_claims": ["core_admission", "lowering_refinement"]}),
             write_json("COST_POLICY_V1.json", {"schema": "hepta.hia.agent.cost-policy.v1",
                 "expected_invocations": "0", "external_costs_complete": False,
                 "external_costs": {"model_tokens": None, "model_wall_ns": None,
                                    "discovery_wall_ns": None}})]
    print(json.dumps({"files": files, "native_calls": 0, "models": 0, "npz_loads": 0}))


if __name__ == "__main__":
    main()
