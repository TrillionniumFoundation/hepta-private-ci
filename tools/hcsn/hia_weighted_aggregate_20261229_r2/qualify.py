"""Freeze actual scalar workload and qualify host limb composition independently."""
import hashlib
import itertools
import json
from pathlib import Path
import random
import time

from limb_reference import (
    ACC_LIMIT, BASE, LIMIT, MASK, MASS, aggregate, independent_oracle,
    load_weights, mac32, multiply, undigits,
)

ROOT = Path(__file__).resolve().parent
SEED = 2026122907


def save(name, value, compact=False):
    text = (json.dumps(value, sort_keys=True, separators=(",", ":")) if compact
            else json.dumps(value, sort_keys=True, indent=2))
    raw = (text + "\n").encode()
    (ROOT / name).write_bytes(raw)
    return {"file": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def program():
    params = [{"name": name, "type": "u64"} for name in "abcd"]
    ops = [{"op": "const", "args": [], "out": [{"name": "limb_max", "type": "u64"}],
            "attrs": {"value": MASK}}]
    for name in "abcd":
        ops.append({"op": "int.sub.checked", "args": ["limb_max", name],
                    "out": [{"name": "guard_" + name, "type": "u64"}], "attrs": {}})
    for name, opcode, args in (
        ("product", "int.mul.wrap", ["a", "b"]),
        ("subtotal", "int.add.checked", ["product", "c"]),
        ("answer", "int.add.checked", ["subtotal", "d"]),
    ):
        ops.append({"op": opcode, "args": args,
                    "out": [{"name": name, "type": "u64"}], "attrs": {}})
    function = {"name": "mac32", "params": params, "returns": ["u64"],
                "effects": ["trap"], "entry": "entry",
                "blocks": [{"id": "entry", "params": params, "ops": ops,
                            "term": {"op": "ret", "values": ["answer"]}}]}
    return {"schema": "hepta.hia.program.v8", "module": "hcsn_q48_limb_mac32",
            "functions": [function]}


def main():
    started = time.perf_counter_ns()
    weights, provenance = load_weights()
    rng = random.Random(SEED)
    unique, trace_count = {}, 0

    def trace(a, b, c, d):
        nonlocal trace_count
        value = mac32(a, b, c, d)
        unique[(a, b, c, d)] = value
        trace_count += 1
        return value

    states_cases = [[0] * 151, [LIMIT] * 151, [-LIMIT] * 151,
                    [LIMIT - 1] * 151, [LIMIT if i % 2 else -LIMIT for i in range(151)]]
    for index in range(151):
        states = [0] * 151
        states[index] = LIMIT
        states_cases.append(states)
    states_cases.extend([[rng.randrange(-LIMIT, LIMIT + 1) for _ in range(151)] for _ in range(16)])
    for states in states_cases:
        assert aggregate(weights, states, trace) == independent_oracle(weights, states)
    products = 0
    for q in weights + [1, MASS]:
        for state in [0, 1, BASE - 1, BASE, LIMIT - 1, LIMIT]:
            assert undigits(multiply(q, state)) == q * state
            products += 1

    primitives = list(itertools.product([0, 1, 1 << 31, MASK], repeat=4))
    for q in weights:
        primitives.append((q % BASE, MASK, MASK, MASK))
    primitives += [(q // BASE, MASK, MASK, MASK) for q in weights]
    primitives = list(dict.fromkeys(primitives))
    invalid = []
    for index in range(4):
        for value in [BASE, (1 << 64) - 1]:
            args = [1, 1, 1, 1]
            args[index] = value
            invalid.append(args)
            try:
                mac32(*args)
            except ValueError:
                pass
            else:
                raise AssertionError("out-of-domain limb was admitted")
    if len(primitives) + len(invalid) > 512:
        raise AssertionError("frozen native workload exceeds discovered 512-case bound")
    cases = [{"function": "mac32", "arguments": list(args),
              "expected": {"status": "returned", "values": [mac32(*args)]}} for args in primitives]
    cases += [{"function": "mac32", "arguments": args,
               "expected": {"status": "trapped"}} for args in invalid]
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    sources = [save("mac32.core.json", program()), save("WORKLOAD.v1.json", workload, compact=True)]
    if any(entry["bytes"] > 65536 for entry in sources):
        raise AssertionError("retained UTF-8 artifact exceeds discovered 65536-character bound")
    sources.append(save("OBJECTIVE.v1.json", {
        "schema": "hepta.hia.agent.objective.v1", "metric": "artifact_bytes",
        "required_claims": ["core_admission", "behavior_equivalence", "encoding_check", "lowering_refinement"],
        "allow_unchanged": True, "min_improvement_ratio": 0.0, "require_net_benefit": False,
    }))
    sources.append(save("COST_POLICY.v1.json", {
        "schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
        "external_costs": {"model_tokens": None, "model_wall_ns": None, "discovery_wall_ns": None},
        "external_costs_complete": False,
    }))
    result = {
        "schema": "hepta.hcsn.hia-limb-composition.qualification.v1", "random_seed": SEED,
        "source_git": "036e737ce7c5ba3c811ff5eaef6444c1569acd3a", "q48_provenance": provenance,
        "host_aggregate_cases": len(states_cases), "host_product_cases": products,
        "host_primitive_invocations": trace_count, "host_distinct_primitive_inputs": len(unique),
        "native_frozen_positive_inputs": len(primitives), "native_frozen_negative_inputs": len(invalid),
        "native_frozen_cases": len(cases), "host_reference_passed": True,
        "state_bound": LIMIT, "accumulator_bound": ACC_LIMIT,
        "native_execution_performed_by_this_script": False,
        "whole_native_buffer_kernel_qualified": False,
        "full_composition_uses_host_limb_split_carry_sign_and_rounding": True,
        "elapsed_ns": time.perf_counter_ns() - started, "artifacts": sources,
    }
    save("RESULTS.host.v1.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
