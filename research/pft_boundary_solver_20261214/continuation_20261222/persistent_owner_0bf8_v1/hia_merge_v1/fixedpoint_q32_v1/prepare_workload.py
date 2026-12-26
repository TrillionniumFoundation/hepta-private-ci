"""Post-GO preparation only: independent Q32 reference and frozen HIA workloads.

This program never imports HIA, emits native code, or calls a native candidate.
Its numeric outputs are a reference workload, not native-execution evidence.
"""
import time

ENTRY_WALL = time.perf_counter()
ENTRY_CPU = time.process_time()

import argparse
from fractions import Fraction
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import sys
import traceback

for thread_key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[thread_key] = "1"

import numpy as np

Q = 1 << 32
S = 2643056798
INVALID = -(1 << 63)
SOURCE_FILES = ("merge_q32.hia", "prepare_workload.py", "PROTOCOL.json",
                "PROOF_ZH.md", "WORKFLOW_ZH.md")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximate": float(value)}


def exact(value):
    return Fraction.from_float(float(value))


def oracle(b, g0, g1):
    """Unbounded one-product oracle; does not use the HIA decomposition."""
    if any(type(x) is not int for x in (b, g0, g1)):
        raise TypeError("EXACT_INTEGER_ARGUMENTS_REQUIRED")
    if abs(b) > 2 * Q or abs(g0) > Q or abs(g1) > Q:
        return INVALID
    if abs(g0 + g1) > 5 * Q // 4 + 2:
        return INVALID
    product = S * (b + g0 + g1)
    delta = abs(product) // Q
    if product < 0:
        delta = -delta
    return b - delta


