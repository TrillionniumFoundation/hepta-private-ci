"""Scalar IEEE-754 reconstruction of saved paths; no producer or Torch imports."""
import math
import struct

import numpy as np

from audit_io import sha


def array_sha(value):
    return sha(np.ascontiguousarray(value).tobytes(order="C"))


def state_array(value):
    if value.shape != (8, 1, 768) or value.dtype != np.dtype("float32") or not np.isfinite(value).all():
        raise ValueError("Finite original float32 batch8 state required")
    return value


def rounded(value):
    return struct.unpack("<f", struct.pack("<f", value))[0]


def euler(state, velocity, step):
    values = (rounded(float(x) + rounded(step * float(v)))
              for x, v in zip(state.flat, velocity.flat, strict=True))
    return np.fromiter(values, dtype=np.float32, count=6144).reshape(8, 1, 768)


def heun(state, first, second, step):
    values = (rounded(float(x) + rounded(rounded(step * rounded(float(a) + float(b))) * .5))
              for x, a, b in zip(state.flat, first.flat, second.flat, strict=True))
    return np.fromiter(values, dtype=np.float32, count=6144).reshape(8, 1, 768)


def audit_paths(data, record):
    cases, arrays = data["result"]["cases"], data["trajectories"]
    trace = data["ledger"]["image_flow"]["trace"]
    prefix = data["prefix"]
    old_trace = prefix["results/EXECUTED_LEDGER.json"]["image_flow"]["trace"]
    trace_fields = prefix["sources/PROTOCOL.json"]["trace_fields"]
    keys = [f"seed{seed}_{posterior}_{context}_steps25"
            for seed in (1011101, 1011102, 1011103)
            for posterior in ("mean", "sampled")
            for context in ("matched", "cyclic_shift_1")]
    methods = (("uniform8_euler", "euler", 8), ("uniform4_heun", "heun", 4))
    expected = [(key, name, method, steps) for key in keys for name, method, steps in methods]
    if ([(c["key"], c["method"], c["integrator"], c["steps"]) for c in cases] != expected
            or [c["key"] for c in prefix["results/RESULT.json"]["cases"]] != keys
            or len(trace) != 384):
        raise ValueError("All ordered registered cohorts, methods and trace calls required")
    used, first_fields, timelines = set(), {}, []
    fields_total, states_total, predictor_total, endpoints = 0, 0, 0, 0
    for path_index, case in enumerate(cases):
        key, name, method, steps = expected[path_index]
        label = key + "__" + name
        seed, posterior = key.split("_")[:2]
        context = data["inputs"][seed + "__" + posterior + "__context"]
        if "_matched_" not in key:
            context = context[(np.arange(8) + 1) % 8]
        state = state_array(data["noises"][seed + "__flow_noise"].copy())
        receipt = case["execution"]
        grid = [j / steps for j in range(steps + 1)]
        clock_hash = sha(b"".join(struct.pack("<f", u) for u in grid))
        header = {"method": method, "steps": steps, "allowance_batch_nfe": 16,
                  "grid": grid, "grid_sha256": clock_hash, "complete": True,
                  "context_sha256": array_sha(context), "initial_noise_sha256": array_sha(state),
                  "entered_batch_nfe": 16, "completed_batch_nfe": 16, "new_linear_mac": 8782872576,
                  "original_context_noise_preserved": True, "terminal_model_time": 1.0,
                  "endpoint_field_calls": 0 if method == "euler" else 2}
        record.check("path", label, case["status"] == "complete" and case["nfe_cap"] == 16
                     and all(receipt[k] == v for k, v in header.items()))
        if len(receipt["fields"]) != 8 or len(receipt["accepted_steps"]) != steps:
            raise ValueError("Every field and accepted step receipt is required")

        def field(index, at_state, model_time):
            nonlocal fields_total, endpoints
            saved = receipt["fields"][index]
            name = label + "__field" + str(index) + "_velocity"
            used.add(name)
            velocity = state_array(arrays[name])
            offset = 16 * path_index + 2 * index
            expected_field = {"index": index, "u": model_time,
                              "input_sha256": array_sha(at_state), "trace_offset": offset,
                              "complete": True, "entered_batch_nfe": 2,
                              "completed_batch_nfe": 2, "linear_mac": 1097859072,
                              "velocity_sha256": array_sha(velocity)}
            record.check("field", name, all(saved[k] == v for k, v in expected_field.items()))
            for branch, condition in enumerate(("conditional", "unconditional_context_none")):
                expected_event = {"call": offset + branch + 1, "context": condition,
                                  "raw_shape": [8, 1, 768], "raw_sha256": array_sha(at_state),
                                  "time": [model_time] * 8, "class_labels": [0] * 8,
                                  "context_sha256": array_sha(context) if branch == 0 else None}
                record.check("trace", name + "/" + condition, trace[offset + branch] == expected_event)
            fields_total += 1
            endpoints += 2 if model_time == 1.0 else 0
            return velocity

        for j, row in enumerate(receipt["accepted_steps"]):
            factor = 1 if method == "euler" else 2
            first = field(factor * j, state, grid[j])
            predictor = euler(state, first, 1.0 / steps)
            expected_state = predictor
            if method == "heun":
                second = field(2 * j + 1, predictor, grid[j + 1])
                expected_state = heun(state, first, second, 1.0 / steps)
                record.check("predictor", label + "/" + str(j),
                             row["predictor_sha256"] == array_sha(predictor))
                rms = math.sqrt(math.fsum((float(x) - float(y)) ** 2 for x, y in
                                         zip(expected_state.flat, predictor.flat, strict=True)) / 6144)
                record.compare("embedded_rms", label + "/" + str(j), row["embedded_rms_unscaled"], rms)
                predictor_total += 1
            saved_key = label + "__step" + str(j) + "_accepted"
            used.add(saved_key)
            saved = state_array(arrays[saved_key])
            expected_step = {"step": j, "u": grid[j], "u_next": grid[j + 1],
                             "input_sha256": array_sha(state), "complete": True,
                             "entered_batch_nfe": 2 * factor,
                             "accepted_sha256": array_sha(expected_state),
                             "source_float_operations_byte_equal": True}
            record.check("accepted_state", saved_key,
                         saved.tobytes() == expected_state.tobytes()
                         and all(row[k] == v for k, v in expected_step.items()))
            state = expected_state
            states_total += 1
        output = data["outputs"][label + "__generated_standardized"]
        record.check("endpoint", label, output.shape == (8, 768)
                     and output.dtype == np.dtype("float32") and np.isfinite(output).all()
                     and output.tobytes() == state[:, 0, :].tobytes()
                     and receipt["terminal_sha256"] == array_sha(output))
        start = 16 * path_index
        old_start = 50 * (path_index // 2)
        record.check("initial_trace", label, case["initial_trace_matches_old_prefix"] is True
                     and all(trace[start + i][field] == old_trace[old_start + i][field]
                             for i in range(2) for field in trace_fields))
        first = arrays[label + "__field0_velocity"]
        if key in first_fields:
            record.check("first_field_pair", key, first.tobytes() == first_fields[key])
        else:
            first_fields[key] = first.tobytes()
        valid_times = True
        for unit, rows in (("field", receipt["fields"]), ("step", receipt["accepted_steps"]),
                           ("path", [receipt])):
            for row in rows:
                for kind in ("wall", "cpu"):
                    value = row["instrumented_" + unit + "_" + kind + "_seconds"]
                    valid_times &= isinstance(value, (int, float)) and math.isfinite(value) and value >= 0
        for kind in ("wall", "cpu"):
            path_time = receipt["instrumented_path_" + kind + "_seconds"]
            step_time = math.fsum(row["instrumented_step_" + kind + "_seconds"]
                                 for row in receipt["accepted_steps"])
            valid_times &= step_time <= path_time + 1e-9
            for j, row in enumerate(receipt["accepted_steps"]):
                selected = receipt["fields"][factor * j:factor * (j + 1)]
                elapsed = math.fsum(r["instrumented_field_" + kind + "_seconds"] for r in selected)
                valid_times &= elapsed <= row["instrumented_step_" + kind + "_seconds"] + 1e-9
        record.check("timing", label, valid_times)
        timelines.append({"key": key, "method": name, "batch_nfe": 16,
                          "instrumented_wall_seconds": receipt["instrumented_path_wall_seconds"],
                          "instrumented_cpu_seconds": receipt["instrumented_path_cpu_seconds"]})
    record.check("trajectory_coverage", "all_registered_arrays",
                 used == set(arrays) and len(arrays) == 336
                 and (fields_total, states_total, predictor_total, endpoints) == (192, 144, 48, 24))
    return {"saved_fields_read": fields_total, "accepted_states_reconstructed": states_total,
            "predictors_reconstructed": predictor_total, "endpoint_arrays_checked": 24,
            "trace_events_checked": 384, "endpoint_real_model_calls": endpoints,
            "instrumented_path_timings": timelines}
