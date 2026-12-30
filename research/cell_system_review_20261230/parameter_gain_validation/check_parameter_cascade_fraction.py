#!/usr/bin/env python3
"""Exact parameter-column checks for abstract, supplied rational envelopes.

The closed-form P5--P10 path and the primitive augmented recurrence below
share only the supplied envelope constants. Neither reads model source,
weights, native artifacts, a previous flow test, or expected model outputs.
Every output directory is create-only, including failed runs.
"""

import argparse
import datetime
from fractions import Fraction as F
import hashlib
import json
from math import isqrt
from pathlib import Path
import resource
import sys
import time
import traceback


CHANNELS = ("drive", "time", "gate", "out_matrix", "out_bias")


def rational(value):
    if not isinstance(value, str):
        raise ValueError("non-integer quantities must be rational strings")
    result = F(value)
    if str(result) != value:
        raise ValueError(f"noncanonical rational: {value}")
    return result


def encode(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode(item) for item in value]
    if isinstance(value, float):
        raise TypeError("binary floating-point is not part of this record")
    return value


def write_json_new(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(encode(value), handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def ceil_sqrt_fraction(value):
    root = isqrt(value.numerator // value.denominator)
    return root + (root * root * value.denominator < value.numerator)


def envelope(raw):
    width = raw["m"]
    if type(width) is not int or width <= 0:
        raise ValueError("m must be a positive integer")
    keys = ("epsilon", "dt_min", "dt_max", "rho", "A_drive", "A_time",
            "A_gate", "A_out", "bias_absolute_bound")
    values = {key: rational(raw[key]) for key in keys}
    if not (values["epsilon"] > 0 and values["rho"] > 0
            and 0 < values["dt_min"] <= values["dt_max"]):
        raise ValueError("invalid positive fixed configuration")
    if any(values[key] < 0 for key in keys[4:]):
        raise ValueError("negative parameter-domain bound")
    # P12, using only integer squares and exact rational arithmetic.
    n_bound = F(ceil_sqrt_fraction(F(width) / values["epsilon"]))
    b_bound = F(ceil_sqrt_fraction(F(width)) + 1)
    values.update({
        "m": width,
        "N": n_bound,
        "B": b_bound,
        "q": 1 / (1 + values["dt_min"] / 2),
        "Ld": F(3, 2) * min(values["dt_max"] / 2, F(1)),
        "Lt": (values["dt_max"] - values["dt_min"]) / 4,
    })
    if n_bound * n_bound * values["epsilon"] < width:
        raise ValueError("invalid exact RMS derivative envelope")
    if (b_bound - 1) ** 2 < width:
        raise ValueError("invalid exact normalized-input envelope")
    return values


def product(values):
    result = F(1)
    for value in values:
        result *= value
    return result


def published_formula(layers):
    """P3--P10, expressed through their named eliminated coefficients."""
    local = []
    for p in layers:
        k_gain = p["N"] * (p["Ld"] * p["A_drive"] + p["Lt"] * p["A_time"])
        u_gain = p["B"] * (p["Ld"] + p["Lt"])
        g_gain = p["A_gate"] * p["N"] / 4
        v_gain = p["B"] / 4
        r_gain = 1 + p["rho"] * p["A_out"] * (6 * k_gain + F(15, 4) * g_gain)
        s_gain = 6 * p["rho"] * p["A_out"] * p["q"]
        j_gain = p["rho"] * (p["A_out"] * (6 * u_gain + F(15, 4) * v_gain) + F(19, 4))
        parts = {
            "drive": 6 * p["rho"] * p["A_out"] * p["B"] * p["Ld"],
            "time": 6 * p["rho"] * p["A_out"] * p["B"] * p["Lt"],
            "gate": F(15, 4) * p["rho"] * p["A_out"] * v_gain,
            "out_matrix": F(15, 4) * p["rho"],
            "out_bias": p["rho"],
        }
        local.append({"K": k_gain, "U": u_gain, "G": g_gain, "V": v_gain,
                      "R": r_gain, "S": s_gain, "J": j_gain, "J_parts": parts})
    activation_parameters = [F(0)]
    state_parameters = []
    for p in local:
        state_parameters.append(p["U"] + p["K"] * activation_parameters[-1])
        activation_parameters.append(p["R"] * activation_parameters[-1] + p["J"])
    size = len(layers)
    # T is needed solely for the P10 weights, not a repeated flow/T test suite.
    matrix = [[F(0) for _ in layers] for _ in layers]
    for i in range(size):
        matrix[i][i] = layers[i]["q"]
        for j in range(i):
            matrix[i][j] = local[i]["K"] * local[j]["S"] * product(
                local[k]["R"] for k in range(j + 1, i)
            )
    rate = (1 + max(p["q"] for p in layers)) / 2
    weights = []
    for i in range(size):
        preceding = sum((matrix[i][j] * weights[j] for j in range(i)), F(0))
        weights.append(1 + preceding / (rate - layers[i]["q"]))
    gamma = max(sum((a * b for a, b in zip(row, weights)), F(0)) / weights[i]
                for i, row in enumerate(matrix))
    alpha = max(a / v for a, v in zip(state_parameters, weights))
    return {"local": local, "D": activation_parameters, "A_par": state_parameters,
            "T_for_P10_weights": matrix, "r": rate, "v": weights, "gamma": gamma,
            "alpha": alpha, "C": max(weights) / min(weights)}


def basis(size, index):
    return [F(int(i == index)) for i in range(size)]


def scale(coefficient, vector):
    return [coefficient * entry for entry in vector]


def add(*vectors):
    if any(len(vector) != len(vectors[0]) for vector in vectors):
        raise ValueError("augmented basis length mismatch")
    return [sum(entries, F(0)) for entries in zip(*vectors)]


def primitive_layer(p, activation, old_state, parameter, channels):
    """Expand local primitive error bounds; do not use K/U/R/S/J/D/T/A."""
    normalized = scale(p["N"], activation)
    drive = add(scale(p["A_drive"], normalized),
                scale(p["B"] if "drive" in channels else F(0), parameter))
    time_pre = add(scale(p["A_time"], normalized),
                   scale(p["B"] if "time" in channels else F(0), parameter))
    state = add(scale(p["q"], old_state), scale(p["Ld"], drive), scale(p["Lt"], time_pre))
    gate = scale(F(1, 4), add(scale(p["A_gate"], normalized),
                             scale(p["B"] if "gate" in channels else F(0), parameter)))
    gated_output = add(scale(F(6), state), scale(F(15, 4), gate))
    dense_output = add(scale(p["A_out"], gated_output),
                       scale(F(15, 4) if "out_matrix" in channels else F(0), parameter),
                       scale(F(1) if "out_bias" in channels else F(0), parameter))
    next_activation = add(activation, scale(p["rho"], dense_output))
    return {"activation_before": activation, "normalized_input": normalized,
            "drive": drive, "time_pre": time_pre, "state_after": state, "gate": gate,
            "gated_output": gated_output, "dense_output": dense_output,
            "activation_after": next_activation}


def expanded_recurrence(layers, channels):
    size = len(layers) + 1
    activation = [F(0)] * size
    parameter = basis(size, size - 1)
    traces = []
    for i, p in enumerate(layers):
        trace = primitive_layer(p, activation, basis(size, i), parameter, channels)
        traces.append(trace)
        activation = trace["activation_after"]
    return traces


def weighted_max(vector, weights):
    return max(entry / weight for entry, weight in zip(vector, weights))


def dot(left, right):
    if len(left) != len(right):
        raise ValueError("dot product shape mismatch")
    return sum((a * b for a, b in zip(left, right)), F(0))


def check_profile(raw):
    size = raw["layer_count"]
    if type(size) is not int or size not in (1, 2, 3, 4) or len(raw["layers"]) != size:
        raise ValueError("expected one to four complete layers")
    layers = [envelope(row) for row in raw["layers"]]
    if len({p["m"] for p in layers}) != 1:
        raise ValueError("residual width must stay fixed inside a profile")
    formula = published_formula(layers)
    traces = expanded_recurrence(layers, CHANNELS)
    matrix = [trace["state_after"] for trace in traces]
    observed_parameter = [row[-1] for row in matrix]
    checks = []

    def equal(name, observed, expected):
        checks.append({"name": name, "passed": observed == expected,
                       "observed": observed, "expected": expected})

    def truth(name, predicate):
        checks.append({"name": name, "passed": bool(predicate)})

    for i, p in enumerate(layers):
        # A separate three-coordinate local basis isolates J from accumulated D.
        local_trace = primitive_layer(p, basis(3, 0), basis(3, 1), basis(3, 2), CHANNELS)
        equal(f"P5_P6_layer_{i + 1}_J", local_trace["activation_after"][2], formula["local"][i]["J"])
        equal(f"P6_layer_{i + 1}_five_J_parts", sum(formula["local"][i]["J_parts"].values(), F(0)), formula["local"][i]["J"])
        equal(f"P7_layer_{i + 1}_D_after", traces[i]["activation_after"][-1], formula["D"][i + 1])
        equal(f"P8_P9_layer_{i + 1}_A_par", observed_parameter[i], formula["A_par"][i])
    attributions = {}
    for channel in CHANNELS:
        channel_traces = expanded_recurrence(layers, (channel,))
        attributions[channel] = [trace["state_after"][-1] for trace in channel_traces]
    equal("five_parameter_channels_sum", add(*attributions.values()), observed_parameter)
    weights = formula["v"]
    observed_alpha = weighted_max(observed_parameter, weights)
    equal("P10_weighted_parameter_column_alpha", observed_alpha, formula["alpha"])
    truth("P10_nonnegative_augmented_coefficients", all(x >= 0 for row in matrix for x in row))
    truth("P10_weighted_state_rows_bounded", all(dot(row[:-1], weights) <= formula["gamma"] * weights[i]
                                              for i, row in enumerate(matrix)))
    truth("P10_positive_weights_and_strict_rate", min(weights) > 0 and 0 <= formula["gamma"] < formula["r"] < 1)
    probe_results = []
    for probe in raw["probes"]:
        errors = [rational(value) for value in probe["old_errors"]]
        parameter_error = rational(probe["parameter_error"])
        if len(errors) != size or min(errors) < 0 or parameter_error <= 0:
            raise ValueError("each probe needs nonnegative old errors and a positive parameter input")
        next_errors = [dot(row, errors + [parameter_error]) for row in matrix]
        before = weighted_max(errors, weights)
        after = weighted_max(next_errors, weights)
        limit = formula["gamma"] * before + formula["alpha"] * parameter_error
        truth(f"P10_probe_{probe['name']}", after <= limit)
        if probe["name"] == "pure_parameter_unit":
            equal("P10_pure_parameter_input_attains_comparison_alpha", after, formula["alpha"])
        probe_results.append({"input": probe, "next_errors": next_errors, "E_before": before,
                              "E_after": after, "P10_rhs": limit, "slack": limit - after})
    omission_controls = {}
    for channel in ("gate", "out_matrix", "out_bias"):
        accumulated = F(0)
        mutant = []
        for p in formula["local"]:
            mutant.append(p["U"] + p["K"] * accumulated)
            accumulated = p["R"] * accumulated + p["J"] - p["J_parts"][channel]
        gap = [actual - wrong for actual, wrong in zip(observed_parameter, mutant)]
        equal(f"omission_control_{channel}_gap", gap, attributions[channel])
        omission_controls[channel] = {"intentionally_wrong_A_par": mutant, "gap": gap,
                                      "detected": any(value > 0 for value in gap),
                                      "wrong_alpha": weighted_max(mutant, weights)}
    local_only = [p["U"] for p in formula["local"]]
    local_gap = [actual - wrong for actual, wrong in zip(observed_parameter, local_only)]
    omission_controls["lower_layer_parameter_transport"] = {
        "intentionally_wrong_A_par": local_only, "gap": local_gap,
        "detected": any(value > 0 for value in local_gap),
        "wrong_alpha": weighted_max(local_only, weights),
    }
    # Count distinct lower-layer parameter injections reaching the last state.
    reaching = {}
    for channel in ("gate", "out_matrix", "out_bias"):
        reaching[channel] = [i + 1 for i in range(size - 1)
                             if formula["local"][-1]["K"] * formula["local"][i]["J_parts"][channel]
                             * product(formula["local"][j]["R"] for j in range(i + 1, size - 1)) > 0]
    return {"profile_id": raw["id"], "layer_count": size, "passed": all(c["passed"] for c in checks),
            "envelopes": layers, "published_formula": formula,
            "augmented_basis": [f"old_e_{i + 1}" for i in range(size)] + ["uniform_parameter_error"],
            "expanded_primitive_trace": traces, "parameter_channel_columns": attributions,
            "observed_alpha": observed_alpha,
            "alpha_argmax_layers": [i + 1 for i, value in enumerate(observed_parameter) if value / weights[i] == observed_alpha],
            "probes": probe_results, "omission_controls": omission_controls,
            "distinct_injection_layers_reaching_last_state": reaching, "checks": checks}


def reject_float(value):
    raise ValueError(f"JSON binary floating-point literal is forbidden: {value}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    # Never reuse, erase, or overwrite a previous successful or failed run.
    args.output_dir.mkdir(parents=True, exist_ok=False)
    wall_start = time.perf_counter_ns()
    cpu_start = time.process_time_ns()
    utc_start = datetime.datetime.now(datetime.timezone.utc).isoformat()
    script_bytes = Path(__file__).read_bytes()
    (args.output_dir / "SCRIPT_AT_RUN.py").write_bytes(script_bytes)
    results = []
    failure = None
    coverage = {}
    input_bytes = b""
    try:
        input_bytes = args.inputs.read_bytes()
        (args.output_dir / "INPUTS.json").write_bytes(input_bytes)
        inputs = json.loads(input_bytes, parse_float=reject_float, parse_constant=reject_float)
        profiles = inputs["profiles"]
        if len(profiles) != 64 or len({p["id"] for p in profiles}) != 64:
            raise ValueError("expected the 64 distinct, explicitly saved input profiles")
        with (args.output_dir / "RESULTS.jsonl").open("x", encoding="utf-8") as journal:
            for profile in profiles:
                result = check_profile(profile)
                results.append(result)
                journal.write(json.dumps(encode(result), ensure_ascii=False, separators=(",", ":")) + "\n")
                journal.flush()
        coverage = {
            "profiles_by_depth": {str(depth): sum(r["layer_count"] == depth for r in results) for depth in range(1, 5)},
            "omission_detected_profiles": {name: sum(r["omission_controls"][name]["detected"] for r in results)
                                          for name in ("gate", "out_matrix", "out_bias", "lower_layer_parameter_transport")},
            "multiple_lower_injection_profiles": {name: sum(len(r["distinct_injection_layers_reaching_last_state"][name]) >= 2 for r in results)
                                                  for name in ("gate", "out_matrix", "out_bias")},
        }
        if set(coverage["profiles_by_depth"].values()) != {16}:
            raise ValueError("the declared one-to-four-layer coverage is incomplete")
        if min(coverage["multiple_lower_injection_profiles"].values()) == 0:
            raise ValueError("missing multiple nonzero lower-layer gate/out injection paths")
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        write_json_new(args.output_dir / "FAILURE.json", failure)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    wall_elapsed = time.perf_counter_ns() - wall_start
    cpu_elapsed = time.process_time_ns() - cpu_start
    failed_checks = [{"profile_id": r["profile_id"], "check": c}
                     for r in results for c in r["checks"] if not c["passed"]]
    passed = failure is None and not failed_checks and len(results) == 64
    summary = {
        "schema": "hepta.parameter-cascade.fraction-result.v1", "status": "passed" if passed else "failed",
        "script_sha256": digest(script_bytes), "inputs_sha256": digest(input_bytes),
        "profiles_completed": len(results), "profiles_passed": sum(r["passed"] for r in results),
        "layer_parameter_columns_checked": sum(r["layer_count"] for r in results),
        "weighted_alpha_profiles_checked": len(results), "parameter_active_probes": sum(len(r["probes"]) for r in results),
        "scalar_or_vector_assertions": sum(len(r["checks"]) for r in results),
        "failed_checks": failed_checks, "exception": failure, "coverage": coverage,
        "cost": {"host_utc_start": utc_start, "host_utc_end": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                 "measured_region": "after fresh output-directory creation through all profile calculations and JSONL writes; excludes final SUMMARY write and process startup/exit",
                 "wall_nanoseconds": wall_elapsed, "wall_seconds_exact": str(F(wall_elapsed, 10**9)),
                 "process_cpu_nanoseconds": cpu_elapsed, "process_cpu_seconds_exact": str(F(cpu_elapsed, 10**9)),
                 "max_rss_raw": usage.ru_maxrss, "max_rss_unit": "KiB" if sys.platform.startswith("linux") else "platform native",
                 "python_version": sys.version, "platform": sys.platform},
        "execution_counts": {"model_forward_calls": 0, "checkpoint_reads": 0,
                             "native_model_or_hia_executions": 0, "training_invocations": 0,
                             "optimizer_steps": 0, "gpu_operations": 0, "old_flow_or_T_test_runs": 0},
        "scope": "Exact algebra on 64 declared rational comparison profiles. Not a proof over all model configurations, checkpoint gain measurement, learned update bound, or adoption result.",
    }
    write_json_new(args.output_dir / "SUMMARY.json", summary)
    print(json.dumps({"status": summary["status"], "profiles": len(results),
                      "failed_checks": len(failed_checks), "wall_nanoseconds": wall_elapsed,
                      "script_sha256": summary["script_sha256"]}, separators=(",", ":")))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
