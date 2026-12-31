"""Author a bounded HIA guard and freeze arithmetic qualification cases.

This creates source and inputs; it does not invoke a model, compiler, or runtime.
The predicate is conditional on the separately stated circuit assumptions.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_U64 = 2**64 - 1


def value(name, kind="u64"):
    return {"name": name, "type": kind}


def operation(op, args, out, kind="u64", attrs=None):
    return {"op": op, "args": args, "out": [value(out, kind)], "attrs": attrs or {}}


def constant(name, number):
    return operation("const", [], name, attrs={"value": number})


def program(compact):
    params = [value(name) for name in ("radius", "epsilon", "delta")]
    ops = [constant("zero", 0), constant("one", 1), constant("two", 2)]
    if compact:
        ops.extend([
            constant("twenty_two", 22),
            operation("int.mul.checked", ["epsilon", "two"], "noise"),
            operation("int.mul.checked", ["delta", "twenty_two"], "drift"),
        ])
    else:
        ops.extend([
            constant("four", 4), constant("six", 6), constant("twelve", 12),
            operation("int.mul.checked", ["epsilon", "two"], "noise"),
            operation("int.mul.checked", ["delta", "twelve"], "coverage_drift"),
            operation("int.mul.checked", ["delta", "four"], "message_drift"),
            operation("int.mul.checked", ["delta", "six"], "version_drift"),
            operation("int.add.checked", ["coverage_drift", "message_drift"], "partial_drift"),
            operation("int.add.checked", ["partial_drift", "version_drift"], "drift"),
        ])
    ops.extend([
        operation("int.add.checked", ["noise", "drift"], "bound"),
        operation("compare.le", ["bound", "radius"], "allowed", "bool"),
        operation("select", ["allowed", "one", "zero"], "decision"),
    ])
    return {
        "schema": "hepta.hia.program.v8", "module": "cell_tracking_guard",
        "functions": [{
            "name": "tracking_guard", "params": params, "returns": ["u64"],
            "effects": ["trap"], "entry": "entry",
            "blocks": [{"id": "entry", "params": params, "ops": ops,
                        "term": {"op": "ret", "values": ["decision"]}}],
        }],
    }


def workload():
    pairs = [
        (0, 0), (1, 0), (0, 1), (1, 1), (1000, 5000), (1000, 4454),
        (2**31, 2**32), (MAX_U64 // 2, 0), (MAX_U64 // 2 + 1, 0),
        (0, MAX_U64 // 22), (0, MAX_U64 // 22 + 1),
        (MAX_U64 // 4, MAX_U64 // 44), (MAX_U64 // 4 + 1, MAX_U64 // 44 + 1),
        (MAX_U64, MAX_U64),
    ]
    for n in range(24):
        pairs.append((37 * n * n, 101 * n + 3))
    cases = []
    seen = set()
    for epsilon, delta in pairs:
        exact_bound = 2 * epsilon + 22 * delta
        radii = {0, MAX_U64}
        radii.update(r for r in (exact_bound - 1, exact_bound, exact_bound + 1)
                     if 0 <= r <= MAX_U64)
        for radius in sorted(radii):
            args = (radius, epsilon, delta)
            if args in seen:
                continue
            seen.add(args)
            expected = ({"status": "trapped"} if exact_bound > MAX_U64 else
                        {"status": "returned", "values": [int(exact_bound <= radius)]})
            cases.append({"function": "tracking_guard", "arguments": list(args),
                          "expected": expected})
    assert len(cases) <= 512
    return {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
            "warmup_iterations": 0, "repetitions": 1}


def main():
    data = {
        "baseline.core.json": program(False), "candidate.core.json": program(True),
        "workload.json": workload(),
        "objective.json": {
            "schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
            "required_claims": ["core_admission", "behavior_equivalence",
                                "lowering_refinement", "encoding_check"],
            "allow_unchanged": True, "min_improvement_ratio": 0,
            "require_net_benefit": False,
        },
        "cost_policy.json": {
            "schema": "hepta.hia.agent.cost-policy.v1",
            "external_costs": {"model_tokens": None, "model_wall_ns": None,
                               "discovery_wall_ns": None},
            "external_costs_complete": False, "expected_invocations": "0",
        },
    }
    manifest = {"schema": "hepta.circuit.tracking-guard-inputs.v1", "files": {}}
    for name, content in data.items():
        raw = json.dumps(content, sort_keys=True, separators=(",", ":")).encode()
        (ROOT / name).write_bytes(raw)
        manifest["files"][name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    manifest["cases"] = len(data["workload.json"]["cases"])
    manifest["trap_cases"] = sum(c["expected"]["status"] == "trapped"
                                 for c in data["workload.json"]["cases"])
    manifest["core_operations"] = {
        name: len(data[name]["functions"][0]["blocks"][0]["ops"])
        for name in ("baseline.core.json", "candidate.core.json")
    }
    (ROOT / "INPUT_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
