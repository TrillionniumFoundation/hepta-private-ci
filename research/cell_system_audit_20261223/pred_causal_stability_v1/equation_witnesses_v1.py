"""Exact closed-form witnesses. No production module, native library, model or data is executed."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import time

Q = 1 << 24
D = F(1, Q)
checks = 0

def require(condition, label):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(label)

def main():
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    z = [0] * 5
    left = [-1, -2, 0, 0, 0]
    right = [-2, -1, 0, 0, 0]
    drive = [Q, Q, 0, 0, 0]
    require(round(F(-1, 2)) == 0 and round(F(-2, 2)) == -1, "nearest-even negative tie")
    h1 = [round(F(x, 2)) + y for x, y in zip(left, drive)]
    h2 = [round(F(x, 2)) + y for x, y in zip(right, drive)]
    require(h1 == [Q, Q - 1, 0, 0, 0], "first closed-form potential")
    require(h2 == [Q - 1, Q, 0, 0, 0], "second closed-form potential")
    require(h1[0] > h1[1] > 0 and h2[1] > h2[0] > 0, "strict opposite winners")
    a, b = [Q, 0, 0, 0, 0], [0, Q, 0, 0, 0]
    state1, state2 = [h1, a, z, z, a], [h2, b, z, z, b]
    before = max(abs(x - y) for x, y in zip(left, right))
    after = max(abs(x - y) for row, col in zip(state1, state2) for x, y in zip(row, col))
    require((before, after) == (1, Q), "one-LSB state separation becomes Q")
    require(sum(a) < 4 * Q and sum(b) < 4 * Q, "no eligibility radial projection")
    ta, tb = [Q // 8, 0, 0, 0, 0], [0, Q // 8, 0, 0, 0]
    sa = [x - y for x, y in zip(drive, ta)]
    sb = [x - y for x, y in zip(drive, tb)]
    require(sa[1] == Q > sa[0] == 7 * Q // 8, "A maps to winner 1")
    require(sb[0] == Q > sb[1] == 7 * Q // 8, "B maps to winner 0")
    raw1 = [x + y - Q // 8 for x, y in zip(ta, b)]
    raw2 = [x + y - Q // 8 for x, y in zip(tb, a)]
    clip = lambda v: [min(Q // 8, max(0, x)) for x in v]
    require(clip(raw1) == tb and clip(raw2) == ta, "threshold two-cycle")
    first = [x - Q // 8 for x in a]
    projection_counts = [sum(x != y for x, y in zip(v, clip(v))) for v in [first, raw1, raw2]]
    require(projection_counts == [5, 4, 4], "initial and periodic clipping counts")
    require(F(1, 2) + 8 * F(1, 2) / 16 == F(3, 4), "weighted eligibility contraction coefficient")
    require(10 * D / 16 <= D, "pairwise rounding residual")
    require(F(11, 16) + 3 * D < 1, "invariant eligibility L1 bound")
    require(F(3, 8) - D / 2 >= F(1, 4), "positive axis invariant lower bound")
    require(F(5, 8) + D / 2 <= F(3, 4), "positive axis invariant upper bound")
    require(1 - F(1057, 2048) == F(991, 2048), "lattice descent coefficient")
    report = {
        "schema": "hepta.prediction-stability.equation-witnesses.v1",
        "status": "PASS_CLOSED_FORM_IDENTITIES_ONLY",
        "source_commit": "47067a56e3dfdb2196e694e8fbbd7bf5037cd43c",
        "Q": Q,
        "equation_assertions": checks,
        "amplification": {
            "input_potential_left": left, "input_potential_right": right,
            "common_second_drive": drive, "output_potential_left": h1,
            "output_potential_right": h2, "output_activation_left": a,
            "output_activation_right": b, "linf_before_integer": before,
            "linf_after_integer": after, "ratio": str(F(after, before)),
            "scope": "five numerical state vectors; excludes journal identity and counters"
        },
        "period_two": {
            "constant_drive": drive, "threshold_A": ta, "threshold_B": tb,
            "activation_A": a, "activation_B": b, "scores_from_A": sa,
            "scores_from_B": sb, "projection_counts_first_A_to_B_B_to_A": projection_counts,
            "scope": "autonomous numerical state; time, generation and sequence IDs do not repeat"
        },
        "conditional_profile": {
            "required": "fixed active set, no inhibition, fixed zero thresholds, decay1/2, no radial projection",
            "metric": "max(h,a,r,e/16) differences in physical units",
            "one_step_bound": "D_next <= 3*D_current/4 + Delta",
            "iterated_bound": "D_n <= (3/4)^n*D_0 + 4*Delta*(1-(3/4)^n)",
            "rounding_residual_upper": str(D),
            "nonempty_invariant_eligibility_bound": str(F(11, 16) + 3 * D),
            "synchronous_only": True
        },
        "delayed_learning": {
            "fixed_feature_fixed_parent_lipschitz_bound": "1057/1024",
            "eta": "1/2", "lattice_descent_coefficient": "991/2048",
            "stale_gradient_term_required": "L*norm(theta_current-theta_forecast)*norm(displacement)",
            "proof_location": "PRED_CAUSAL_TARGET_ZH.md"
        },
        "production_imports": 0, "production_calls": 0, "rust_tests": 0,
        "native_f0_calls": 0, "reader_forwards": 0, "data_reads": 0, "training_runs": 0,
        "not_a_production_execution_or_empirical_utility_test": True,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "wall_ns": time.perf_counter_ns() - started,
        "process_cpu_ns": time.process_time_ns() - cpu
    }
    raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    path = Path(__file__).with_name("EQUATION_WITNESSES_V1.json")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({"path": str(path), "bytes": len(raw),
                      "sha256": hashlib.sha256(raw).hexdigest(),
                      "equation_assertions": checks, "production_calls": 0}, sort_keys=True))

if __name__ == "__main__":
    main()
