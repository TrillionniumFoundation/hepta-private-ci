#!/usr/bin/env python3
"""Independent arbitrary-precision oracle and observation checker; imports no HIA."""
import argparse
import hashlib
import json
import random
from pathlib import Path

if not __debug__:
    raise RuntimeError("This checker requires Python assertions; optimized mode is forbidden.")

M = 1 << 27
P = 1 << 54
BASE = 1 << 64
CAP = 65536
SEED = 6202112026

def encode(value):
    high, low = divmod(value, BASE)
    return high, low

def oracle(high, low, x, y, n, word):
    assert -(1 << 63) <= high < (1 << 63)
    assert 0 <= low < BASE
    assert -(1 << 31) <= x < (1 << 31)
    assert -(1 << 31) <= y < (1 << 31)
    assert 0 <= n < (1 << 32) and 0 <= word < 256
    before = high * BASE + low
    if not (-M <= x <= M and -M <= y <= M and n < CAP
            and word <= 2 and -n * P <= before <= n * P):
        return {"status": "trapped"}
    after = before + x * y
    count = n + 1
    assert -count * P <= after <= count * P
    new_high, new_low = encode(after)
    answer = (new_low, new_high % BASE, count)[word]
    return {"status": "returned", "values": [answer]}

def create_json(path, data):
    raw = (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()
    with path.open("xb") as output:
        output.write(raw)
    return hashlib.sha256(raw).hexdigest()

def fixtures():
    valid = [
        ("zero", 0, 0, 0, 0),
        ("maximum_positive_product", 0, M, M, 0),
        ("maximum_negative_product", 0, M, -M, 0),
        ("two_negative_factors", 0, -M, -M, 0),
        ("negative_nonmaximum_product", 0, -1234567, 7654321, 0),
        ("positive_low_word_carry", BASE - 1, 1, 1, 1025),
        ("positive_low_word_borrow", BASE, -1, 1, 1024),
        ("negative_to_zero_carry", -1, 1, 1, 1),
        ("negative_low_word_borrow", -BASE, -1, 1, 1024),
        ("negative_low_word_exact_zero", -BASE + 1, -1, 1, 1025),
        ("negative_high_word_carry", -BASE - 1, 1, 1, 1025),
        ("positive_two_to_seventy", (CAP - 1) * P, M, M, CAP - 1),
        ("negative_two_to_seventy", -(CAP - 1) * P, M, -M, CAP - 1),
        ("zero_product_final_row", (CAP - 1) * P, 0, M, CAP - 1),
        ("opposite_product_positive_state", (CAP - 1) * P, -M, M, CAP - 1),
        ("opposite_product_negative_state", -(CAP - 1) * P, M, M, CAP - 1),
    ]
    rng = random.Random(SEED)
    constructions = {}
    for index in range(8):
        repeated_rows = rng.randrange(CAP - 5)
        sign = rng.choice((-1, 1))
        tail = [(rng.randint(-M, M), rng.randint(-M, M)) for _ in range(4)]
        before = sign * repeated_rows * P + sum(x * y for x, y in tail)
        name = "seeded_reachable_state_%02d" % index
        valid.append((name, before, rng.randint(-M, M), rng.randint(-M, M), repeated_rows + 4))
        constructions[name] = {
            "repeated_rows": repeated_rows,
            "repeated_pair": [sign * M, M],
            "tail_pairs": tail,
            "scope": "Reference construction of an admissible input state; not a measured execution of this entire prefix.",
        }
    invalid = [
        ("capacity_zero_state", 0, 0, 0, CAP, 0),
        ("capacity_positive_terminal", CAP * P, 0, 0, CAP, 0),
        ("capacity_negative_terminal", -CAP * P, 0, 0, CAP, 0),
        ("count_above_capacity", 0, 0, 0, CAP + 1, 0),
        ("count_u32_max", 0, 0, 0, (1 << 32) - 1, 0),
        ("x_one_above", 0, M + 1, 1, 0, 0),
        ("x_one_below", 0, -M - 1, 1, 0, 0),
        ("y_one_above", 0, 1, M + 1, 0, 0),
        ("y_one_below", 0, 1, -M - 1, 0, 0),
        ("nonzero_initial_positive", 1, 0, 0, 0, 0),
        ("nonzero_initial_negative", -1, 0, 0, 0, 0),
        ("one_above_row_bound", (CAP - 1) * P + 1, 0, 0, CAP - 1, 0),
        ("one_below_row_bound", -(CAP - 1) * P - 1, 0, 0, CAP - 1, 0),
        ("one_above_global_bound", CAP * P + 1, 0, 0, CAP - 1, 0),
        ("one_below_global_bound", -CAP * P - 1, 0, 0, CAP - 1, 0),
        ("invalid_word_three", 0, 0, 0, 0, 3),
        ("invalid_word_255", 0, 0, 0, 0, 255),
        ("high_i64_max", ((1 << 63) - 1) * BASE, 0, 0, 0, 0),
        ("high_i64_min", -(1 << 63) * BASE, 0, 0, 0, 0),
    ]
    return valid, invalid, constructions

def generate(root):
    valid, invalid, constructions = fixtures()
    cases = []
    manifest = []
    for name, before, x, y, n in valid:
        high, low = encode(before)
        assert abs(before) <= n * P
        indices = []
        for word in range(3):
            arguments = [high, low, x, y, n, word]
            expected = oracle(*arguments)
            assert expected["status"] == "returned"
            indices.append(len(cases))
            cases.append({"function": "q48_accumulate_word", "arguments": arguments, "expected": expected})
        manifest.append({
            "name": name, "kind": "valid", "indices": indices,
            "before_decimal": str(before), "after_decimal": str(before + x * y),
            "high_decimal": str(high), "low_decimal": str(low),
            "x": x, "y": y, "count_before": n, "count_after": n + 1,
            "construction": constructions.get(name),
        })
    for name, before, x, y, n, word in invalid:
        high, low = encode(before)
        arguments = [high, low, x, y, n, word]
        expected = oracle(*arguments)
        assert expected["status"] == "trapped"
        manifest.append({"name": name, "kind": "rejected", "indices": [len(cases)],
                         "before_decimal": str(before), "high_decimal": str(high),
                         "low_decimal": str(low), "x": x, "y": y, "count_before": n, "word": word})
        cases.append({"function": "q48_accumulate_word", "arguments": arguments, "expected": expected})
    workload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases,
                "warmup_iterations": 0, "repetitions": 1}
    assert len(cases) <= 512
    for case in cases:
        assert case["expected"] == oracle(*case["arguments"])
    digest = create_json(root / "workload.json", workload)
    create_json(root / "cases.json", {"seed": SEED, "valid_states": len(valid),
                                    "rejected_states": len(invalid), "fixtures": manifest})
    print(json.dumps({"workload_sha256": digest, "workload_records": len(cases),
                      "valid_states": len(valid), "rejected_states": len(invalid),
                      "distinct_abi_inputs": len({tuple(c["arguments"]) for c in cases})}))

