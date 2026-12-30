"""Compose native projected mode edits with native delayed gain updates.

This is a bounded synthetic integration experiment. Both numerical operations
execute in their pinned HIA images; scheduling and edit proposals are Python.
"""

import argparse
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import platform
import random
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "cell_graph_20261229"))
sys.path.insert(0, str(HERE.parent / "native_plasticity_20261229"))

from gain_bounds import GainBound, GainMode, check_trace
from native_fixed_gain import NativeFixedGain
from native_projected_edit import NativeProjectedEdit, LIMIT


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def bound_for(delay, schedule):
    modes = []
    for diagonal, neighbor, offset in ((Fraction(1, 2), Fraction(1, 4), 1),
                                      (Fraction(5, 8), Fraction(1, 8), -1)):
        matrix = [[Fraction(0) for _ in range(7)] for _ in range(7)]
        for i in range(7):
            matrix[i][i] = diagonal
            matrix[i][(i + offset) % 7] = neighbor
        modes.append(GainMode(matrix, [9] * 7))
    return GainBound([1] * 7, modes, "3/4", max_delay=delay,
                     sweep_steps=1 if schedule == "synchronous" else 7)


class IntegerReference:
    def __init__(self):
        self.gain_calls = 0
        self.edit_calls = 0

    def step(self, x, y, mode, noise):
        self.gain_calls += 1
        numerator = (4 + mode) * x + (2 - mode) * y
        return -(-numerator // 8) + noise

    def project(self, weight, upper, positive, negative):
        self.edit_calls += 1
        return max(0, min(upper, weight + positive - negative))


def proposal(rule, tick, history):
    if rule == "history":
        index = tick % 7
        desired = int(history[-1][index] > history[-1][(index + 1) % 7])
        return desired, 1 - desired
    if rule == "large_cancellation":
        phase = tick % 4
        if phase == 0:
            return LIMIT, 0
        if phase == 2:
            return 0, LIMIT
        return LIMIT, LIMIT
    raise ValueError("unknown edit proposal rule")


def generate(rule, delay, schedule, gain, projection):
    if rule not in ("history", "large_cancellation"):
        raise ValueError("unknown rule")
    if type(delay) is not int or not 0 <= delay <= 256:
        raise ValueError("invalid delay")
    if schedule not in ("synchronous", "round_robin"):
        raise ValueError("unknown schedule")
    initial = [[(i + 1) * (1 << 24) + past * 97 for i in range(7)]
               for past in range(delay + 1)]
    history = [row[:] for row in initial]
    rng = random.Random(20261229 + delay * 1009
                        + (1 if schedule == "round_robin" else 0))
    mode = 0
    events, edits = [], []
    for tick in range(420):
        positive, negative = proposal(rule, tick, history)
        previous_mode = mode
        mode = projection.project(mode, 1, positive, negative)
        edits.append([previous_mode, positive, negative, mode])
        active = list(range(7)) if schedule == "synchronous" else [tick % 7]
        delays = [[rng.randrange(delay + 1) for _ in range(7)] for _ in range(7)]
        next_state = list(history[-1])
        for i in active:
            neighbor = (i + (1 if mode == 0 else -1)) % 7
            x = history[-1 - delays[i][i]][i]
            y = history[-1 - delays[i][neighbor]][neighbor]
            next_state[i] = gain.step(x, y, mode, rng.randrange(9))
        events.append([mode, active, delays, next_state])
        history.append(next_state)
        history = history[-delay - 1:]
    return {"initial_history": initial, "edits": edits, "events": events}


def discontinuity_counterexample(gain, projection):
    scale = 1 << 24
    left = [scale, scale, 0, 0, 0, 0, 0]
    right = [scale + 1, scale, 0, 0, 0, 0, 0]
    rows = []
    for state in (left, right):
        positive, negative = proposal("history", 0, [state])
        mode = projection.project(0, 1, positive, negative)
        neighbor = 1 if mode == 0 else 6
        output = gain.step(state[0], state[neighbor], mode, 0)
        rows.append({"state": state, "mode": mode, "coordinate_zero_output": output})
    input_distance = max(abs(x - y) for x, y in zip(left, right))
    output_distance = abs(rows[0]["coordinate_zero_output"] - rows[1]["coordinate_zero_output"])
    if input_distance != 1 or output_distance != (1 << 21) - 1:
        raise ArithmeticError("actual discontinuity example differs")
    if Fraction(output_distance) <= Fraction(3, 4) * input_distance + 1:
        raise ArithmeticError("expected incremental bound failure was not observed")
    return {
        "rows": rows, "input_linf_distance": input_distance,
        "output_coordinate_distance": output_distance,
        "q_times_input_plus_one_rounding_slack": "7/4",
        "incremental_contraction_inference_invalid": True,
        "scope": "one actual coordinate of two state-dependent switched trajectories",
    }


def qualify(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    sources = {}
    for path in (Path(__file__).resolve(),
                 HERE.parent / "cell_graph_20261229/native_fixed_gain.py",
                 HERE.parent / "cell_graph_20261229/gain_bounds.py",
                 HERE.parent / "native_plasticity_20261229/native_projected_edit.py"):
        raw = path.read_bytes()
        sources[str(path.relative_to(HERE.parents[2]))] = {
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    (output / "SOURCE_MANIFEST.json").write_bytes(encode(sources))
    start = time.perf_counter_ns()
    cpu = time.process_time_ns()
    costs = {"reference_ns": 0, "native_composition_ns": 0,
             "independent_check_ns": 0, "trace_write_ns": 0}
    rows = []
    with NativeFixedGain() as gain, NativeProjectedEdit() as projection:
        for rule in ("history", "large_cancellation"):
            for delay in (0, 9):
                for schedule in ("synchronous", "round_robin"):
                    stage = time.perf_counter_ns()
                    reference = IntegerReference()
                    expected = generate(rule, delay, schedule, reference, reference)
                    costs["reference_ns"] += time.perf_counter_ns() - stage
                    stage = time.perf_counter_ns()
                    gain_before, edit_before = gain.native_calls, projection.native_calls
                    actual = generate(rule, delay, schedule, gain, projection)
                    costs["native_composition_ns"] += time.perf_counter_ns() - stage
                    stage = time.perf_counter_ns()
                    if actual != expected:
                        raise ArithmeticError("complete independent native/reference traces differ")
                    checked = check_trace(bound_for(delay, schedule),
                                          actual["initial_history"], actual["events"])
                    gain_calls = gain.native_calls - gain_before
                    edit_calls = projection.native_calls - edit_before
                    if gain_calls != checked["coordinate_updates"] or edit_calls != 420:
                        raise ArithmeticError("actual returned native call count differs")
                    if gain_calls != reference.gain_calls or edit_calls != reference.edit_calls:
                        raise ArithmeticError("independent operation counts differ")
                    modes = sorted(set(event[0] for event in actual["events"]))
                    if modes != [0, 1]:
                        raise ArithmeticError("this qualification did not exercise both modes")
                    costs["independent_check_ns"] += time.perf_counter_ns() - stage
                    stage = time.perf_counter_ns()
                    raw = encode(actual)
                    packed = gzip.compress(raw, mtime=0)
                    name = f"trace_{rule}_{delay}_{schedule}.json.gz"
                    (output / name).write_bytes(packed)
                    costs["trace_write_ns"] += time.perf_counter_ns() - stage
                    rows.append({
                        "rule": rule, "max_delay": delay, "schedule": schedule,
                        "gain_native_calls": gain_calls, "projection_native_calls": edit_calls,
                        "both_modes_observed": True, "full_trace_equal": True,
                        "trace": name, "trace_bytes": len(raw),
                        "trace_sha256": hashlib.sha256(raw).hexdigest(),
                        "packed_sha256": hashlib.sha256(packed).hexdigest(), "bound_check": checked,
                    })
        counterexample = discontinuity_counterexample(gain, projection)
        description = {"gain": gain.describe(), "projection": projection.describe()}
        totals = {"gain_native_calls": gain.native_calls,
                  "projection_native_calls": projection.native_calls}
    summary = {
        "schema": "hepta.native-projected-switching-qualification.v1",
        "status": "passed", "runs": len(rows),
        "graph_transitions": sum(row["bound_check"]["transitions"] for row in rows),
        **totals, "counterexample_included_in_call_totals": True,
        "counterexample_native_calls": {"gain": 2, "projection": 2},
        "common_amplitude_contraction": "3/4", "disturbance_bound": "9",
        "asymptotic_amplitude_radius": "36", "all_exact_finite_bounds_checked": True,
        "incremental_closed_loop_contraction_proved": False,
        "discontinuity_counterexample": counterexample,
        "results": rows, "native_consumers": description,
        "source_manifest": sources,
        "environment": {"python": sys.version, "system": platform.system(),
                        "machine": platform.machine(), "libc": list(platform.libc_ver())},
        "costs": {**costs, "observed_wall_ns": time.perf_counter_ns() - start,
                  "observed_process_cpu_ns": time.process_time_ns() - cpu,
                  "external_model_and_discovery_cost": None,
                  "full_research_cost_complete": False,
                  "stage_times_nested_in_total": True},
        "native_scope": "projected mode edit followed by fixed-gain coordinate arithmetic",
        "python_scope": "proposal, schedule, delay buffers, domain checks and FFI",
        "production_seven_role_network": False, "candidate_owner_adopted": False,
        "new_hia_proof_execution": False, "rsi_improvement_established": False,
    }
    (output / "RESULT.json").write_bytes(encode(summary))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.output)
    print(json.dumps({key: result[key] for key in (
        "status", "runs", "graph_transitions", "gain_native_calls",
        "projection_native_calls", "all_exact_finite_bounds_checked",
        "discontinuity_counterexample", "costs")}, sort_keys=True))
