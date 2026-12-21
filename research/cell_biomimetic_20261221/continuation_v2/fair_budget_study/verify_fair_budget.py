"""Independent saved-data reconstruction; no refitting or native execution.

Does not import the experiment implementation. Uses complex scalar recurrences,
direct history indices, a separate cue scan and saved ridge normal equations.
"""
import os
for _key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_key] = "1"
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import numpy as np

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def close(a, b, name, tolerance=2e-11):
    if not np.allclose(a, b, rtol=tolerance, atol=tolerance):
        raise AssertionError(name + ": " + str(float(np.max(np.abs(np.asarray(a) - np.asarray(b))))))


def memory_oracle(codes, write, reset, n, scale):
    first, last = np.zeros(len(codes), dtype=np.int32), np.zeros(len(codes), dtype=np.int32)
    present = np.zeros(len(codes), dtype=bool)
    fresh_count = 0
    for t in range(n):
        present = np.where(reset[:, t], False, present)
        first = np.where(reset[:, t], 0, first)
        last = np.where(reset[:, t], 0, last)
        fresh = np.logical_and(write[:, t], np.logical_not(present))
        fresh_count += int(np.count_nonzero(fresh))
        first = np.where(fresh, codes[:, t], first)
        last = np.where(write[:, t], codes[:, t], last)
        present = np.logical_or(present, write[:, t])
    return np.column_stack((first, last)).astype(float) / scale, present, fresh_count


def labels_oracle(codes, write, reset, n, cfg):
    u = codes[:, :n].astype(float) / cfg["input_scale"]
    y = np.zeros((len(codes), 5))
    denominators = []
    ivar = 2048 * 2049 / (3 * cfg["input_scale"] ** 2)
    for col, omega in enumerate((0.0, 1.0)):
        generator = complex(-0.5, omega)
        transition = np.exp(generator * cfg["event_dt"])
        injection = 0.5 * (transition - 1) / generator
        state = np.zeros(len(codes), complex)
        for t in range(n):
            state = transition * state + injection * u[:, t]
        y[:, col] = state.real
        coefficients = [(injection * transition ** k).real for k in range(n)]
        denominators.append(ivar * sum(x * x for x in coefficients))
    y[:, 2] = u[:, -5]
    mem, valid, _ = memory_oracle(codes, write, reset, n, cfg["input_scale"])
    y[:, 3:] = mem
    denominators += [ivar, ivar * np.count_nonzero(valid) / len(valid),
                     ivar * np.count_nonzero(valid) / len(valid)]
    return y, np.array(denominators), valid


