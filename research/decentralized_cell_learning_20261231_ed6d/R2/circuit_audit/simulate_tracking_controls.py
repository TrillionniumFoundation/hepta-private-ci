"""Exact synthetic controls for the conditional moving-target tracking bound."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import math
import time

ROOT = Path(__file__).resolve().parent
W = (F(1), F(2), F(1))
K = ((F(1, 4), F(1, 8), F(0)),
     (F(1, 4), F(1, 4), F(1, 4)),
     (F(0), F(1, 8), F(1, 4)))
Q, B, D, EPS, V = F(1, 2), 3, 2, F(1, 1000), F(1, 100)
STEPS = 300

def exact(value):
    return {"fraction": str(value), "float": float(value)}

def norm(vector):
    return max(abs(x) / w for x, w in zip(vector, W))

def target(k):
    phase = k % 40
    triangle = min(phase, 40 - phase)
    return tuple(V * triangle * w for w in W)

def matvec(matrix, vector):
    return tuple(sum(a * b for a, b in zip(row, vector)) for row in matrix)

def matrix_control():
    row_gains = tuple(sum(abs(K[i][j]) * W[j] for j in range(3)) / W[i]
                      for i in range(3))
    assert row_gains == (Q, Q, Q)
    assert matvec(K, W) == tuple(Q * w for w in W)
    # X is the weighted box of radius 2. Max target is W/5; bias is target/2.
    assert Q * 2 + F(1, 10) + EPS <= 2
    states = {k: tuple(p + F(3, 2) * w for p, w in zip(target(k), W))
              for k in range(-D, 1)}
    errors = {k: norm(tuple(x - p for x, p in zip(state, target(k))))
              for k, state in states.items()}
    update_events = [[] for _ in range(3)]
    delay_max = 0
    for k in range(STEPS):
        i = k % 3
        update_events[i].append(k)
        mixed = []
        for j in range(3):
            delay = (k + 2 * j) % (D + 1)
            delay_max = max(delay_max, delay)
            mixed.append(states[k - delay][j])
        p = target(k)
        bias = tuple(a - b for a, b in zip(p, matvec(K, p)))
        value = sum(a * b for a, b in zip(K[i], mixed)) + bias[i]
        sign = 1 if (k // 3) % 2 == 0 else -1
        out = list(states[k])
        out[i] = value + sign * EPS * W[i]
        states[k + 1] = tuple(out)
        errors[k + 1] = norm(tuple(x - p for x, p in zip(out, target(k + 1))))
        assert norm(out) <= 2
        assert norm(tuple(a - b for a, b in zip(target(k + 1), target(k)))) <= V
    for start in range(STEPS - B + 1):
        assert {k % 3 for k in range(start, start + B)} == {0, 1, 2}
    eta = EPS + (Q * D + B) * V
    steady = eta / (1 - Q)
    initial = max(errors[k] for k in range(-D, B))
    trace = []
    for k in range(B, STEPS + 1):
        recurrence = Q * max(errors[s] for s in range(k - B - D, k)) + eta
        envelope = steady + Q ** (1 + (k - B) // (B + D)) * max(initial - steady, 0)
        assert errors[k] <= recurrence
        assert errors[k] <= envelope
        trace.append({"event": k, "error": str(errors[k]), "envelope": str(envelope),
                      "recurrence": str(recurrence)})
    delta = (1 - Q) * V
    R = F(1, 10)
    delta_limit = (R * (1 - Q) - EPS) * (1 - Q) / (Q * D + B)
    assert delta <= delta_limit
    assert EPS / (1 - Q) + (Q * D + B) * delta / (1 - Q) ** 2 == steady
    assert steady <= R
    trace_path = ROOT / "TRACKING_EXACT_TRACE.json"
    trace_path.write_text(json.dumps(trace, indent=2) + "\n")
    return {
        "kind": "synthetic_affine_three_coordinate_control",
        "events": STEPS, "validated_tracking_points": len(trace),
        "logical_B": B, "logical_D": D, "observed_max_delay": delay_max,
        "common_weighted_gains": [exact(x) for x in row_gains],
        "epsilon": exact(EPS), "fixed_point_drift": exact(V),
        "operator_change": exact(delta), "tracking_budget": exact(R),
        "operator_change_limit": exact(delta_limit),
        "initial_history_bound": exact(initial), "steady_bound": exact(steady),
        "last_100_max_error": exact(max(errors[k] for k in range(STEPS - 99, STEPS + 1))),
        "trace_sha256": hashlib.sha256(trace_path.read_bytes()).hexdigest(),
        "all_recurrence_and_envelope_checks_passed": True
    }

def scalar_sharp_control(delay, parameter_delay=0):
    q, eps, v = F(1, 2), F(1, 1000), F(1, 100)
    steady = (eps + (1 + q * delay) * v) / (1 - q) + parameter_delay * v
    start = parameter_delay
    xs = {k: v * k - steady for k in range(start - delay, start + 1)}
    for k in range(start, start + 200):
        xs[k + 1] = q * xs[k - delay] + (1 - q) * v * (k - parameter_delay) - eps
        assert xs[k + 1] == v * (k + 1) - steady
    assert steady > eps / (1 - q)
    return {"kind": "synthetic_scalar_exact_equality", "B": 1, "D": delay,
            "parameter_version_delay": parameter_delay, "start_event": start,
            "events": 200, "steady_bound": exact(steady),
            "bound_attained_at_every_event": True,
            "static_target_bound_is_invalid": True}

def omitted_drift_control():
    v = F(1, 100)
    # F^k(x)=v*k, q=0, B=1, D=0, epsilon=0.
    error = abs(F(0) - v)
    assert error == v and error > 0
    return {"kind": "synthetic_q_zero_moving_target_counterexample",
            "event": 1, "actual_error": exact(error), "wrong_static_bound": 0}

def paired_summary():
    # Post-hoc descriptive analysis of frozen primary predictions; no fitting or selection.
    fixed, regressed, total = 25, 21, 3498
    discordant = fixed + regressed
    numerator = 2 * sum(math.comb(discordant, i) for i in range(min(fixed, regressed) + 1))
    p = min(F(1), F(numerator, 2 ** discordant))
    return {
        "kind": "post_hoc_descriptive_exact_mcnemar",
        "source": "frozen prior/protected-QP official test outputs, unchanged candidates",
        "total_examples": total, "fixed_errors": fixed, "new_errors": regressed,
        "net_correct": fixed - regressed, "accuracy_change": exact(F(fixed - regressed, total)),
        "two_sided_conditional_p": exact(p),
        "hypothesis": "exchangeable paired binary correctness; discordant directions Bernoulli(1/2)",
        "sampling_assumption_verified": False,
        "new_evaluation_examples": 0,
        "candidate_fit_or_selection": False,
        "production_reward_or_adoption_authorized": False,
        "interpretation": "Descriptive model-based summary; not evidence of improvement at 5%, not a user/operator experiment."
    }

def main():
    started = time.perf_counter()
    result = {"schema": "hepta.async.moving-target.exact-controls.v1",
              "experiment_class": "synthetic exact rational controls and descriptive frozen-output arithmetic",
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "source_commit_audited": "8f002e40209b849d55f56a33a35f3e006a63bf70",
              "matrix_control": matrix_control(),
              "scalar_controls": [scalar_sharp_control(d) for d in (0, 2, 5)],
              "stale_parameter_control": scalar_sharp_control(2, parameter_delay=3),
              "omitted_drift_control": omitted_drift_control(),
              "readout_paired_summary": paired_summary(),
              "native_hcsn_or_hia_execution": False,
              "multi_machine_runtime_execution": False,
              "real_user_or_teacher_trajectory": False,
              "all_exact_controls_passed": True,
              "elapsed_seconds_inside_script": time.perf_counter() - started}
    path = ROOT / "TRACKING_EXACT_RESULTS.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
