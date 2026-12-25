"""Derive pinned fit53 task support and demonstrate native gate sample limits.

This is an objective/power check, not a model quality experiment or a new
registration of the frozen eight-arm experiment's testing family.
"""
import argparse
import hashlib
import importlib.util
import json
from fractions import Fraction
from pathlib import Path


PINS = {
    "joint_task.py": "51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5",
    "joint_protocol.json": "1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606",
}
NATIVE_SHA = "6b364aeda8469bb1c5d7f6cc60177af93bd32bf82cb5deffcf6fd234f4213d18"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-sources", required=True, type=Path)
    parser.add_argument("--native-package", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    for name, expected in PINS.items():
        raw = (args.original_sources / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Original source mismatch: " + name)
    protocol = json.loads((args.original_sources / "joint_protocol.json").read_text(),
                          parse_float=Fraction)
    module_spec = importlib.util.spec_from_file_location(
        "fit53_power_native_reference", args.native_package / "paired_ndu.py")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    gate = module.NativeGate(args.native_package / "native-release/ndu_gate.so",
                             args.native_package / "native-release/qualification.json",
                             expected_sha256=NATIVE_SHA)
    result = {
        "schema": "fit53-task-support-native-power-v1",
        "source_pins": PINS,
        "source_code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "counts_from_manual_source_proof": {
            "read_max": 3, "repair_max": 3, "nonterminal_ticks_max": 6,
            "reason": "Initial budget=3; only READ decrements it; only failed READ breaks; REPAIR requires broken and clears it; every nonterminal action advances tick to deadline6.",
        },
        "support_scope": "Exact real task episode reward minus nonnegative costs; terminal reward in {-1,0,1}.",
        "binary64_full_actor_support_proven": False,
        "numeric_scope": "An actual floating-point evaluator requires outward rounding or a separately validated envelope. This script does not certify its full posterior/transition execution.",
        "comparisons_in_illustrative_family": 28,
        "illustrative_family_alpha": "1/32",
        "illustrative_each_alpha": "1/1024",
        "alpha_bits": 10,
        "native_sha256": gate.sha256,
        "qualification_sha256": gate.qualification_sha256,
        "power_necessary_condition": "Even q_i=B and gamma=0 require n>2*m for strict acceptance.",
        "frozen_experiment_modified": False,
        "model_quality_measurements": 0,
        "fresh_entropy_draws": 0,
        "domains": {},
    }
    for name, key in [("iid", "train_domain"), ("ood", "ood_domain")]:
        domain = protocol[key]
        cost = (3 * max(domain["prices"]) + 3 * domain["repair_price"]
                + 6 * max(domain["durations"]) * domain["latency_price"])
        span = 2 + cost
        units = span * 1000
        if units.denominator != 1:
            raise ValueError("Expected exact quantized semantic span")
        bound = units.numerator
        cases = []
        for n in [16, 20, 21]:
            arguments = [n, n * bound, 0, 0, bound, 10]
            native = gate(*arguments)
            reference = module.gate_integer(*arguments)
            if native != reference or native != int(n > 20):
                raise AssertionError("Native strict-bound disagreement")
            cases.append({"n": n, "arguments": arguments, "native": native,
                          "reference": reference, "scope": "Hypothetical maximal positive differences, not observed model rows"})
        result["domains"][name] = {
            "semantic_max_cost": str(cost), "semantic_min_utility": str(-1-cost),
            "semantic_max_utility": "1", "semantic_utility_span": str(span),
            "native_power_cases": cases,
        }
    gate.check_identity()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(json.dumps({"output": str(args.output), "native_cases": 6,
                      "n16_all_maximal_input_rejected": True,
                      "model_quality_measurements": 0}))


if __name__ == "__main__":
    main()
