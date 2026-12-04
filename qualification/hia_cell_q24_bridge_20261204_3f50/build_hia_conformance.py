"""Freeze a small native conformance workload; no learning or adoption."""

import json
import pathlib
import random

from q24_split_reference import LIMIT
from q24_split_reference import Q
from q24_split_reference import affine_reference


def scalar(name):
    return {"name": name, "type": "i64"}


def function(name, width, fixed_weights, split):
    names = ["x0", "w0", "x1", "w1", "bias"] if fixed_weights is None else [f"x{i}" for i in range(width)] + ["bias"]
    parameters = [scalar(item) for item in names]
    entry_ops = []

    def operation(operations, opcode, arguments, output, kind="i64", attributes=None):
        operations.append({
            "op": opcode,
            "args": arguments,
            "out": [{"name": output, "type": kind}],
            "attrs": {} if attributes is None else attributes,
        })
        return output

    def constant(operations, output, value):
        return operation(operations, "const", [], output, attributes={"value": value})

    valid = operation(entry_ops, "const", [], "initial_valid", "bool", {"value": True})
    for index, item in enumerate(names):
        valid = operation(entry_ops, "call", [valid, item], f"valid_{index}", "bool", {"function": "accumulate_in_range"})
    inputs = ["v_" + item for item in names]
    entry = {
        "id": "entry", "params": parameters, "ops": entry_ops,
        "term": {"op": "branch", "cond": valid,
                 "then": {"target": "compute", "args": names},
                 "else": {"target": "reject", "args": []}},
    }
    operations = []
    scale = constant(operations, "scale", Q)
    zero = constant(operations, "zero", 0)
    bias = "v_bias"
    if split:
        shift = constant(operations, "shift", 24)
        mask = constant(operations, "mask", Q - 1)
        quotient_sum, residue_sum = bias, zero
    else:
        numerator = operation(operations, "int.mul.checked", [bias, scale], "bias_numerator")
    for index in range(width):
        weight = f"v_w{index}" if fixed_weights is None else constant(operations, f"weight_{index}", fixed_weights[index])
        product = operation(operations, "int.mul.checked", [f"v_x{index}", weight], f"product_{index}")
        if split:
            quotient = operation(operations, "int.shr.checked", [product, shift], f"quotient_{index}")
            residue = operation(operations, "bit.and", [product, mask], f"residue_{index}")
            quotient_sum = operation(operations, "int.add.checked", [quotient_sum, quotient], f"quotient_sum_{index}")
            residue_sum = operation(operations, "int.add.checked", [residue_sum, residue], f"residue_sum_{index}")
        else:
            numerator = operation(operations, "int.add.checked", [numerator, product], f"numerator_{index}")
    if split:
        carry = operation(operations, "int.shr.checked", [residue_sum, shift], "carry")
        floor = operation(operations, "int.add.checked", [quotient_sum, carry], "floor")
        tail = operation(operations, "bit.and", [residue_sum, mask], "tail")
        negative = operation(operations, "compare.lt", [floor, zero], "negative", "bool")
        nonzero = operation(operations, "compare.ne", [tail, zero], "nonzero", "bool")
        correct = operation(operations, "bool.and", [negative, nonzero], "correct", "bool")
        one = constant(operations, "one", 1)
        adjustment = operation(operations, "select", [correct, one, zero], "adjustment")
        answer = operation(operations, "int.add.checked", [floor, adjustment], "answer")
    else:
        answer = operation(operations, "int.div.checked", [numerator, scale], "answer")
    compute = {"id": "compute", "params": [scalar(item) for item in inputs], "ops": operations,
               "term": {"op": "ret", "values": [answer]}}
    reject = {"id": "reject", "params": [], "ops": [], "term": {"op": "trap", "code": "bounds"}}
    return {"name": name, "params": parameters, "returns": ["i64"], "effects": ["trap"],
            "entry": "entry", "blocks": [entry, compute, reject]}


