"""Register the supported exact pair-numerator component and its workload."""
import hashlib
import json
from pathlib import Path

Q = 1 << 24
U64_MAX = (1 << 64) - 1
ROOT = Path(__file__).resolve().parent
PARENT = ROOT.parent

def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()

def output(name, value):
    raw = encoded(value)
    with (ROOT / name).open("xb") as stream:
        stream.write(raw)
    return {"path": name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

def op(name, kind, args, attrs=None):
    return {"op": kind, "args": args, "attrs": attrs or {},
            "out": [{"name": name, "type": "u64"}]}

params = [{"name": name, "type": "u64"} for name in ("w0", "w1", "x0", "x1")]
ops = [op("Q", "const", [], {"value": Q})]
ops += [op("guard_" + name, "int.sub.checked", ["Q", name])
        for name in ("w0", "w1", "x0", "x1")]
ops += [
    op("mass", "int.add.checked", ["w0", "w1"]),
    op("guard_mass", "int.sub.checked", ["Q", "mass"]),
    op("p0", "int.mul.wrap", ["w0", "x0"]),
    op("p1", "int.mul.wrap", ["w1", "x1"]),
    op("numerator", "int.add.wrap", ["p0", "p1"]),
]
program = {"schema": "hepta.hia.program.v8", "module": "hepta_pair_numerator_q48_v1",
           "functions": [{"name": "weighted_pair_q48", "params": params,
             "returns": ["u64"], "effects": ["trap"], "entry": "entry",
             "blocks": [{"id": "entry", "params": params, "ops": ops,
                         "term": {"op": "ret", "values": ["numerator"]}}]}]}
original = (PARENT / "WORKLOAD.json").read_bytes()
assert hashlib.sha256(original).hexdigest() == "49fb617db6a07fc7be5498ce592403026c7ebf55b01d745a59c49d962be7eb07"
source = json.loads(original)
cases, index = [], []
def case(arguments, expected, origin):
    cases.append({"function": "weighted_pair_q48", "arguments": arguments,
                  "expected": expected})
    index.append({"index": len(cases) - 1, "origin": origin})
for number, original_case in enumerate(source["cases"]):
    if original_case["expected"]["status"] != "returned":
        continue
    w01, w23, x01, x23 = original_case["arguments"]
    for pair, (weights, states) in enumerate(((w01, x01), (w23, x23))):
        w0, w1 = weights & ((1 << 32) - 1), weights >> 32
        x0, x1 = states & ((1 << 32) - 1), states >> 32
        assert 0 <= w0 + w1 <= Q and max(w0, w1, x0, x1) <= Q
        numerator = w0 * x0 + w1 * x1
        assert 0 <= numerator <= Q * Q
        case([w0, w1, x0, x1], {"status": "returned", "values": [numerator]},
             {"original_four_peer_case": number, "pair": pair})
for position in range(4):
    for bad in (Q + 1, U64_MAX):
        args = [0, 0, 0, 0]
        args[position] = bad
        case(args, {"status": "trapped"}, {"bad_argument": position, "value": bad})
for weights in ((Q, 1), (1, Q)):
    case([*weights, 0, 0], {"status": "trapped"}, {"pair_mass_above_Q": True})
assert len(cases) == 430
workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
            "warmup_iterations": 1, "repetitions": 3}
protocol = {
    "schema": "hepta.hia.pair-numerator.component.v1",
    "role": "exact unrounded contribution of two peers in a four-peer Q24 row",
    "program_ops": 10, "abi_words": 4, "cases": len(cases),
    "valid_cases": 420, "invalid_cases": 10, "invocations_per_arm": 1720,
    "frozen_four_peer_workload_sha256": hashlib.sha256(original).hexdigest(),
    "required_claims_unchanged": ["core_admission", "encoding_check", "lowering_refinement"],
    "outer_owner_obligations": [
        "validate all four weights and states and exact total row mass Q",
        "take both pair inputs from the same admitted immutable state/topology snapshot",
        "add both exact Q48 numerators and round (sum + Q/2) // Q once",
        "retain every native return before publishing a whole circuit transition"
    ],
    "normalization_backend": "host integer arithmetic; not implemented by this component",
    "full_four_peer_native_mixer_qualified": False,
    "initial_four_peer_attempt_refinement": "unsupported: int.shr.checked is outside Safe Core",
    "guide_additional_limits": "checked multiply, divide and remainder are not in the closed operation profile",
    "comparison_scope": "same program functional paired readback only; no speedup inference",
    "runtime_slot_adoption": False, "production_reward_authority": False,
    "full_training_claim": False, "external_costs_complete": False,
}
cost = {"schema": "hepta.hia.agent.cost-policy.v1",
        "expected_invocations": "1720",
        "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
        "external_costs_complete": False}
files = [output("pair.core.json", program), output("WORKLOAD.json", workload),
         output("CASE_INDEX.json", index), output("PROTOCOL.json", protocol),
         output("COST_POLICY.json", cost)]
print(json.dumps({"files": files, "native_execution": False}, sort_keys=True))