def boundary_inputs():
    return [
        (0, 0, 0),
        (2 * Q, Q, Q // 4 + 2),
        (-2 * Q, -Q, -Q // 4 - 2),
        (2 * Q, -Q, -Q // 4 - 2),
        (-2 * Q, Q, Q // 4 + 2),
        (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1),
        (2 * Q + 1, 0, 0), (-2 * Q - 1, 0, 0),
        (0, Q + 1, 0), (0, -Q - 1, 0),
        (0, 0, Q + 1), (0, 0, -Q - 1),
        (0, Q, Q // 4 + 3), (0, -Q, -Q // 4 - 3),
        ((1 << 63) - 1, 0, 0), (-(1 << 63), 0, 0),
        (0, (1 << 63) - 1, (1 << 63) - 1),
        (0, -(1 << 63), -(1 << 63)),
    ]


def load_inputs(source_dir, owner_dir, data_dir, freeze_path):
    freeze = json.loads(freeze_path.read_text())
    if freeze.get("schema") != "pft.q32.freeze.v1" or not re.fullmatch(
            r"[0-9a-f]{40}", freeze.get("git_commit", "")):
        raise ValueError("EXACT_GIT_FREEZE_REQUIRED")
    for name in SOURCE_FILES:
        if freeze.get("files", {}).get(name) != sha(source_dir / name):
            raise ValueError("FROZEN_SOURCE_MISMATCH:" + name)
    protocol = json.loads((source_dir / "PROTOCOL.json").read_text())
    for name, digest in protocol["scientific_inputs"].items():
        if sha(data_dir / name) != digest:
            raise ValueError("SCIENTIFIC_INPUT_MISMATCH:" + name)
    for name, digest in protocol["owner_sources"].items():
        if sha(owner_dir / name) != digest:
            raise ValueError("OWNER_SOURCE_MISMATCH:" + name)
    bound = json.loads((data_dir / "BOUND_PROTOCOL.json").read_text())
    if (bound["shape"] != [8, 12] or bound["steps"] != 24 or bound["owners"] != 2
            or bound["mu"] != 1 or bound["lipschitz_upper"] != 1.625
            or bound["step"] != float(protocol["f64_step"])
            or round(bound["step"] * Q) != S):
        raise ValueError("REGISTERED_FIXTURE_CHANGED")
    spec = importlib.util.spec_from_file_location("registered_owner_core", owner_dir / "owner_core.py")
    owner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(owner)
    arrays = []
    for name in ("DATA.npz", "shard_0.npz", "shard_1.npz"):
        with np.load(data_dir / name, allow_pickle=False) as saved:
            arrays.append({key: saved[key].copy() for key in owner.KEYS})
    data, shard0, shard1 = arrays
    owner.validate_data(data, True)
    for index, shard in enumerate((shard0, shard1)):
        owner.validate_data(shard, False)
        if any(not np.array_equal(shard[key], data[key][index::2]) for key in owner.KEYS):
            raise ValueError("SHARD_PARTITION_CHANGED")
    with np.load(data_dir / "TRAJECTORIES.npz", allow_pickle=False) as saved:
        reference = saved["persistent_0"].copy()
    if reference.shape != (25, 8, 12) or not np.isfinite(reference).all() or np.any(reference[0]):
        raise ValueError("SAVED_REFERENCE_INVALID")
    return freeze, protocol, bound, owner, data, (shard0, shard1), reference


def prepare(args, output, trace):
    source_dir = Path(__file__).resolve().parent
    owner_dir = Path(args.owner_dir).resolve()
    data_dir = Path(args.data_dir).resolve()
    freeze, protocol, bound, owner, data, shards, reference = load_inputs(
        source_dir, owner_dir, data_dir, Path(args.freeze).resolve())
    write_json(output / "FROZEN_INPUT.json", freeze)
    step = exact(bound["step"])
    scale = Fraction(1, Q)
    cases = []
    for arguments in boundary_inputs():
        cases.append({"function": "merge_q32", "arguments": list(arguments),
                      "expected": {"status": "returned", "values": [oracle(*arguments)]}})
    if len(cases) != protocol["workload"]["boundary_cases"]:
        raise ValueError("BOUNDARY_COUNT_CHANGED")
    bq = np.zeros((8, 12), dtype=np.int64)
    trajectory = [bq.copy()]
    q_gradients, f_gradients = [], []
    envelope = Fraction(0)
    maximum_error = Fraction(0)
    maximum_defect = Fraction(0)
    bigint_cpu = 0.0
    for iteration in range(24):
        state = bq.astype(np.float64) / Q
        gq = [owner.evaluate(state, shard)[1] for shard in shards]
        gf = [owner.evaluate(reference[iteration], shard)[1] for shard in shards]
        if any(not np.isfinite(g).all() for g in gq + gf):
            raise ValueError("NONFINITE_GRADIENT")
        q_gradients.append(np.stack(gq))
        f_gradients.append(np.stack(gf))
        next_q = np.empty_like(bq)
        round_defect = Fraction(0)
        baseline_defect = Fraction(0)
        gradient_difference = Fraction(0)
        actual_error = Fraction(0)
        case_start = len(cases)
        for j in range(96):
            b_int = int(bq.flat[j])
            arguments = (b_int, int(round(float(gq[0].flat[j]) * Q)),
                         int(round(float(gq[1].flat[j]) * Q)))
            tick = time.process_time()
            result = oracle(*arguments)
            bigint_cpu += time.process_time() - tick
            if result == INVALID or abs(result) > 2 * Q:
                raise ValueError("QUANTIZED_TRAJECTORY_GUARD_FAILED")
            next_q.flat[j] = result
            cases.append({"function": "merge_q32", "arguments": list(arguments),
                          "expected": {"status": "returned", "values": [result]}})
            b_exact = b_int * scale
            q_next_exact = result * scale
            hq = exact(gq[0].flat[j]) + exact(gq[1].flat[j])
            hf = exact(gf[0].flat[j]) + exact(gf[1].flat[j])
            f_now = exact(reference[iteration].flat[j])
            f_next = exact(reference[iteration + 1].flat[j])
            round_defect = max(round_defect, abs(q_next_exact - (b_exact - step * (b_exact + hq))))
            baseline_defect = max(baseline_defect, abs(f_next - (f_now - step * (f_now + hf))))
            gradient_difference = max(gradient_difference, abs(hq - hf))
            actual_error = max(actual_error, abs(q_next_exact - f_next))
        if round_defect > Fraction(5, Q):
            raise ValueError("SAME_INPUT_RATIONAL_DEFECT_BOUND_FAILED")
        envelope = (1 - step) * envelope + step * gradient_difference + round_defect + baseline_defect
        if actual_error > envelope:
            raise ValueError("EXACT_RATIONAL_ENVELOPE_FAILED")
        maximum_error = max(maximum_error, actual_error)
        maximum_defect = max(maximum_defect, round_defect)
        trace.append({"iteration": iteration, "case_start": case_start, "case_count": 96,
                      "same_input_defect": rational(round_defect),
                      "baseline_observed_defect": rational(baseline_defect),
                      "observed_gradient_difference": rational(gradient_difference),
                      "parameter_error": rational(actual_error), "envelope": rational(envelope)})
        bq = next_q
        trajectory.append(bq.copy())
    if len(cases) != protocol["workload"]["total_case_positions"]:
        raise ValueError("CASE_COUNT_CHANGED")
    final = bq.astype(np.float64) / Q
    final_loss, final_gradient = owner.evaluate(final, data)
    final_gradient = final_gradient + final
    baseline_loss, baseline_gradient = owner.evaluate(reference[-1], data)
    baseline_gradient = baseline_gradient + reference[-1]
    residual = float(np.linalg.norm(final_gradient))
    thresholds = protocol["frozen_gates"]
    gates = {
        "integer_trajectory_guards": True,
        "same_input_rational_defect": maximum_defect <= Fraction(5, Q),
        "rational_24_round_envelope": True,
        "parameter_difference": maximum_error <= Fraction(str(thresholds["maximum_parameter_difference_from_saved_f64"])),
        "final_f64_residual": np.isfinite(residual).item() and residual <= thresholds["final_f64_full_gradient_norm"],
    }
    batches = []
    for index, start in enumerate(range(0, len(cases), 512)):
        path = output / ("WORKLOAD_" + str(index) + ".json")
        payload = {"schema": "hepta.hia.agent.workload.v1", "cases": cases[start:start + 512],
                   "warmup_iterations": 0, "repetitions": 1}
        write_json(path, payload)
        batches.append({"path": path.name, "case_start": start, "case_count": len(payload["cases"]),
                        "sha256": sha(path)})
    if [x["case_count"] for x in batches] != protocol["workload"]["native_context_batches"]:
        raise ValueError("CONTEXT_BATCHES_CHANGED")
    write_json(output / "TRACE.json", trace)
    np.savez(output / "REFERENCE_ARRAYS.npz", q32_parameters=np.stack(trajectory),
             q32_state_gradients=np.stack(q_gradients), saved_f64_state_gradients=np.stack(f_gradients),
             saved_f64_reference=reference)
    write_json(output / "OBJECTIVE.json", {"schema": "hepta.hia.agent.objective.v1", "allow_unchanged": True,
               "metric": "artifact_bytes", "min_improvement_ratio": 0,
               "required_claims": ["core_admission", "encoding_check"]})
    write_json(output / "COST_POLICY.json", {"schema": "hepta.hia.agent.cost-policy.v1", "expected_invocations": "0",
               "external_costs": {"discovery_wall_ns": None, "model_tokens": None, "model_wall_ns": None},
               "external_costs_complete": False})
    return {"schema": "pft.hia-q32.reference-preparation.v1", "reference_completed": True,
            "native_status": "not_emitted_not_executed", "native_qualification_passed": False,
            "git_freeze": freeze["git_commit"], "workloads": batches, "gates": gates,
            "reference_gates_passed": all(gates.values()), "total_case_positions": len(cases),
            "unique_argument_tuples": len({tuple(x["arguments"]) for x in cases}),
            "maximum_parameter_difference": rational(maximum_error),
            "maximum_same_input_defect": rational(maximum_defect), "final_envelope": rational(envelope),
            "final_f64_gradient_norm": residual,
            "saved_baseline_recomputed_gradient_norm": float(np.linalg.norm(baseline_gradient)),
            "final_objective_f64": float(final_loss + np.sum(final * final) / 2),
            "saved_baseline_recomputed_objective_f64": float(baseline_loss + np.sum(reference[-1] ** 2) / 2),
            "stationarity_gap_diagnostic": residual * residual / 2,
            "bigint_reference_merge_cpu_seconds": bigint_cpu,
            "cost_note": "Bigint timing contains Python timer/call overhead. All preparation and HIA service costs remain separately required; no native speedup claim.",
            "python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform()}


def main():
    here = Path(__file__).resolve().parent
    owner = here.parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--owner-dir", default=str(owner))
    parser.add_argument("--data-dir", default=str(owner / "colab_v1/owner_run_v1"))
    args = parser.parse_args()
    output = Path(args.out).resolve()
    output.mkdir(parents=True, exist_ok=False)
    trace = []
    try:
        result = prepare(args, output, trace)
        result["preparation_wall_seconds_before_report"] = time.perf_counter() - ENTRY_WALL
        result["preparation_cpu_seconds_before_report"] = time.process_time() - ENTRY_CPU
        result["preparation_time_scope"] = "First Python timestamp through result construction, including imports; excludes interpreter startup and final report/manifest writes. Launcher total is separately required."
        write_json(output / "REFERENCE_RESULT.json", result)
        manifest = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
                    for p in sorted(output.iterdir()) if p.is_file()}
        write_json(output / "MANIFEST.json", manifest)
        print(json.dumps({"reference_gates_passed": result["reference_gates_passed"],
                          "native_status": result["native_status"], "out": str(output)}, sort_keys=True))
        if not result["reference_gates_passed"]:
            raise SystemExit(2)
    except Exception as error:
        write_json(output / "PREPARATION_FAILURE.json", {"error": str(error), "type": type(error).__name__,
                   "traceback": traceback.format_exc(), "completed_rounds": len(trace),
                   "wall_seconds": time.perf_counter() - ENTRY_WALL,
                   "cpu_seconds": time.process_time() - ENTRY_CPU, "native_status": "not_executed"})
        write_json(output / "TRACE_PARTIAL.json", trace)
        raise


if __name__ == "__main__":
    main()
