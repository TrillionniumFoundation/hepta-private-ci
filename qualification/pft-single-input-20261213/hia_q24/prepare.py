"""Freeze one HIA Core Q24 finalizer and its collected two-host workload.

This does not compile, execute, or attest a native binary. The source uses
checked signed i64 operations; the whole dot product remains outside it.
"""
from pathlib import Path
import hashlib
import json


ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT.parent / "q24_two_host"
Q = 1 << 24


def write(name, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    (ROOT / name).write_bytes(data)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def out(name):
    return [{"name": name, "type": "i64"}]


def div0(x):
    return (abs(x) // Q) * (-1 if x < 0 else 1)


def main():
    params = [{"name": n, "type": "i64"} for n in ("left", "right", "bias")]
    core = {"schema": "hepta.hia.program.v1", "module": "pft_q24_finalize",
            "exports": ["finalize"], "functions": [{"name": "finalize", "params": params,
            "returns": ["i64"], "effects": ["trap"], "entry": "entry", "blocks": [{
            "id": "entry", "params": params, "ops": [
                {"op": "const", "args": [], "out": out("scale"), "attrs": {"value": Q}},
                {"op": "int.add.checked", "args": ["left", "right"], "out": out("raw"), "attrs": {}},
                {"op": "int.mul.checked", "args": ["bias", "scale"], "out": out("scaled_bias"), "attrs": {}},
                {"op": "int.add.checked", "args": ["raw", "scaled_bias"], "out": out("total"), "attrs": {}},
                {"op": "int.div.checked", "args": ["total", "scale"], "out": out("score"), "attrs": {}}
            ], "term": {"op": "ret", "values": ["score"]}}]}]}

    left = json.loads((EVIDENCE / "receipt_left.json").read_text())["body"]["cases"]
    right = json.loads((EVIDENCE / "receipt_right.json").read_text())["body"]["cases"]
    oracle = json.loads((EVIDENCE / "aggregate.json").read_text())["arithmetic"]["records"]
    assert len(left) == len(right) == len(oracle) == 20
    cases, binding = [], []
    max_abs = 0
    for lc, rc, oc in zip(left, right, oracle):
        assert lc["context"] == rc["context"]
        context = lc["context"]
        name, ci = context["fixture"], context["case_index"]
        assert name == oc["fixture"] and ci == oc["case_index"]
        fixture = json.loads((EVIDENCE / "fixtures" / (name + ".json")).read_text())
        rows, cols = fixture["actions"] + 2, fixture["cols"]
        biases = fixture["weights"][rows * cols:]
        assert len(biases) == rows
        for j, (a, b, bias, expected) in enumerate(zip(lc["raw_sums"], rc["raw_sums"], biases, oc["scores"])):
            a, b = int(a), int(b)
            total = a + b + bias * Q
            assert div0(total) == expected and str(total) == oc["raw_total_with_bias"][j]
            max_abs = max(max_abs, abs(a), abs(b), abs(a+b), abs(bias*Q), abs(total))
            assert max_abs < (1 << 53)
            cases.append({"function": "finalize", "arguments": [a, b, bias],
                          "expected": {"status": "returned", "values": [expected]}})
            binding.append({"case": len(cases)-1, "fixture": name, "fixture_case": ci,
                            "row": j, "auxiliary": j >= fixture["actions"]})
    real_count = len(cases)
    hand = [(0, 0, 0), (1, Q-1, 0), (-1, -Q+1, 0), (-1, Q, 0),
            (1, -Q, 0), (Q-1, Q-1, 0), (-Q+1, -Q+1, 0),
            (-Q-1, 0, 0), (Q+1, 0, 0), (1, 0, -1), (-1, 0, 1),
            (123456789, -987654321, 17)]
    for a,b,bias in hand:
        cases.append({"function": "finalize", "arguments": [a,b,bias],
                      "expected": {"status": "returned", "values": [div0(a+b+bias*Q)]}})
    files = {
        "core.json": write("core.json", core),
        "workload.json": write("workload.json", {"schema": "hepta.hia.agent.workload.v1",
            "cases": cases, "repetitions": 1, "warmup_iterations": 0}),
        "objective.json": write("objective.json", {"schema": "hepta.hia.agent.objective.v1",
            "allow_unchanged": True, "metric": "artifact_bytes", "min_improvement_ratio": 0.0,
            "required_claims": ["core_admission", "encoding_check"]}),
        "cost_policy.json": write("cost_policy.json", {"schema": "hepta.hia.agent.cost-policy.v1",
            "expected_invocations": "0", "external_costs": {"discovery_wall_ns": None,
            "model_tokens": None, "model_wall_ns": None}, "external_costs_complete": False}),
        "case_binding.json": write("case_binding.json", {"collected_rows": binding,
            "real_collected_scores": real_count, "hand_cases": len(hand),
            "max_abs_collected_intermediate": str(max_abs),
            "outside_scope": ["whole dot product", "signed-i64 all-input machine refinement",
                "i128 general accumulator", "floating point training", "native speedup", "production adoption"]})}
    write("input_manifest.json", {"files": files,
        "program_role": "single division after combining raw partial sums and one bias",
        "comparison": "same native image in both evaluation roles; no optimization claim",
        "source_evidence_commit": "102156b304805b28dd4cafd2071566bd1238c9cc"})
    print(json.dumps({"real_collected_scores": real_count, "hand_cases": len(hand), "files": files}))


if __name__ == "__main__":
    main()
