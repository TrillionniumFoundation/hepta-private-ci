"""Generate separate single-function unsigned Core modules and frozen workloads."""

import hashlib
import json
from pathlib import Path
import sys

from monotone import COEFFICIENTS, R, evaluate, workload_inputs
from proof import proof_record


class Builder:
    def __init__(self, prefix):
        self.prefix, self.ops = prefix, []

    def emit(self, op, args, name, kind="u64", attrs=None):
        full = self.prefix + "_" + name
        self.ops.append({"op": op, "args": args, "out": [{"name": full, "type": kind}],
                         "attrs": {} if attrs is None else attrs})
        return full

    def const(self, name, value):
        return self.emit("const", [], name, attrs={"value": value})


def program(channel):
    guard = Builder("guard")
    maximum = guard.const("maximum", R)
    valid = guard.emit("compare.le", ["input_s", maximum], "valid", "bool")
    guard_block = {"id": "entry", "params": [{"name": "input_s", "type": "u64"}],
                   "ops": guard.ops, "term": {"op": "branch", "cond": valid,
                   "then": {"target": "calculate", "args": ["input_s"]},
                   "else": {"target": "invalid", "args": []}}}
    body = Builder("body")
    denominator = body.const("denominator", R)
    complement = body.emit("int.sub.checked", [denominator, "margin_s"], "complement")
    row = [body.const(f"coefficient_{k}", value) for k, value in enumerate(COEFFICIENTS[channel])]
    for level in range(1, len(row)):
        next_row = []
        for index, (left, right) in enumerate(zip(row, row[1:])):
            stem = f"level_{level}_entry_{index}"
            lhs = body.emit("int.mul.checked", [complement, left], stem + "_left")
            rhs = body.emit("int.mul.checked", ["margin_s", right], stem + "_right")
            total = body.emit("int.add.checked", [lhs, rhs], stem + "_sum")
            next_row.append(body.emit("int.div.checked", [total, denominator], stem + "_value"))
        row = next_row
    result = row[0]
    if channel == "call":
        below = body.emit("compare.le", [result, "margin_s"], "below_margin", "bool")
        result = body.emit("select", [below, result, "margin_s"], "projected")
    body_block = {"id": "calculate", "params": [{"name": "margin_s", "type": "u64"}],
                  "ops": body.ops, "term": {"op": "ret", "values": [result]}}
    invalid = {"id": "invalid", "params": [], "ops": [], "term": {"op": "trap", "code": "bounds"}}
    function = {"name": channel + "_q28", "params": [{"name": "input_s", "type": "u64"}],
                "returns": ["u64"], "effects": ["trap"], "entry": "entry",
                "blocks": [guard_block, body_block, invalid]}
    return {"schema": "hepta.hia.program.v6", "module": "hcsn_monotone_" + channel + "_v1",
            "exports": [function["name"]], "functions": [function]}


def workload(channel):
    valid, invalid = workload_inputs()
    cases = [{"function": channel + "_q28", "arguments": [value],
              "expected": {"status": "returned", "values": [evaluate(channel, value)]}} for value in valid]
    cases += [{"function": channel + "_q28", "arguments": [value],
               "expected": {"status": "trapped"}} for value in invalid]
    return {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
            "warmup_iterations": 0, "repetitions": 1}


def write_bundle(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    generated = {"analytic_bounds.json": proof_record()}
    for channel in COEFFICIENTS:
        generated[channel + "_program.json"] = program(channel)
        generated[channel + "_workload.json"] = workload(channel)
    identities = {}
    for name, value in generated.items():
        data = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
        (destination / name).write_bytes(data)
        identities[name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    sources = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
               for name in ("monotone.py", "proof.py", "build_core.py")}
    manifest = {"schema": "hcsn.hia.monotone-q28.generated.v1", "sources": sources, "generated": identities,
                "catalog_sha256": "61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8",
                "core_contract_sha256": "3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65",
                "workload_contract_sha256": "5d1954330e2e7a4ed6916155a54889afded19d85d8bfb2cbd6ff2fe8396e7de4",
                "native_admission_or_refinement_claimed": False}
    (destination / "artifact_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python build_core.py FRESH_OUTPUT_DIRECTORY")
    print(json.dumps(write_bundle(sys.argv[1]), indent=2, sort_keys=True))