def feature_oracle(codes, write, reset, n, model, cfg):
    u = codes[:, :n].astype(float) / cfg["input_scale"]
    k, kind = model["fast_slots"], model["kind"]
    if kind == "history":
        result = u[:, n - 1 - np.arange(k)]
    elif kind == "diag":
        result = np.zeros((len(codes), k))
        for j, lam in enumerate(cfg["diag_lambda"][:k]):
            q = 1 / (1 + cfg["event_dt"] * lam)
            kernel = cfg["event_dt"] / np.sqrt(8) * q ** (n - np.arange(n))
            result[:, j] = u @ kernel
    else:
        result = np.zeros((len(codes), k))
        for j in range(k // 2):
            pole = 1 / (1 + cfg["event_dt"] * complex(cfg["lambda"][j], -cfg["omega"][j]))
            state = np.zeros(len(codes), complex)
            for t in range(n):
                value = u[:, t]
                if kind == "rot_gate" and j >= 2:
                    state = np.where(reset[:, t], 0j, state)
                    value = np.where(write[:, t], value, 0)
                state = pole * (state + cfg["event_dt"] * value / 2)
            result[:, 2 * j], result[:, 2 * j + 1] = state.real, state.imag
    if model["initial"]:
        result = np.column_stack((result, u[:, 0]))
    if model["memory"]:
        mem, _, _ = memory_oracle(codes, write, reset, n, cfg["input_scale"])
        result = np.column_stack((result, mem))
    return result


def check_cost(row, model, codes, write, reset, cfg):
    n, h, k = len(codes), int(row["events"]), model["fast_slots"]
    kind = model["kind"]
    nw, nr = np.count_nonzero(write[:, :h]), np.count_nonzero(reset[:, :h])
    _, _, fresh = memory_oracle(codes, write, reset, h, cfg["input_scale"])
    writes = n * h * (1 if kind == "history" else k)
    mul = n * h * k * (3 if kind in ("rot", "rot_gate") else (2 if kind == "diag" else 0))
    add = n * h * k * (2 if kind in ("rot", "rot_gate") else (1 if kind == "diag" else 0))
    gates, flags, boolean, flag_writes = 0, 0, 0, 0
    if kind == "rot_gate":
        writes += nr * (k - 4)
        mul += n * h
        gates += 2 * n * h
    if model["initial"]:
        writes += n
    if model["memory"]:
        writes += 2 * nr + 2 * nw + fresh
        gates += 2 * n * h
        flags += n * h
        boolean += 2 * n * h
        flag_writes += 2 * nr + 2 * nw + fresh
    expected = {"state_numeric_writes": writes, "state_mul": mul, "state_add": add,
                "gate_field_reads": gates, "flag_reads": flags, "mask_boolean_ops": boolean,
                "flag_writes": flag_writes}
    d = k + 2 * int(model["memory"]) + int(model["initial"])
    expected.update({"numeric_slots": d, "readout_dot_products": n * 5,
                     "readout_scalar_multiplications": n * d * 5,
                     "readout_scalar_additions": n * d * 5,
                     "learned_affine_parameters": (d + 1) * 5})
    payload = k * (2 if kind == "history" else 8) + 8 * int(model["memory"]) + 4 * int(model["initial"])
    meta = 8 + 4 * int(kind == "history") + 2 * int(model["memory"])
    expected["state_total_bytes_per_sequence"] = payload + meta
    native = bool(model["memory"])
    resets, writes, first_writes = (int(nr), int(nw), int(fresh)) if native else (0, 0, 0)
    reads = n * int(row["capture_count_so_far"]) if native else 0
    commands = 2 * resets + 2 * writes + first_writes + 2 * reads
    expected.update({"projected_hia_first_reset_commands": resets,
                     "projected_hia_first_write_commands": first_writes,
                     "projected_hia_first_read_commands": reads,
                     "projected_hia_latest_reset_commands": resets + writes,
                     "projected_hia_latest_write_commands": writes,
                     "projected_hia_latest_read_commands": reads,
                     "projected_hia_hold_commands": 0,
                     "projected_hia_memory_commands_total": commands,
                     "projected_hia_memory_source_bytes_total": commands * 68,
                     "projected_hia_memory_workspace_bytes_total": commands * 68,
                     "projected_hia_memory_output_bytes_total": commands * 88,
                     "projected_hia_mem_checkpoints_bytes_pair": 136 * int(native),
                     "projected_hia_mem_metadata_bytes_pair": 128 * int(native),
                     "projected_hia_mem_serial_live_abi_buffers_bytes": 292 * int(native)})
    for key, value in expected.items():
        if int(row[key]) != int(value):
            raise AssertionError("Cost mismatch: " + model["name"] + " " + key)
    return len(expected)


def verify(args):
    start = time.perf_counter_ns()
    evidence = args.evidence
    if digest(HERE / "SOURCE_FREEZE.json") != args.expected_freeze_sha256:
        raise AssertionError("Verifier/source freeze identity mismatch")
    freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    for name, expected in freeze["files"].items():
        if digest(HERE / name) != expected:
            raise AssertionError("Frozen source mismatch " + name)
    if digest(evidence / "SOURCE_FREEZE_USED.json") != args.expected_freeze_sha256:
        raise AssertionError("Run did not use this freeze")
    cfg = json.loads((HERE / "PROTOCOL.json").read_text())
    if json.loads((evidence / "PROTOCOL_USED.json").read_text()) != cfg:
        raise AssertionError("Protocol mismatch")
    manifest = json.loads((evidence / "MANIFEST.json").read_text())
    for name, record in manifest["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise AssertionError("Unsafe artifact path")
        path = evidence / name
        if path.stat().st_size != record["bytes"] or digest(path) != record["sha256"]:
            raise AssertionError("Artifact hash/size mismatch " + name)
        if path.stat().st_size >= cfg["max_committed_file_bytes"]:
            raise AssertionError("Oversized repository blob")
    models = {m["name"]: m for m in cfg["candidates"]}
    all_rows = []
    feature_checks = label_checks = normal_checks = metric_checks = cost_checks = trace_checks = 0
    largest_feature_error = 0.0
    for seed in cfg["seeds"]:
        directory = evidence / ("seed_" + str(seed))
        with np.load(directory / "train_raw_and_features.npz") as train, np.load(directory / "readouts.npz") as head:
            y, _, _ = labels_oracle(train["codes"], train["write"], train["reset"], cfg["train_events"], cfg)
            close(y, train["labels"], "training labels")
            label_checks += y.size
            weights = {}
            for name, model in models.items():
                independent = feature_oracle(train["codes"], train["write"], train["reset"], cfg["train_events"], model, cfg)
                x = train[name + "__features"]
                close(x, independent, "train features " + name)
                feature_checks += x.size
                mean, scale = x.mean(axis=0), x.std(axis=0)
                scale[scale <= cfg["fit_scale_floor"]] = 1
                close(head[name + "__mean"], mean, "training-only mean")
                close(head[name + "__scale"], scale, "training-only scale")
                w, b = head[name + "__weights"].copy(), head[name + "__bias"].copy()
                z = (x - mean) / scale
                normal = z.T @ z / len(x) + cfg["ridge_alpha"] * np.eye(x.shape[1])
                rhs = z.T @ (y - y.mean(axis=0)) / len(x)
                close(normal @ (w * scale[:, None]), rhs, "saved ridge normal equation", 8e-10)
                close(b, y.mean(axis=0) - mean @ w, "saved fitted bias")
                normal_checks += w.size + b.size
                weights[name] = w, b
        rows = table(directory / "metrics.csv")
        lookup = {(r["family"], int(r["events"]), r["model"], r["target"]): r for r in rows}
        if len(lookup) != len(rows):
            raise AssertionError("Duplicate metric rows")
        with np.load(directory / "test_raw.npz") as raw:
            codes = raw["codes"]
            rng = np.random.default_rng(np.random.SeedSequence([seed, 1]))
            if not np.array_equal(codes, rng.integers(-2048, 2049, size=codes.shape, dtype=np.int16)):
                raise AssertionError("Test RNG stream mismatch")
            for family in cfg["test_families"]:
                write, reset = raw[family + "__write"], raw[family + "__reset"]
                for record in table(directory / (family + "__memory_trace.csv")):
                    event = int(record["event"])
                    mem, valid, _ = memory_oracle(codes[:1], write[:1], reset[:1], event + 1, cfg["input_scale"])
                    if int(record["first_q24"]) != int(mem[0, 0] * 2 ** 24) or int(record["latest_q24"]) != int(mem[0, 1] * 2 ** 24):
                        raise AssertionError("Stored sequential memory trace")
                    if bool(int(record["first_present"])) != bool(valid[0]) or bool(int(record["latest_present"])) != bool(valid[0]):
                        raise AssertionError("Stored memory valid flags")
                    trace_checks += 1
                for events in cfg["test_events"]:
                    y, denominator, valid = labels_oracle(codes, write, reset, events, cfg)
                    with np.load(directory / (family + "__n" + str(events) + ".npz")) as saved:
                        close(saved["labels"], y, "test labels")
                        close(saved["population_denominators"], denominator, "normalization")
                        if not np.array_equal(saved["present"], valid):
                            raise AssertionError("Present flags")
                        label_checks += y.size
                        predictions = {}
                        for name, model in models.items():
                            x = saved[name + "__features"]
                            independent = feature_oracle(codes, write, reset, events, model, cfg)
                            largest_feature_error = max(largest_feature_error, float(np.max(np.abs(x - independent))))
                            close(x, independent, "test features " + name)
                            feature_checks += x.size
                            w, b = weights[name]
                            predictions[name] = x @ w + b
                            if model["memory"]:
                                masked = x.copy()
                                masked[:, -2:] = 0
                                predictions[name + "__erase_mem"] = masked @ w + b
                            if name == "pred8_mem2":
                                pw, pb = weights["pred8"]
                                predictions["pred8_mem2__routed"] = np.column_stack((x[:, :8] @ pw[:, :3] + pb[:3], x[:, -2:]))
                        for name, pred in predictions.items():
                            mse = ((pred - y) ** 2).mean(axis=0)
                            for ti, target in enumerate(cfg["targets"]):
                                row = lookup[family, events, name, target]
                                close(float(row["mse"]), mse[ti], "saved MSE")
                                close(float(row["nmse"]), mse[ti] / denominator[ti], "saved NMSE", 1e-9)
                                metric_checks += 1
            for row in table(directory / "deployment_costs.csv"):
                family = row["family"]
                cost_checks += check_cost(row, models[row["model"]], codes, raw[family + "__write"], raw[family + "__reset"], cfg)
        if len(rows) != len(cfg["test_families"]) * len(cfg["test_events"]) * 16 * 5:
            raise AssertionError("Unexpected scientific condition count")
        all_rows.extend(rows)
    seed_rows, summary = table(evidence / "seed_summary.csv"), table(evidence / "summary.csv")
    scopes = {"all_long": cfg["test_families"], "heldout_gate_long": cfg["test_families"][2:], "single_long": ["single"]}
    for row in seed_rows:
        values = [float(r["nmse"]) for r in all_rows if r["seed"] == row["seed"] and r["model"] == row["model"]
                  and r["target"] == row["target"] and int(r["events"]) > cfg["train_events"]
                  and r["family"] in scopes[row["scope"]]]
        close(float(row["mean_nmse"]), np.mean(values), "seed mean")
        close(float(row["worst_nmse"]), max(values), "seed worst")
        if len(values) != int(row["long_conditions"]):
            raise AssertionError("Wrong unit/condition count")
    for row in summary:
        selected = [r for r in seed_rows if all(r[k] == row[k] for k in ("scope", "model", "target"))]
        means, worst = [float(r["mean_nmse"]) for r in selected], [float(r["worst_nmse"]) for r in selected]
        for key, value in (("mean_nmse", np.mean(means)), ("mean_nmse_seed_sd", np.std(means, ddof=1)),
                           ("worst_nmse_seed_mean", np.mean(worst)), ("worst_nmse_seed_sd", np.std(worst, ddof=1))):
            close(float(row[key]), value, key)
    for row in table(evidence / "paired_contrasts.csv"):
        differences = []
        for seed in cfg["seeds"]:
            selected = {r["model"]: float(r["mean_nmse"]) for r in seed_rows
                        if r["seed"] == str(seed) and r["scope"] == row["scope"] and r["target"] == row["target"]}
            differences.append(selected[row["candidate"]] - selected[row["baseline"]])
        close(float(row["paired_mean_difference"]), np.mean(differences), "paired mean")
        close(float(row["paired_difference_seed_sd"]), np.std(differences, ddof=1), "paired SD")
        if sum(d < 0 for d in differences) != int(row["seeds_strictly_better"]):
            raise AssertionError("Pair direction count")
    result = {"status": "PASS", "scope": "independent saved-data reconstruction, no scientific rerun or refit",
              "source_freeze_sha256": args.expected_freeze_sha256,
              "artifact_files_verified": len(manifest["files"]), "feature_scalars_checked": feature_checks,
              "label_scalars_checked": label_checks, "normal_equation_coordinates_checked": normal_checks,
              "metric_rows_checked": metric_checks, "cost_integer_fields_checked": cost_checks,
              "memory_trace_events_checked": trace_checks, "seed_summary_rows_checked": len(seed_rows),
              "summary_rows_checked": len(summary), "largest_feature_difference": largest_feature_error,
              "training_fits": 0, "native_calls": 0, "wall_ns": time.perf_counter_ns() - start,
              "completed_utc": datetime.now(timezone.utc).isoformat()}
    if args.report.exists():
        raise FileExistsError(args.report)
    args.report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--evidence", type=Path, required=True)
    p.add_argument("--expected-freeze-sha256", required=True)
    p.add_argument("--report", type=Path, required=True)
    verify(p.parse_args())


if __name__ == "__main__":
    main()
