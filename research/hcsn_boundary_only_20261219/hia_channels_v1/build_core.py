"""Produce exact Core v6 JSON and a deterministic scalar workload from retained contracts."""

import hashlib
import json
from pathlib import Path
import sys

from fixed_point import COEFFICIENTS, MAX_INPUT, Q, call_q28, risk_q28, workload_inputs
from prove_bounds import proof_record


class BlockBuilder:
    def __init__(self, prefix):
        self.prefix = prefix
        self.ops = []

    def emit(self, op, args, name, value_type="i64", attrs=None):
        full_name = self.prefix + "_" + name
        self.ops.append({"op": op, "args": args,
                         "out": [{"name": full_name, "type": value_type}],
                         "attrs": {} if attrs is None else attrs})
        return full_name

    def const(self, name, value):
        return self.emit("const", [], name, attrs={"value": value})

    def qmul(self, left, right, q, name):
        product = self.emit("int.mul.checked", [left, right], name + "_product")
        return self.emit("int.div.checked", [product, q], name + "_scaled")


def function(name, argument, blocks):
    return {"name": name, "params": [{"name": argument, "type": "i64"}],
            "returns": ["i64"], "effects": ["trap"], "entry": "entry", "blocks": blocks}


def block(name, argument, builder, term):
    params = [] if argument is None else [{"name": argument, "type": "i64"}]
    return {"id": name, "params": params, "ops": builder.ops, "term": term}


def program():
    guard = BlockBuilder("exp_guard")
    zero = guard.const("zero", 0)
    maximum = guard.const("maximum", MAX_INPUT)
    lower = guard.emit("compare.ge", ["exp_input", zero], "lower", "bool")
    upper = guard.emit("compare.le", ["exp_input", maximum], "upper", "bool")
    valid = guard.emit("bool.and", [lower, upper], "valid", "bool")
    guard_term = {"op": "branch", "cond": valid,
                  "then": {"target": "calculate", "args": ["exp_input"]},
                  "else": {"target": "invalid", "args": []}}

    body = BlockBuilder("exp_body")
    q = body.const("q", Q)
    zero = body.const("zero", 0)
    divisor = body.const("sixteen", 16)
    x = body.emit("int.div.checked", ["exp_margin", divisor], "x")
    coefficients = [body.const(f"coefficient_{k}", c) for k, c in enumerate(COEFFICIENTS)]
    p = coefficients[6]
    for k in range(5, -1, -1):
        scaled = body.qmul(p, x, q, f"horner_{k}")
        p = body.emit("int.add.checked", [coefficients[k], scaled], f"horner_{k}_sum")
    lower = body.emit("compare.ge", [p, zero], "project_lower", "bool")
    p = body.emit("select", [lower, p, zero], "project_nonnegative")
    upper = body.emit("compare.le", [p, q], "project_upper", "bool")
    p = body.emit("select", [upper, p, q], "project_unit")
    for k in range(4):
        p = body.qmul(p, p, q, f"square_{k}")
    exp_function = function("exp_negative_q28", "exp_input", [
        block("entry", "exp_input", guard, guard_term),
        block("calculate", "exp_margin", body, {"op": "ret", "values": [p]}),
        block("invalid", None, BlockBuilder("exp_invalid"), {"op": "trap", "code": "bounds"})])

    call = BlockBuilder("call")
    q = call.const("q", Q)
    zero = call.const("zero", 0)
    e = call.emit("call", ["call_input"], "exponential", attrs={"function": "exp_negative_q28"})
    total = call.emit("int.add.checked", ["call_input", e], "sum")
    raw = call.emit("int.sub.checked", [total, q], "raw")
    positive = call.emit("compare.ge", [raw, zero], "nonnegative", "bool")
    value = call.emit("select", [positive, raw, zero], "value")
    call_function = function("call_q28", "call_input", [
        block("entry", "call_input", call, {"op": "ret", "values": [value]})])

    risk = BlockBuilder("risk")
    q = risk.const("q", Q)
    e = risk.emit("call", ["risk_input"], "exponential", attrs={"function": "exp_negative_q28"})
    total = risk.emit("int.add.checked", [q, "risk_input"], "sum")
    raw = risk.qmul(total, e, q, "raw")
    below = risk.emit("compare.le", [raw, q], "below_one", "bool")
    value = risk.emit("select", [below, raw, q], "value")
    risk_function = function("risk_q28", "risk_input", [
        block("entry", "risk_input", risk, {"op": "ret", "values": [value]})])
    return {"schema": "hepta.hia.program.v6", "module": "hcsn_q28_channels_v1",
            "exports": ["call_q28", "risk_q28"],
            "functions": [exp_function, call_function, risk_function]}


def workload():
    valid, invalid = workload_inputs()
    cases = []
    for name, reference in (("call_q28", call_q28), ("risk_q28", risk_q28)):
        cases.extend({"function": name, "arguments": [value],
                      "expected": {"status": "returned", "values": [reference(value)]}}
                     for value in valid)
        cases.extend({"function": name, "arguments": [value],
                      "expected": {"status": "trapped"}} for value in invalid)
    if len(cases) > 512:
        raise AssertionError("retained HIA workload schema limit exceeded")
    return {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
            "repetitions": 1, "warmup_iterations": 0}


def write_bundle(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    generated = {"program.json": program(), "workload.json": workload(), "analytic_bounds.json": proof_record()}
    identities = {}
    for name, value in generated.items():
        data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        (destination / name).write_bytes(data)
        identities[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    sources = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
               for name in ("fixed_point.py", "prove_bounds.py", "build_core.py")}
    manifest = {"schema": "hcsn.hia.q28.generated-artifacts.v1", "sources": sources,
                "generated": identities,
                "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
                "core_contract_sha256": "3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65",
                "workload_contract_sha256": "5d1954330e2e7a4ed6916155a54889afded19d85d8bfb2cbd6ff2fe8396e7de4",
                "admission_or_native_execution_claimed": False}
    (destination / "artifact_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python build_core.py FRESH_OUTPUT_DIRECTORY")
    print(json.dumps(write_bundle(sys.argv[1]), indent=2, sort_keys=True))
