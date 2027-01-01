"""Explicit invalid/valid CFG from frozen v2, with the same mathematical ABI."""
from pathlib import Path
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent


def jb(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()


def main():
    raw = (ROOT / "odd_v2.core.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "64a124591a0f17dc5c044e0011f55bd37adfd6692eb59e6822d734c73f55a2b7"
    core = json.loads(raw)
    fn = core["functions"][0]
    ops = fn["blocks"][0]["ops"]
    assert len(ops) == 33
    assert [ops[i]["op"] for i in (8, 9, 10, 32)] == ["select"] * 4
    remap = {"v8": "loss_valid", "v9": "fee_valid", "v10": "eta_valid"}
    valid_ops = []
    for op in ops[11:31]:
        copy = dict(op)
        copy["args"] = [remap.get(a, a) for a in op["args"]]
        valid_ops.append(copy)
    fn["blocks"] = [
        {"id": "entry", "params": fn["params"], "ops": ops[1:8],
         "term": {"op": "branch", "cond": "v7",
                  "then": {"target": "invalid", "args": []},
                  "else": {"target": "valid", "args": ["loss_code", "fee", "eta_code"]}}},
        {"id": "invalid", "params": [], "ops": [ops[31]], "term": {"op": "ret", "values": ["v31"]}},
        {"id": "valid", "params": [{"name": v, "type": "u32"} for v in remap.values()],
         "ops": valid_ops, "term": {"op": "ret", "values": ["v30"]}}
    ]
    count = sum(len(b["ops"]) for b in fn["blocks"])
    assert count == 28
    sig = ",".join(p["name"] + ":" + p["type"] for p in fn["params"])
    lines = ["hia-asm.v1 hepta.hia.program.v8 " + core["module"], "exports(" + fn["name"] + ")",
             "fn " + fn["name"] + "(" + sig + ") -> (u64) effects() entry(entry)"]
    for block in fn["blocks"]:
        lines.append("block " + block["id"] + "(" + ",".join(p["name"] + ":" + p["type"] for p in block["params"]) + ")")
        for op in block["ops"]:
            o = op["out"][0]
            line = "  " + o["name"] + ":" + o["type"] + " = " + op["op"] + "(" + ",".join(op["args"]) + ")"
            if op["attrs"]:
                line += " " + json.dumps(op["attrs"], separators=(",", ":"))
            lines.append(line)
        if block["id"] == "entry":
            lines.append("  branch v7 invalid() valid(loss_code,fee,eta_code)")
        else:
            lines.append("  ret(" + ",".join(block["term"]["values"]) + ")")
    assembly = "\n".join(lines + ["end", ""])
    outputs = {"odd_v3.core.json": jb(core), "odd_v3.hia": assembly.encode()}
    pins = {}
    for name, content in outputs.items():
        with (ROOT / name).open("xb") as stream:
            stream.write(content); stream.flush(); os.fsync(stream.fileno())
        pins[name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    for name in ("build_odd_v3.py", "odd_v2.core.json", "PROTOCOL_ODD_V2.json", "odd.workload.json", "odd.expected.json", "live/odd_v2_evidence_completed.json"):
        content = (ROOT / name).read_bytes()
        pins[name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
    prior = json.loads((ROOT / "PROTOCOL_ODD_V2.json").read_bytes())
    protocol = {"schema": "wsp.risk-hinge-odd-native-revision.v3", "status": "FROZEN_NOT_EXECUTED",
        "reason": "v2 final semantic query returned UNKNOWN after 60.009193213s. Explicit CFG exposes invalid and bounded valid paths without shrinking typed inputs.",
        "previous_versions_preserved": ["v1", "v2"], "prior_native_calls": 0, "prior_VM_calls": 0,
        "operations": count, "blocks": 3, "cases": 111,
        "runtime_arithmetic_on_invalid_inputs": False, "valid_maximum_negative": 246415360,
        "same_export_and_workload_bytes": True, "expected_values_recomputed": False,
        "mathematical_ABI_unchanged": True, "old_to_new_machine_equivalence_claimed": False,
        "baseline_equals_candidate_for_new_qualification": True,
        "required_proofs": prior["required_proofs"], "per_context_budget": prior["per_context_budget"],
        "expected_native_calls": 222, "expected_vm_calls": 222,
        "adoption_requested": False, "no_budget_or_acceptance_relaxation": True, "source_pins": pins}
    content = jb(protocol)
    with (ROOT / "PROTOCOL_ODD_V3.json").open("xb") as stream:
        stream.write(content); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({"protocol_sha256": hashlib.sha256(content).hexdigest(), "operations": count, "pins": pins}))


if __name__ == "__main__":
    main()
