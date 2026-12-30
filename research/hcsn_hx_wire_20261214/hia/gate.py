"""Generate and check HIA Core for a first-passage gate and its real-input slope.

Run this file with no arguments to check retained artifacts.  --generate writes
the deterministic input files.  --exhaustive checks all Q24 values on [0, 1].
"""
import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
Q = 1 << 24
RADIX = 2 * Q + 1
EXPORTED = "passage_pair_q24"


def reference(z):
    """Use rational arithmetic independently of the emitted integer formula."""
    f = Fraction(min(Q, max(0, z)), Q)
    value = 1 - (1 - f) ** 2
    slope = 2 * (1 - f)
    return round(Q * value) * RADIX + round(Q * slope)


def core():
    ops = []

    def op(name, instruction, *arguments, typ="i64", **attrs):
        ops.append({"op": instruction, "args": list(arguments), "attrs": attrs,
                    "out": [{"name": name, "type": typ}]})

    for k, c in (("zero", 0), ("unit", Q), ("two", 2), ("half", Q // 2),
                 ("radix", RADIX)):
        op(k, "const", value=c)
    op("lo", "compare.lt", "z", "zero", typ="bool")
    op("p", "select", "lo", "zero", "z")
    op("hi", "compare.gt", "p", "unit", typ="bool")
    op("f", "select", "hi", "unit", "p")
    op("r", "int.sub.checked", "unit", "f")
    op("d", "int.mul.checked", "two", "r")
    op("factor", "int.add.checked", "unit", "r")
    op("wide", "int.mul.checked", "f", "factor")
    op("rounded", "int.add.checked", "wide", "half")
    op("v", "int.div.checked", "rounded", "unit")
    op("upper", "int.mul.checked", "v", "radix")
    op("pair", "int.add.checked", "upper", "d")
    params = [{"name": "z", "type": "i64"}]
    block = {"id": "entry", "params": params, "ops": ops,
             "term": {"op": "ret", "values": ["pair"]}}
    fn = {"name": EXPORTED, "params": params, "returns": ["i64"],
          "effects": ["trap"], "entry": "entry", "blocks": [block]}
    return {"schema": "hepta.hia.program.v8", "module": "hcsn_passage_pair_v1",
            "exports": [EXPORTED], "functions": [fn]}


def workload():
    points = [-Q, -1, 0, 1, 2, 2047, 2048, 2896, 2897, 62413,
              Q // 100, Q // 8, Q // 3, Q // 2, Q // 2 + 1, Q * 7 // 8,
              Q - 2897, Q - 2896, Q - 2048, Q - 2, Q - 1, Q, Q + 1, 2 * Q]
    cases = [{"arguments": [z], "function": EXPORTED,
              "expected": {"status": "returned", "values": [reference(z)]}}
             for z in points]
    return {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
            "warmup_iterations": 0, "repetitions": 1}


def exhaustive():
    """Evaluate Core vectorwise and check against a separate integer identity."""
    import numpy as np
    funcs = {"int.add.checked": np.add, "int.mul.checked": np.multiply,
             "int.sub.checked": np.subtract, "int.div.checked": np.floor_divide,
             "compare.lt": np.less, "compare.gt": np.greater, "select": np.where}
    block = core()["functions"][0]["blocks"][0]
    peak = 0
    chunk = 1 << 18
    for i in range(0, Q + 1, chunk):
        z = np.arange(i, min(i + chunk, Q + 1), dtype=np.int64)
        values = {"z": z}
        for op in block["ops"]:
            if op["op"] == "const":
                y = op["attrs"]["value"]
            else:
                y = funcs[op["op"]](*(values[a] for a in op["args"]))
            values[op["out"][0]["name"]] = y
        pair = values[block["term"]["values"][0]]
        v, d = divmod(pair, RADIX)
        residual = Q * v - (Q * Q - (Q - z) ** 2)
        peak = max(peak, int(np.max(np.abs(residual))))
        if np.any(np.abs(residual) * 2 >= Q) or np.any(d != 2 * (Q - z)):
            raise ValueError("arithmetic mismatch")
    print(json.dumps({"q24_inputs": Q + 1, "max_value_error": peak / Q ** 2,
                      "max_value_error_numerator": peak, "denominator": Q ** 2,
                      "slope_error": 0}))


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--exhaustive", action="store_true")
    options = parser.parse_args()
    for name, value in (("passage_pair.core.json", core()), ("workload.json", workload())):
        data = encode(value)
        path = ROOT / name
        if options.generate:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"unexpected input at {name}")
        print(hashlib.sha256(data).hexdigest(), name)
    if options.exhaustive:
        exhaustive()


if __name__ == "__main__":
    main()
