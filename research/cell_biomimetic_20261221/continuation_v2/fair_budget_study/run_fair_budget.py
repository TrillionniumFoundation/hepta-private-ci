"""Frozen CPU/NumPy reference: persistent cue memory and a cost frontier.

No native calls, gate learning, online kernel updates, or test-set selection.
Run only after checking SOURCE_FREEZE.json and passing its digest explicitly.
"""

import os

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
TARGETS = ["exact_lowpass", "exact_oscillator", "delay_2_units",
           "first_cue_since_reset", "latest_cue_since_reset"]
COUNTERS = ["state_numeric_writes", "state_numeric_reads", "state_mul",
            "state_add", "input_casts", "input_divisions", "gate_field_reads",
            "mask_boolean_ops", "flag_reads", "flag_writes", "cursor_additions",
            "cursor_modulos", "cursor_writes", "feature_gather_reads",
            "feature_casts", "feature_divisions", "evidence_snapshot_copies",
            "memory_payload_copies", "memory_payload_zeroes", "scratch_copies",
            "memory_reset_events", "memory_write_events", "memory_first_writes"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def write_csv(path, rows):
    if not rows:
        raise ValueError("Empty table")
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def verify_freeze(expected):
    raw = (HERE / "SOURCE_FREEZE.json").read_bytes()
    if sha(raw) != expected:
        raise RuntimeError("Explicit source freeze SHA does not match")
    freeze = json.loads(raw)
    for name, digest in freeze["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise RuntimeError("Unsafe frozen path")
        if sha((HERE / name).read_bytes()) != digest:
            raise RuntimeError("Frozen source changed: " + name)
    return freeze


def make_gates(rng, family, count, events):
    """All gates are observable input fields, independent of input payloads."""
    write = np.zeros((count, events), dtype=bool)
    reset = np.zeros_like(write)
    write[:, 0] = True
    if family == "single":
        pass
    elif family == "repeated_seen":
        write = rng.random((count, events)) < 0.35
        reset = rng.random((count, events)) < 0.15
    elif family == "burst_unseen":
        phase = rng.integers(0, 17, size=(count, 1))
        rphase = rng.integers(0, 29, size=(count, 1))
        index = np.arange(events)[None, :]
        write = ((index + phase) % 17) < 3
        reset = ((index + rphase) % 29) == 11
    elif family == "sparse_reset_unseen":
        phase = rng.integers(0, 23, size=(count, 1))
        rphase = rng.integers(0, 19, size=(count, 1))
        index = np.arange(events)[None, :]
        write = ((index + phase) % 23) == 0
        reset = ((index + rphase) % 19) == 0
    else:
        raise ValueError(family)
    write[:, 0], reset[:, 0] = True, False
    return write, reset


def dataset(cfg, seed):
    n, nt, e, et = (cfg["train_examples"], cfg["test_examples"],
                    cfg["train_events"], max(cfg["test_events"]))
    rng = np.random.default_rng(np.random.SeedSequence([seed, 0]))
    train = rng.integers(-2048, 2049, size=(n, e), dtype=np.int16)
    rng = np.random.default_rng(np.random.SeedSequence([seed, 1]))
    test = rng.integers(-2048, 2049, size=(nt, et), dtype=np.int16)
    rng = np.random.default_rng(np.random.SeedSequence([seed, 2]))
    tw, tr = make_gates(rng, "repeated_seen", n, e)
    tw[::2], tr[::2] = False, False
    tw[::2, 0] = True
    gates = {}
    for i, family in enumerate(cfg["test_families"]):
        rng = np.random.default_rng(np.random.SeedSequence([seed, 10 + i]))
        gates[family] = make_gates(rng, family, nt, et)
    return train, tw, tr, test, gates


def exact_targets(codes, writes, resets, events, cfg):
    """Direct input convolution + event-index selection, not feature recursion."""
    u = codes[:, :events].astype(np.float64) / cfg["input_scale"]
    lag = events - 1 - np.arange(events)
    weights = []
    for omega in (0.0, 1.0):
        z = complex(-0.5, omega)
        weights.append((0.5 * np.expm1(z * cfg["event_dt"]) / z
                        * np.exp(z * cfg["event_dt"] * lag)).real)
    y = np.zeros((len(codes), 5))
    y[:, :2] = u @ np.stack(weights).T
    y[:, 2] = u[:, events - 5]
    valid = np.zeros(len(codes), dtype=bool)
    for row in range(len(codes)):
        reset_indices = np.flatnonzero(resets[row, :events])
        begin = int(reset_indices[-1]) if len(reset_indices) else 0
        write_indices = np.flatnonzero(writes[row, begin:events]) + begin
        if len(write_indices):
            y[row, 3] = u[row, write_indices[0]]
            y[row, 4] = u[row, write_indices[-1]]
            valid[row] = True
    variance = 2048 * 2049 / (3 * cfg["input_scale"] ** 2)
    denom = variance * np.array([np.dot(weights[0], weights[0]),
                                np.dot(weights[1], weights[1]), 1,
                                valid.mean(), valid.mean()])
    if np.any(denom <= 0):
        raise RuntimeError("Undefined frozen normalization")
    return y, denom, valid


def specifications(cfg):
    result = {}
    for original in cfg["candidates"]:
        model = dict(original)
        k, kind = model["fast_slots"], model["kind"]
        model["width"] = k + (2 if model["memory"] else 0) + int(model["initial"])
        if kind in ("rot", "rot_gate"):
            lam = np.array(cfg["lambda"][:k // 2])
            omega = np.array(cfg["omega"][:k // 2])
            a, b = 1 + cfg["event_dt"] * lam, cfg["event_dt"] * omega
            den = a * a + b * b
            model["mu"], model["nu"] = a / den, b / den
            model["gx"] = cfg["event_dt"] * model["mu"] / 2
            model["gy"] = cfg["event_dt"] * model["nu"] / 2
            payload = 8 * k
        elif kind == "diag":
            model["q"] = 1 / (1 + cfg["event_dt"] * np.array(cfg["diag_lambda"][:k]))
            model["g"] = cfg["event_dt"] * model["q"] / math.sqrt(8)
            payload = 8 * k
        elif kind == "history":
            payload = 2 * k
        else:
            raise ValueError(kind)
        payload += 8 * int(model["memory"]) + 4 * int(model["initial"])
        metadata = 8 + 2 * int(model["memory"]) + 4 * int(kind == "history")
        model["payload_bytes"] = payload
        model["metadata_bytes"] = metadata
        model["state_bytes"] = payload + metadata
        result[model["name"]] = model
    return result


def features(codes, writes, resets, model, captures, cfg, retain_trace=False):
    """Executed vectorized recurrences; ledger counts their logical scalar work.

    Numerical counts follow actual array expressions, not hardware instruction
    counters. A shared batch history cursor is amortized in wall time; the ledger
    also charges the cursor each independently deployed sequence would need.
    """
    count, steps = codes.shape
    kind, k = model["kind"], model["fast_slots"]
    history = kind == "history"
    state = np.zeros((count, k), dtype=np.int16 if history else np.float64)
    first = np.zeros(count, np.int32) if model["memory"] else None
    latest = np.zeros(count, np.int32) if model["memory"] else None
    fp = np.zeros(count, bool) if model["memory"] else None
    lp = np.zeros(count, bool) if model["memory"] else None
    initial = np.zeros(count, np.int32) if model["initial"] else None
    cursor = 0
    counter = dict.fromkeys(COUNTERS, 0)
    outputs, costs, trace = {}, {}, []
    start_wall, start_cpu = time.perf_counter_ns(), time.process_time_ns()
    for event in range(steps):
        w, r = writes[:, event], resets[:, event]
        if history:
            state[:, cursor] = codes[:, event]
            cursor = (cursor + 1) % k
            counter["state_numeric_writes"] += count
            for key in ("cursor_additions", "cursor_modulos", "cursor_writes"):
                counter[key] += count
        else:
            u = codes[:, event].astype(np.float64) / cfg["input_scale"]
            counter["input_casts"] += count
            counter["input_divisions"] += count
            if kind in ("rot", "rot_gate"):
                if kind == "rot_gate":
                    state[r, 4:] = 0
                    drive = np.broadcast_to(u[:, None], (count, k // 2)).copy()
                    drive[:, 2:] = (u * w)[:, None]
                    counter["state_numeric_writes"] += int(r.sum()) * (k - 4)
                    counter["state_mul"] += count
                    counter["gate_field_reads"] += 2 * count
                    counter["scratch_copies"] += count * (k // 2)
                else:
                    drive = u[:, None]
                x, y = state[:, ::2].copy(), state[:, 1::2].copy()
                state[:, ::2] = model["mu"] * x - model["nu"] * y + model["gx"] * drive
                state[:, 1::2] = model["nu"] * x + model["mu"] * y + model["gy"] * drive
                counter["scratch_copies"] += count * k
                counter["state_mul"] += count * k * 3
                counter["state_add"] += count * k * 2
            elif kind == "diag":
                state[:] = state * model["q"] + u[:, None] * model["g"]
                counter["state_mul"] += count * k * 2
                counter["state_add"] += count * k
            counter["state_numeric_writes"] += count * k
            counter["state_numeric_reads"] += count * k
        if model["initial"] and event == 0:
            initial[:] = codes[:, 0]
            counter["state_numeric_writes"] += count
        if model["memory"]:
            nr, nw = int(r.sum()), int(w.sum())
            first[r], latest[r], fp[r], lp[r] = 0, 0, False, False
            fresh = w & ~fp
            nf = int(fresh.sum())
            first[fresh], fp[fresh] = codes[fresh, event], True
            # Latest is an explicit reset+write register transaction in this
            # reference, not occupied-WRITE replacement in the native ABI.
            latest[w], lp[w] = 0, False
            latest[w], lp[w] = codes[w, event], True
            counter["gate_field_reads"] += 2 * count
            counter["flag_reads"] += count
            counter["mask_boolean_ops"] += 2 * count
            counter["state_numeric_writes"] += 2 * nr + 2 * nw + nf
            counter["flag_writes"] += 2 * nr + 2 * nw + nf
            counter["memory_payload_copies"] += nw + nf
            counter["memory_payload_zeroes"] += 2 * nr + nw
            counter["memory_reset_events"] += nr
            counter["memory_write_events"] += nw
            counter["memory_first_writes"] += nf
            if retain_trace:
                trace.append({"event": event, "input_code": int(codes[0, event]),
                              "write": int(w[0]), "reset": int(r[0]),
                              "first_q24": int(first[0]) * 8192,
                              "latest_q24": int(latest[0]) * 8192,
                              "first_present": int(fp[0]), "latest_present": int(lp[0])})
        if event + 1 in captures:
            if history:
                ix = (cursor - 1 - np.arange(k)) % k
                feature = state[:, ix].astype(np.float64) / cfg["input_scale"]
                counter["feature_gather_reads"] += count * k
                counter["feature_casts"] += count * k
                counter["feature_divisions"] += count * k
            else:
                feature = state.copy()
            if model["initial"]:
                feature = np.column_stack((feature, initial.astype(float) / cfg["input_scale"]))
                counter["feature_casts"] += count
                counter["feature_divisions"] += count
            if model["memory"]:
                feature = np.column_stack((feature, first.astype(float) / cfg["input_scale"],
                                           latest.astype(float) / cfg["input_scale"]))
                counter["feature_casts"] += 2 * count
                counter["feature_divisions"] += 2 * count
                if not np.array_equal(fp, lp):
                    raise AssertionError("Memory valid flags diverged at event boundary")
            counter["evidence_snapshot_copies"] += count * model["width"]
            outputs[event + 1] = feature
            costs[event + 1] = {**counter,
                "feature_wall_ns_cumulative": time.perf_counter_ns() - start_wall,
                "feature_cpu_ns_cumulative": time.process_time_ns() - start_cpu,
                "physical_batch_cursor_updates": event + 1 if history else 0,
                "persistent_numpy_payload_and_flags_bytes_batch": state.nbytes
                    + (first.nbytes + latest.nbytes + fp.nbytes + lp.nbytes if model["memory"] else 0)
                    + (initial.nbytes if model["initial"] else 0),
                "shared_python_clock_cursor_object_bytes": sys.getsizeof(event) + (sys.getsizeof(cursor) if history else 0),
                "observed_events_per_sequence": event + 1,
                "observed_events_total": count * (event + 1),
                "capture_count_so_far": len(outputs),
                "batch_sequences": count}
            nr, nw, nf = (counter["memory_reset_events"], counter["memory_write_events"],
                          counter["memory_first_writes"])
            reads = count * len(outputs) if model["memory"] else 0
            # A separately labelled future ABI accounting projection. The actual
            # experiment still makes zero native calls and holds no ABI headers.
            commands = 2 * nr + 2 * nw + nf + 2 * reads
            costs[event + 1].update({
                "projected_hia_first_reset_commands": nr,
                "projected_hia_first_write_commands": nf,
                "projected_hia_first_read_commands": reads,
                "projected_hia_latest_reset_commands": nr + nw,
                "projected_hia_latest_write_commands": nw,
                "projected_hia_latest_read_commands": reads,
                "projected_hia_hold_commands": 0,
                "projected_hia_memory_commands_total": commands,
                "projected_hia_memory_source_bytes_total": 68 * commands,
                "projected_hia_memory_workspace_bytes_total": 68 * commands,
                "projected_hia_memory_output_bytes_total": 88 * commands})
    return outputs, costs, trace


def fit_readout(x, y, alpha):
    n, d, q = len(x), x.shape[1], y.shape[1]
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    mean = x.sum(axis=0) / n
    centered = x - mean
    scale = np.sqrt((centered * centered).sum(axis=0) / n)
    scale = np.where(scale > 1e-12, scale, 1.0)
    z = centered / scale
    ym = y.sum(axis=0) / n
    yc = y - ym
    normal = z.T @ z / n
    normal.flat[::d + 1] += alpha
    rhs = z.T @ yc / n
    weights = np.linalg.solve(normal, rhs)
    weights /= scale[:, None]
    bias = ym - mean @ weights
    ledger = {"train_rows": n, "fit_calls": 1, "linear_solve_calls": 1,
              "solve_dimension": d, "solve_rhs_columns": q,
              "dot_products": d * d + d * q + q,
              "dot_scalar_multiplications": n * d * d + n * d * q + d * q,
              "dot_scalar_additions": (n - 1) * (d * d + d * q) + (d - 1) * q,
              "normalization_multiplications": n * d,
              "normalization_additions": 2 * d * (n - 1) + n * d + q * (n - 1) + n * q + d + q,
              "normalization_divisions": 2 * d + n * d + q + d * d + 2 * d * q,
              "normalization_square_roots": d,
              "solver_flops": "unmeasured; LAPACK implementation dependent",
              "fit_retained_features_bytes": x.nbytes,
              "fit_labels_bytes": y.nbytes,
              "fit_normal_rhs_bytes": normal.nbytes + rhs.nbytes,
              "fit_wall_ns": time.perf_counter_ns() - wall,
              "fit_cpu_ns": time.process_time_ns() - cpu}
    return (weights, bias, mean, scale), ledger


def predict(x, weights, bias):
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    y = x @ weights + bias
    n, d, q = len(x), x.shape[1], weights.shape[1]
    return y, {"readout_dot_products": n * q,
               "readout_scalar_multiplications": n * d * q,
               "readout_scalar_additions": n * d * q,
               "readout_wall_ns": time.perf_counter_ns() - wall,
               "readout_cpu_ns": time.process_time_ns() - cpu,
               "readout_output_copies": 0}


def model_cost(model):
    return {"numeric_slots": model["width"],
            "fast_slots": model["fast_slots"],
            "explicit_memory_slots": 2 if model["memory"] else int(model["initial"]),
            "state_payload_bytes_per_sequence": model["payload_bytes"],
            "state_metadata_bytes_per_sequence": model["metadata_bytes"],
            "state_total_bytes_per_sequence": model["state_bytes"],
            "learned_affine_parameters": (model["width"] + 1) * 5,
            "deployed_head_bytes": (model["width"] + 1) * 5 * 8,
            "projected_hia_mem_instances": 2 * int(model["memory"]),
            "projected_hia_mem_width_each": int(model["memory"]),
            "projected_hia_mem_checkpoints_bytes_pair": 136 * int(model["memory"]),
            "projected_hia_mem_metadata_bytes_pair": 128 * int(model["memory"]),
            "projected_hia_mem_one_workspace_bytes": 68 * int(model["memory"]),
            "projected_hia_mem_one_output_bytes": 88 * int(model["memory"]),
            "projected_hia_mem_serial_live_abi_buffers_bytes": 292 * int(model["memory"]),
            "native_calls": 0}


def aggregate(cfg, rows, costs):
    by_seed, summary, contrasts = [], [], []
    models = sorted({r["model"] for r in rows})
    scopes = {"all_long": cfg["test_families"], "heldout_gate_long": cfg["test_families"][2:],
              "single_long": ["single"]}
    for scope, families in scopes.items():
        for seed in cfg["seeds"]:
            for model in models:
                for target in TARGETS:
                    chosen = [r for r in rows if r["seed"] == seed and r["model"] == model
                              and r["target"] == target and r["events"] > cfg["train_events"]
                              and r["family"] in families]
                    values = [r["nmse"] for r in chosen]
                    by_seed.append({"scope": scope, "seed": seed, "model": model, "target": target,
                                    "long_conditions": len(values), "mean_nmse": float(np.mean(values)),
                                    "worst_nmse": float(np.max(values))})
        for model in models:
            for target in TARGETS:
                chosen = [r for r in by_seed if r["scope"] == scope and r["model"] == model and r["target"] == target]
                means, worst = [r["mean_nmse"] for r in chosen], [r["worst_nmse"] for r in chosen]
                summary.append({"scope": scope, "model": model, "target": target, "seeds": len(chosen),
                                "mean_nmse": float(np.mean(means)), "mean_nmse_seed_sd": float(np.std(means, ddof=1)),
                                "worst_nmse_seed_mean": float(np.mean(worst)),
                                "worst_nmse_seed_sd": float(np.std(worst, ddof=1))})
        for a, b in cfg["contrasts"]:
            for target in TARGETS:
                differences = []
                for seed in cfg["seeds"]:
                    aa = next(r for r in by_seed if r["scope"] == scope and r["seed"] == seed and r["model"] == a and r["target"] == target)
                    bb = next(r for r in by_seed if r["scope"] == scope and r["seed"] == seed and r["model"] == b and r["target"] == target)
                    differences.append(aa["mean_nmse"] - bb["mean_nmse"])
                contrasts.append({"scope": scope, "candidate": a, "baseline": b, "target": target,
                                  "paired_mean_difference": float(np.mean(differences)),
                                  "paired_difference_seed_sd": float(np.std(differences, ddof=1)),
                                  "seeds_strictly_better": sum(v < 0 for v in differences),
                                  "seeds": len(differences)})
    # A descriptive cost frontier among ALL frozen base candidates, not a test-
    # selected replacement for the primary candidate. No hardware-equivalence claim.
    frontier = []
    for model in (m["name"] for m in cfg["candidates"]):
        selected = [r for r in costs if r["model"] == model and r["events"] == max(cfg["test_events"])]
        mul_add = np.mean([(r["state_mul"] + r["state_add"] +
                           r["readout_scalar_multiplications"] + r["readout_scalar_additions"]) / r["batch_sequences"]
                          for r in selected])
        writes_gates = np.mean([(r["state_numeric_writes"] + r["flag_writes"] +
                                r["gate_field_reads"] + r["flag_reads"] + r["mask_boolean_ops"] +
                                r["cursor_additions"] + r["cursor_modulos"] + r["cursor_writes"])
                               / r["batch_sequences"] for r in selected])
        for target in TARGETS:
            risk = next(r["mean_nmse"] for r in summary if r["scope"] == "all_long" and r["model"] == model and r["target"] == target)
            frontier.append({"model": model, "target": target, "mean_nmse": risk,
                             "state_bytes": selected[0]["state_total_bytes_per_sequence"],
                             "mul_add_per_sequence_at_max_events": float(mul_add),
                             "writes_gates_cursor_per_sequence_at_max_events": float(writes_gates),
                             "dominated_by": ""})
    columns = ["state_bytes", "mul_add_per_sequence_at_max_events", "writes_gates_cursor_per_sequence_at_max_events", "mean_nmse"]
    for row in frontier:
        row["dominated_by"] = ";".join(other["model"] for other in frontier
            if other["target"] == row["target"] and other["model"] != row["model"]
            and all(other[c] <= row[c] for c in columns)
            and any(other[c] < row[c] for c in columns))
    return by_seed, summary, contrasts, frontier


def run(cfg, out, execution_location, freeze_sha):
    start_wall, start_cpu, started = time.perf_counter_ns(), time.process_time_ns(), now()
    models = specifications(cfg)
    metrics, all_costs, fits, invariant_records = [], [], [], []
    known_fast_mismatch = 0.0
    for seed_index, seed in enumerate(cfg["seeds"]):
        directory = out / ("seed_" + str(seed))
        directory.mkdir()
        train, tw, tr, test, gates = dataset(cfg, seed)
        labels, _, _ = exact_targets(train, tw, tr, cfg["train_events"], cfg)
        train_arrays = {"codes": train, "write": tw, "reset": tr, "labels": labels}
        raw = {"codes": test}
        for family, (write, reset) in gates.items():
            raw[family + "__write"], raw[family + "__reset"] = write, reset
        np.savez_compressed(directory / "test_raw.npz", **raw)
        trained, readout_arrays = {}, {}
        order = list(models)
        order = order[seed_index % len(order):] + order[:seed_index % len(order)]
        seed_fit, seed_metrics, seed_costs, auxiliary_costs = [], [], [], []
        for name in order:
            model = models[name]
            extracted, cost, _ = features(train, tw, tr, model, [cfg["train_events"]], cfg)
            x = extracted[cfg["train_events"]]
            trained[name], fit_cost = fit_readout(x, labels, cfg["ridge_alpha"])
            train_arrays[name + "__features"] = x
            for suffix, array in zip(("weights", "bias", "mean", "scale"), trained[name]):
                readout_arrays[name + "__" + suffix] = array
            record = {"seed": seed, "model": name, **model_cost(model),
                      "raw_training_replay_bytes": train.nbytes + tw.nbytes + tr.nbytes,
                      **cost[cfg["train_events"]], **fit_cost}
            seed_fit.append(record)
        np.savez_compressed(directory / "train_raw_and_features.npz", **train_arrays)
        np.savez_compressed(directory / "readouts.npz", **readout_arrays)
        write_json(directory / "fit_costs.json", seed_fit)
        fits.extend(seed_fit)
        for family, (write, reset) in gates.items():
            test_features, test_cost = {}, {}
            for name in order:
                extracted, cost, trace = features(test, write, reset, models[name], cfg["test_events"], cfg,
                                                  retain_trace=name == "pred6_mem2")
                test_features[name], test_cost[name] = extracted, cost
                if trace:
                    write_csv(directory / (family + "__memory_trace.csv"), trace)
            for events in cfg["test_events"]:
                truth, denom, valid = exact_targets(test, write, reset, events, cfg)
                arrays = {"labels": truth, "population_denominators": denom, "present": valid}
                known_fast_mismatch = max(known_fast_mismatch,
                    float(np.max(np.abs(test_features["pred8"][events] - test_features["pred8_mem2"][events][:, :8]))))
                for name in order:
                    x = test_features[name][events]
                    arrays[name + "__features"] = x
                    weights, bias = trained[name][:2]
                    prediction, read_cost = predict(x, weights, bias)
                    cost = {"seed": seed, "family": family, "events": events, "model": name,
                            **model_cost(models[name]), **test_cost[name][events], **read_cost}
                    seed_costs.append(cost)
                    variants = [(name, prediction)]
                    if models[name]["memory"]:
                        error = float(np.max(np.abs(x[:, -2:] - truth[:, 3:])))
                        if error != 0.0:
                            raise AssertionError("Explicit stored cue disagrees with independent labels")
                        invariant_records.append({"seed": seed, "family": family, "events": events,
                                                  "model": name, "memory_value_max_error": error,
                                                  "valid_rows": int(valid.sum()), "rows": len(valid)})
                        erased = x.copy()
                        erased[:, -2:] = 0
                        erased_prediction, auxiliary = predict(erased, weights, bias)
                        variants.append((name + "__erase_mem", erased_prediction))
                        auxiliary_costs.append({"seed": seed, "family": family, "events": events,
                            "model": name + "__erase_mem", "features_reused_from": name,
                            "new_fits": 0, "new_state_updates": 0, "extra_feature_copies": x.size,
                            "extra_erasure_writes": 2 * len(x), **auxiliary})
                    if name == "pred8_mem2":
                        pw, pb = trained["pred8"][:2]
                        dynamic, auxiliary = predict(x[:, :8], pw[:, :3], pb[:3])
                        variants.append(("pred8_mem2__routed", np.column_stack((dynamic, x[:, -2:]))))
                        auxiliary["readout_output_copies"] = 5 * len(x)
                        auxiliary_costs.append({"seed": seed, "family": family, "events": events,
                            "model": "pred8_mem2__routed", "features_reused_from": "pred8_mem2",
                            "new_fits": 0, "new_state_updates": 0, "extra_feature_copies": 0,
                            "extra_erasure_writes": 0, **auxiliary})
                    for variant, pred in variants:
                        errors = np.mean((pred - truth) ** 2, axis=0)
                        for target, mse, denominator in zip(TARGETS, errors, denom):
                            seed_metrics.append({"seed": seed, "family": family, "events": events,
                                                 "physical_duration": events * cfg["event_dt"],
                                                 "model": variant, "target": target, "mse": float(mse),
                                                 "population_denominator": float(denominator),
                                                 "nmse": float(mse / denominator), "test_rows": len(test),
                                                 "present_fraction": float(valid.mean())})
                np.savez_compressed(directory / (family + "__n" + str(events) + ".npz"), **arrays)
            print(json.dumps({"seed": seed, "family": family, "status": "completed"}), flush=True)
        write_csv(directory / "metrics.csv", seed_metrics)
        write_csv(directory / "deployment_costs.csv", seed_costs)
        write_csv(directory / "auxiliary_readout_costs.csv", auxiliary_costs)
        metrics.extend(seed_metrics)
        all_costs.extend(seed_costs)
    by_seed, summary, paired, frontier = aggregate(cfg, metrics, all_costs)
    write_csv(out / "seed_summary.csv", by_seed)
    write_csv(out / "summary.csv", summary)
    write_csv(out / "paired_contrasts.csv", paired)
    write_csv(out / "cost_frontier.csv", frontier)
    primary_cue = [r for r in metrics if r["model"] == cfg["primary_candidate"]
                   and r["events"] > cfg["train_events"] and r["target"] in TARGETS[3:]]
    decisions = {"primary_candidate": cfg["primary_candidate"], "selection_changed": False,
        "cue_threshold": 1e-4, "cue_conditions_checked": len(primary_cue),
        "all_seed_long_condition_cue_threshold_pass": all(r["nmse"] < 1e-4 for r in primary_cue),
        "largest_primary_cue_nmse": max(r["nmse"] for r in primary_cue),
        "dynamic_tolerance": 0.01, "descriptive_only_not_population_noninferiority": True,
        "dynamic_paired_differences": [r for r in paired if r["scope"] == "all_long"
            and r["candidate"] == cfg["primary_candidate"] and r["baseline"] == "pred8"
            and r["target"] in TARGETS[:3]]}
    write_json(out / "PREDECLARED_DECISIONS.json", decisions)
    write_json(out / "MEM_INVARIANTS.json", {"finite_checked_prefixes": len(invariant_records),
        "all_memory_values_match_independent_event_selection": True,
        "first_and_latest_valid_flags_equal_at_event_boundary": True,
        "pred8_vs_pred8_mem2_fast_state_max_error": known_fast_mismatch,
        "gate_learning": False, "records": invariant_records})
    if known_fast_mismatch != 0.0:
        raise AssertionError("Independent MEM sidecar changed PRED fast state")
    write_json(out / "PROTOCOL_USED.json", cfg)
    (out / "SOURCE_FREEZE_USED.json").write_bytes((HERE / "SOURCE_FREEZE.json").read_bytes())
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result = {"schema": "hepta.fair-budget-persistent-memory.results.v2", "status": "COMPLETED",
        "execution": "CPU NumPy float64 fast states + exact integer cue registers; no HIA execution",
        "execution_location_operator_label": execution_location,
        "provider_receipt_required_for_cloud_attestation": True,
        "source_freeze_sha256": freeze_sha, "started_utc": started, "completed_utc": now(),
        "seeds": cfg["seeds"], "fits": len(fits), "metric_rows": len(metrics),
        "deployment_ledger_rows": len(all_costs), "native_calls": 0, "kernel_updates": 0,
        "gate_learning": False, "test_selected_weights": False,
        "python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
        "machine": platform.machine(), "logical_cpus": os.cpu_count(),
        "thread_environment": {k: os.environ[k] for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "wall_ns": time.perf_counter_ns() - start_wall, "cpu_ns": time.process_time_ns() - start_cpu,
        "process_peak_rss_bytes": int(rss if sys.platform == "darwin" else rss * 1024),
        "rss_scope": "whole instrumented process, including NumPy, shared data, all evidence snapshots and IO",
        "statistics_unit": "seed; horizons are shared prefixes and families share input values",
        "cost_scope": "logical executed array expressions + measured instrumented timings; not hardware FLOPs or equal compute",
        "hia_memory_projection_scope": "two independent width-1 ABI instances, sparse event dispatch, two READs per capture; not executed, no HOLD dispatch, no pair-atomicity qualification",
        "auxiliary_readouts": {"erase_mem": "reuse parent fit and features; 0 new fits; extra readout computation",
                               "routed": "reuse pred8 dynamic head + direct cue copies; 0 new fits; semantic routing is prescribed"}}
    write_json(out / "RESULT.json", result)
    files = {}
    for path in sorted(out.rglob("*")):
        if path.is_file():
            size = path.stat().st_size
            if size >= cfg["max_committed_file_bytes"]:
                raise RuntimeError("File exceeds frozen repository blob cap: " + str(path))
            files[str(path.relative_to(out))] = {"sha256": sha(path.read_bytes()), "bytes": size}
    write_json(out / "MANIFEST.json", {"schema": "hepta.fair-budget.artifacts.v1", "files": files,
        "total_payload_bytes": sum(v["bytes"] for v in files.values()), "excludes": ["MANIFEST.json", "INDEPENDENT_CHECK.json"]})
    print(json.dumps({k: result[k] for k in ("status", "fits", "metric_rows", "wall_ns", "process_peak_rss_bytes")}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-freeze-sha256", required=True)
    parser.add_argument("--execution-location", required=True)
    args = parser.parse_args()
    verify_freeze(args.expected_freeze_sha256)
    cfg = json.loads((HERE / "PROTOCOL.json").read_text())
    if cfg["targets"] != TARGETS:
        raise RuntimeError("Target order mismatch")
    args.output.mkdir(parents=True, exist_ok=False)
    run(cfg, args.output, args.execution_location, args.expected_freeze_sha256)


if __name__ == "__main__":
    main()
