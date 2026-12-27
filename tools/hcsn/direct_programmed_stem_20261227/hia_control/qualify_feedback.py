#!/usr/bin/env python3
"""Exercise native H3 choices inside a host-owned Bayesian feedback loop."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform

if __package__:
    from .compile_selector import SB, SW, control, integer_oracle
    from .native_selector import NativeH3Selector
else:
    from compile_selector import SB, SW, control, integer_oracle
    from native_selector import NativeH3Selector


def qualify(bundle, base, output):
    selector = NativeH3Selector(bundle)
    generation = control.load_generation(base)
    exact = [[Fraction.from_float(float.fromhex(x)) for x in row]
             for row in selector.weights["alpha_exact_binary64_hex"]]
    observations, maximum_error = [], 0.0
    history = ("quiet", "quiet", "active", "active", "quiet", "active")
    for initial_ready in (.05, .95):
        belief = control.Belief(1 - initial_ready, initial_ready)
        for step, observation in enumerate(history):
            p = Fraction.from_float(belief.ready)
            result = selector.select_probability(belief.ready)
            expected, index = integer_oracle(selector.weights["unsigned_weights"], result["ready_q30"])
            assert result["packed_native_result"] == expected and result["policy_index"] == index
            values = [a * (1 - p) + b * p for a, b in exact]
            best = max(values)
            ordered = sorted(values, reverse=True)
            margin = ordered[0] - ordered[1]
            # L <= 2, so 2*epsilon + 2/SB is a conservative original-belief margin.
            separated = margin > 2 * (Fraction(1, SW) + Fraction(1, SB))
            if separated:
                assert index == values.index(best)
            error = abs(Fraction(result["packed_native_result"] >> 7, SW) - 1 - best)
            assert error <= Fraction(3, 2 * SW) + Fraction(1, SB)
            maximum_error = max(maximum_error, float(error))
            posterior, likelihood = control.update_belief(
                generation, belief, result["action"], observation)
            observations.append({"initial_ready": initial_ready, "step": step + 1,
                "prior": belief.array().tolist(), "native_result": result,
                "separated": separated, "exact_margin": str(margin),
                "value_abs_error": float(error), "observation": observation,
                "observation_likelihood": likelihood,
                "host_posterior": posterior.array().tolist()})
            # The selector's scalar contract is (1-p,p), with p a binary64 number.
            belief = control.Belief(1 - posterior.ready, posterior.ready)
    report = {"schema": "hcsn.hia.frozen-h3-native-feedback.v1",
        "native_calls": len(observations), "exact_integer_matches": len(observations),
        "separated_policy_matches": sum(x["separated"] for x in observations),
        "maximum_value_abs_error": maximum_error,
        "host": {"system": platform.system(), "machine": platform.machine()},
        "mode": "re-plan horizon3 after each host observation; not one shrinking-horizon native tree",
        "native_scope": "fixed alpha scoring and selection only",
        "native_binding_identity": selector.identity,
        "adapter_sha256": hashlib.sha256(Path(__file__).with_name("native_selector.py").read_bytes()).hexdigest(),
        "loader_mode": "bounded immutable byte snapshots; verified sealed Linux memfd ELF",
        "host_scope": "belief representation, Bayesian transition/emission update, action label decoding",
        "external_actions_executed": False, "whole_pomdp_native": False,
        "integrated_into_dense_stem": False, "gpu_calls": 0,
        "observations": observations}
    Path(output).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "observations"}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    qualify(args.bundle, args.base, args.output)