def main():
    root = pathlib.Path(__file__).resolve().parent / "hia-inputs-v2"
    root.mkdir(exist_ok=False)
    pattern = [LIMIT, -LIMIT, Q + 1, -Q - 1, Q // 2, -Q // 2, 1, -1, 0]
    weights = [pattern[index % len(pattern)] for index in range(64)]
    helper_parameters = [{"name": "prior", "type": "bool"}, scalar("value")]
    helper = {
        "name": "accumulate_in_range", "params": helper_parameters, "returns": ["bool"],
        "effects": [], "entry": "entry",
        "blocks": [{"id": "entry", "params": helper_parameters, "ops": [
            {"op": "const", "args": [], "out": [scalar("low")], "attrs": {"value": -LIMIT}},
            {"op": "const", "args": [], "out": [scalar("high")], "attrs": {"value": LIMIT}},
            {"op": "compare.ge", "args": ["value", "low"], "out": [{"name": "lower", "type": "bool"}], "attrs": {}},
            {"op": "compare.le", "args": ["value", "high"], "out": [{"name": "upper", "type": "bool"}], "attrs": {}},
            {"op": "bool.and", "args": ["lower", "upper"], "out": [{"name": "bounded", "type": "bool"}], "attrs": {}},
            {"op": "bool.and", "args": ["prior", "bounded"], "out": [{"name": "answer", "type": "bool"}], "attrs": {}},
        ], "term": {"op": "ret", "values": ["answer"]}}],
    }
    for label, split in [("baseline", False), ("candidate", True)]:
        program = {"schema": "hepta.hia.program.v1", "module": "q24_" + label,
                   "exports": ["row2", "row64"],
                   "functions": [helper, function("row2", 2, None, split), function("row64", 64, weights, split)]}
        (root / (label + ".core.json")).write_text(json.dumps(program, separators=(",", ":")) + "\n")
    rows = [
        [0, 0, 0, 0, 0], [3, Q // 2, 0, 0, 0], [-3, Q // 2, 0, 0, 0],
        [1, Q // 2, 1, Q // 2, 0], [-1, Q // 2, -1, Q // 2, 0],
        [LIMIT, LIMIT, LIMIT, -LIMIT, 0], [-LIMIT, LIMIT, LIMIT, LIMIT, -1],
        [LIMIT, LIMIT, LIMIT, LIMIT, LIMIT], [-LIMIT, LIMIT, -LIMIT, LIMIT, -LIMIT],
        [-1, 1, 1, 1, -1], [-1, 1, 0, 1, 1], [Q + 1, Q + 1, -Q, Q, 0],
        [1, -1, 1, -1, 0], [1, Q - 1, 1, 1, 0], [3, Q // 2, -3, Q // 2, -LIMIT],
        [LIMIT - 1, LIMIT - 1, -LIMIT, LIMIT, 0],
    ]
    cases = [{"function": "row2", "arguments": row,
              "expected": {"status": "returned", "values": [affine_reference(row[0:4:2], row[1:4:2], row[4])]}}
             for row in rows]
    generator = random.Random(0x3F50)
    vectors = [[0] * 64, [LIMIT] * 64, [-LIMIT] * 64, [-1, 1] * 32]
    vectors += [[generator.randint(-LIMIT, LIMIT) for _ in range(64)] for _ in range(4)]
    for index, vector in enumerate(vectors):
        bias = [-LIMIT, -1, 0, LIMIT][index % 4]
        cases.append({"function": "row64", "arguments": vector + [bias],
                      "expected": {"status": "returned", "values": [affine_reference(vector, weights, bias)]}})
    data = {
        "workload": {"schema": "hepta.hia.agent.workload.v1", "cases": cases, "warmup_iterations": 1, "repetitions": 5},
        "objective": {"schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
                      "required_claims": ["core_admission", "encoding_check"], "allow_unchanged": True,
                      "min_improvement_ratio": 0.0, "require_net_benefit": False},
        "cost_policy": {"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
                        "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
                        "external_costs_complete": False},
        "scope": {"native_conformance_only": True, "trained_weights": False, "adoption_requested": False,
                  "fixed_row64_weights": weights, "full_cell_api_equivalence": False,
                  "full_width4096_native_qualification": False, "independent_signed_native_refinement": False},
    }
    for name, value in data.items():
        (root / (name + ".json")).write_text(json.dumps(value, separators=(",", ":")) + "\n")
    print(json.dumps({"output": str(root), "cases": len(cases), "programs": 2, "model_training": False}))


if __name__ == "__main__":
    main()