def check(root, measurements_path, expected_measurement_sha256):
    raw = measurements_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == expected_measurement_sha256, (digest, expected_measurement_sha256)
    measured = json.loads(raw)
    workload = json.loads((root / "workload.json").read_bytes())
    manifest = json.loads((root / "cases.json").read_bytes())
    observations = measured["observations"]
    assert measured["planned_workload_complete"] is True
    assert measured["universal_equivalence_or_native_refinement_proved"] is False
    assert len(observations) == len(workload["cases"])
    for index, (expected_case, actual) in enumerate(zip(workload["cases"], observations, strict=True)):
        assert actual["index"] == index
        assert actual["function"] == expected_case["function"]
        assert actual["arguments"] == expected_case["arguments"]
        expected = oracle(*expected_case["arguments"])
        assert expected_case["expected"] == expected
        for field in ("baseline_vm", "candidate_vm", "baseline_native", "candidate_native"):
            got = actual[field]
            assert got["status"] == expected["status"], (index, field, got, expected)
            if expected["status"] == "returned":
                assert got["values"] == expected["values"], (index, field, got, expected)
            if "mismatch" in got:
                assert got["mismatch"] is False, (index, field, got)
    packed = []
    for fixture in manifest["fixtures"]:
        if fixture["kind"] != "valid":
            continue
        rows = [observations[i] for i in fixture["indices"]]
        prefix = rows[0]["arguments"][:5]
        assert all(row["arguments"][:5] == prefix for row in rows)
        for role in ("baseline_native", "candidate_native"):
            low, high_bits, new_n = [row[role]["values"][0] for row in rows]
            high = high_bits - BASE if high_bits >= (BASE >> 1) else high_bits
            combined = high * BASE + low
            assert str(combined) == fixture["after_decimal"]
            assert new_n == fixture["count_after"]
            assert abs(combined) <= new_n * P <= CAP * P
            packed.append({"case": fixture["name"], "role": role,
                           "high_decimal": str(high), "low_decimal": str(low),
                           "combined_decimal": str(combined), "count": new_n})
    normal_calls = 0
    trap_calls = 0
    role_counts = {}
    for role, run in measured["native_runs"].items():
        normal = run["normal"]
        assert normal["returncode"] == 0 and normal["termination_confirmed"] is True
        assert normal["report"]["complete"] is True
        calls = normal["report"]["measured_calls"]
        traps = len(run["traps"])
        assert calls == 3 * manifest["valid_states"]
        assert traps == manifest["rejected_states"]
        normal_calls += calls
        trap_calls += traps
        role_counts[role] = {"normal_calls": calls, "intentional_trap_calls": traps}
    summary = {
        "schema": "hepta.research.hia-q48-independent-check.v1",
        "status": "PASS_FINITE_FUNCTIONAL_INTEROP",
        "oracle": "Python arbitrary-precision before + x*y; no HIA import and no limb-add emulation",
        "integer_transport": "Raw UTF-8 workload/measurements; no JavaScript numeric JSON round-trip",
        "workload_sha256": hashlib.sha256((root / "workload.json").read_bytes()).hexdigest(),
        "measurement_sha256": digest,
        "source_sha256": hashlib.sha256((root / "accumulator.hia").read_bytes()).hexdigest(),
        "reference_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "workload_records": len(observations),
        "distinct_abi_inputs": len({tuple(c["arguments"]) for c in workload["cases"]}),
        "valid_states": manifest["valid_states"], "rejected_states": manifest["rejected_states"],
        "normal_native_calls": normal_calls, "intentional_trap_native_calls": trap_calls,
        "total_native_calls": normal_calls + trap_calls,
        "per_role": role_counts, "packed_successful_states": packed,
        "signed_terminal_bound_decimal": str(CAP * P),
        "native_all_input_refinement_requested": False,
        "universal_native_equivalence_proved": False,
        "stateful_production_integration_executed": False,
    }
    create_json(root / "evidence" / "reference_check.json", summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "packed_successful_states"}, sort_keys=True))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("generate", "check"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--measurements", type=Path)
    parser.add_argument("--measurement-sha256")
    args = parser.parse_args()
    if args.mode == "generate":
        generate(args.root)
    else:
        assert args.measurements and args.measurement_sha256
        check(args.root, args.measurements, args.measurement_sha256)

if __name__ == "__main__":
    main()
