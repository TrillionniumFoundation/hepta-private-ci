"""Independently audit retained T5 calls, actual steps, chains and endpoints."""
import hashlib
import json
import math
from pathlib import Path
import random
import statistics
import sys
import tarfile
import time

S = 1 << 32
MIN, MAX = -(1 << 63), (1 << 63) - 1


def read(path):
    return json.loads(path.read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def close(actual, expected):
    assert math.isfinite(actual) and math.isfinite(expected)
    assert abs(actual - expected) <= 1e-12 * (1 + abs(expected)), (actual, expected)


def native_delta(arguments):
    def multiply(a, b):
        result = abs(a * b) // S
        result = -result if (a < 0) != (b < 0) else result
        assert MIN <= result <= MAX
        return result
    e, m, eta, scale, lo, hi = arguments
    value = multiply(multiply(multiply(e, m), eta), scale)
    return max(lo, min(hi, value)), value


def objective(theta, world, horizon):
    values = world["terminal"][:]
    for _ in range(horizon):
        current = []
        for state in range(2):
            p = (1 + theta[state]) / 2
            probabilities = [1 - p, p]
            reward = sum(probabilities[a] * world["reward"][state][a] for a in range(2))
            continuation = sum(probabilities[a] * sum(
                world["transition"][state][a][n] * values[n] for n in range(2))
                for a in range(2))
            current.append(reward + world["beta"] * continuation
                           + world["gamma"] * continuation ** 2)
        values = current
    return sum(world["initial"][s] * values[s] for s in range(2))


def paired(rows, optimizer, other, config):
    gaps = [r["scores"][optimizer]["recursive"]["ndu"]
            - r["scores"][optimizer][other]["ndu"] for r in rows]
    strata = [[gap for gap, r in zip(gaps, rows) if r["gamma"] == gamma]
              for gamma in sorted({r["gamma"] for r in rows})]
    assert list(map(len, strata)) == [12, 12]
    rng = random.Random(config["seed"])
    means = sorted(statistics.mean([rng.choice(group) for group in strata for _ in group])
                   for _ in range(config["replicates"]))
    def quantile(p):
        index = p * (len(means) - 1)
        lower = int(index)
        return means[lower] + (means[min(lower + 1, len(means) - 1)] - means[lower]) * (index - lower)
    return {"mean_recursive_minus_other": statistics.mean(gaps),
            "median_recursive_minus_other": statistics.median(gaps),
            "worst_recursive_minus_other": min(gaps),
            "recursive_wins": sum(g > 0 for g in gaps),
            "recursive_losses": sum(g < 0 for g in gaps), "ties": sum(g == 0 for g in gaps),
            "paired_stratified_percentile_95": [quantile(.025), quantile(.975)]}


def main(root, source, destination):
    start_cpu, start_wall = time.process_time(), time.perf_counter()
    archive = root / "hepta_t5_artifacts.tar.gz"
    assert archive.stat().st_size == 2289259
    assert digest(archive.read_bytes()) == "f8b085a707c4c9d790f168fd095fdda8ae9a37ba0ec7986a8cc8866a4039b8c3"
    with tarfile.open(archive) as packed:
        members = packed.getmembers()
        assert len({m.name for m in members}) == len(members) and all(m.isfile() for m in members)
        raw = {m.name: packed.extractfile(m).read() for m in members}
    manifest = json.loads(raw["OUTPUT_MANIFEST.json"])
    assert set(manifest) == set(raw) - {"OUTPUT_MANIFEST.json"}
    for name, expected in manifest.items():
        assert len(raw[name]) == expected["bytes"] and digest(raw[name]) == expected["sha256"]
    for name in ("SOURCE_LOCK.json", "PROTOCOL.json"):
        assert raw[name] == (source / name).read_bytes()
    lock = read(source / "SOURCE_LOCK.json")
    for name, identity in lock["files"].items():
        data = (source / name).read_bytes()
        assert len(data) == identity["bytes"] and digest(data) == identity["sha256"]
    cloud = json.loads(raw["CLOUD_EXECUTION.json"])
    assert cloud["exit_code"] == 0 and cloud["successful_child"] and not cloud["timeout"]
    assert cloud["source_lock_sha256"] == digest(raw["SOURCE_LOCK.json"])
    assert cloud["payload_sha256"] == "2cb659b1a664c1c54216e10ca6a527ca989b38ffe84c01325f62ae5ba3aadabe"
    collection = read(root / "COLLECT.json")["result"]
    assert collection["state"] == "COLLECTED" and collection["outcome"]["compute_succeeded"]
    assert collection["receipts"]["release"]["phase"] == "released"
    assert collection["intent"]["source_sha256"] == digest((source / "cloud_entry_t5.py").read_bytes())
    p = json.loads(raw["PROTOCOL.json"])
    result = json.loads(raw["results/RESULT.json"])
    fits = json.loads(raw["results/FIT_RESULTS.json"])
    receipts = json.loads(raw["results/NATIVE_RECEIPT.json"])
    curves = [json.loads(line) for line in raw["results/TRAINING_CURVES.jsonl"].splitlines()]
    assert len(curves) == 9216 and len(fits) == p["expected_fits"] == 192
    assert result["native"] == receipts and p["expected_native_calls"] == 18432
    streams, traces, cursors = {}, {}, {}
    for optimizer, receipt in receipts.items():
        data = raw["results/NATIVE_CALLS." + optimizer + ".jsonl"]
        streams[optimizer] = [json.loads(line) for line in data.splitlines()]
        traces[optimizer], cursors[optimizer] = hashlib.sha256(), 0
        assert len(streams[optimizer]) == 18432 and receipt["calls"] == 9216
        assert receipt["mismatches"] == 0 and receipt["image_sha256"] == p["native_image_sha256"]
        journal = receipt["journal"]
        assert journal["bytes"] == len(data) and journal["sha256"] == digest(data)
        assert journal["all_intents_completed"] and journal["intent_sequences"] == journal["validated_return_sequences"] == 9216
    chains, iterations, counters, norms = {}, {}, {}, {}
    previous_clock = -1
    normalized_squared_min, normalized_squared_max = None, None
    for row in curves:
        optimizer = row["optimizer"]
        key = (row["seed"], optimizer, row["method"])
        before = chains.get(key, [0, 0])
        assert row["parameters_q32"] == before and row["iteration"] == iterations.get(key, 0)
        gradient = row["gradient"]
        norm = math.hypot(*gradient)
        assert norm == row["gradient_l2"]
        controlled = gradient if optimizer == "raw" else ([v / norm for v in gradient] if norm else [0.0, 0.0])
        assert controlled == row["controlled_gradient"] and row["native_wrapper_input"] == [-g for g in controlled]
        rate = p["optimizers"][optimizer]["learning_rate_q32"]
        assert rate == row["learning_rate_q32"]
        clipped = 0
        for coordinate in range(2):
            index = cursors[optimizer]
            intent, returned = streams[optimizer][2 * index:2 * index + 2]
            assert intent["sequence"] == returned["sequence"] == index + 1
            assert intent["phase"] == "intent" and returned["phase"] == "returned"
            assert previous_clock <= intent["monotonic_ns"] <= returned["monotonic_ns"]
            previous_clock = returned["monotonic_ns"]
            args = [round(-controlled[coordinate] * S), -S, rate, S,
                    -p["delta_bound_q32"], p["delta_bound_q32"]]
            assert intent["arguments"] == args and intent["input_gradient"] == -controlled[coordinate]
            assert all(type(a) is int and MIN <= a <= MAX for a in args)
            delta, unclipped = native_delta(args)
            assert delta == intent["expected"] == returned["value"] == row["native_delta_q32"][coordinate]
            clipped += delta != unclipped
            traces[optimizer].update((json.dumps([args, delta], separators=(",", ":")) + "\n").encode())
            cursors[optimizer] += 1
        bound = p["parameter_bound_q32"]
        after = [max(-bound, min(bound, before[i] + row["native_delta_q32"][i])) for i in range(2)]
        projected = sum(after[i] != before[i] + row["native_delta_q32"][i] for i in range(2))
        actual = [(after[i] - before[i]) / S for i in range(2)]
        step = math.hypot(*actual)
        assert after == row["next_parameters_q32"] and step == row["actual_step_l2"]
        assert clipped == row["delta_clipped_components"] and projected == row["parameter_projected_components"]
        if optimizer == "l2_normalized":
            assert clipped == projected == 0
            squared = sum(v * v for v in row["native_delta_q32"])
            tolerance = p["step_norm_tolerance_q32_units"]
            lo, hi = (max(0, rate - tolerance), rate + tolerance) if norm else (0, 0)
            assert lo * lo <= squared <= hi * hi
            normalized_squared_min = squared if normalized_squared_min is None else min(normalized_squared_min, squared)
            normalized_squared_max = squared if normalized_squared_max is None else max(normalized_squared_max, squared)
        dot = sum(gradient[i] * row["reference_gradient"][i] for i in range(2))
        actual_dot = sum(actual[i] * row["reference_gradient"][i] for i in range(2))
        assert dot == row["gradient_dot_reference"] and actual_dot == row["reference_dot_actual_update"]
        close(row["same_point_first_order_optimum_at_actual_step_norm"], math.hypot(*row["reference_gradient"]) * step)
        count = counters.setdefault(key, {k: 0 for k in ("wrong_directions", "adverse_updates", "delta_clipped_components", "parameter_projected_components", "zero_gradients")})
        for name, increment in (("wrong_directions", dot < 0), ("adverse_updates", actual_dot < 0), ("delta_clipped_components", clipped), ("parameter_projected_components", projected), ("zero_gradients", norm == 0)):
            count[name] += increment
        chains[key], iterations[key] = after, row["iteration"] + 1
        norms.setdefault(key, []).append(step)
    expected_keys = {(seed, optimizer, method) for seed in p["replicate_seeds"] for optimizer in p["optimizer_order"] for method in p["methods"]}
    assert set(chains) == expected_keys and all(n == p["iterations"] for n in iterations.values())
    assert sum(cursors.values()) == 18432
    for optimizer in receipts:
        assert cursors[optimizer] == receipts[optimizer]["calls"]
        assert traces[optimizer].hexdigest() == receipts[optimizer]["trace_sha256"]
    fitted = {(f["seed"], f["optimizer"], f["method"]): f for f in fits}
    assert set(fitted) == expected_keys and len(fitted) == len(fits)
    for key, fit in fitted.items():
        assert fit["parameters_q32"] == chains[key] and fit["parameters"] == [v / S for v in chains[key]]
        assert fit["counts"] == counters[key]
        for name, value in (("min", min(norms[key])), ("max", max(norms[key])), ("mean", statistics.mean(norms[key]))):
            assert fit["actual_step_l2"][name] == value
    assessment = json.loads(raw["results/ASSESSMENT_INPUTS.json"])
    assert {int(k) for k in assessment} == set(p["replicate_seeds"])
    score_residuals = []
    rows = result["families"]
    assert [r["seed"] for r in rows] == p["replicate_seeds"]
    for row in rows:
        worlds = assessment[str(row["seed"])]
        assert len(worlds) == p["assessment_worlds"]
        initial = statistics.mean(objective((0, 0), world, p["horizon"]) for world in worlds)
        score_residuals.append(abs(initial - row["initial_ndu"]))
        for optimizer in p["optimizer_order"]:
            for method in p["methods"]:
                fit = fitted[(row["seed"], optimizer, method)]
                value = statistics.mean(objective(fit["parameters"], world, p["horizon"]) for world in worlds)
                report = row["scores"][optimizer][method]
                score_residuals.extend((abs(value - report["ndu"]), abs(value - initial - report["gain_over_initial"])))
    assert max(score_residuals) < 1e-12
    comparison_residuals = []
    for optimizer in p["optimizer_order"]:
        for method in p["methods"]:
            gains = [r["scores"][optimizer][method]["gain_over_initial"] for r in rows]
            summary = result["methods"][optimizer][method]
            close(summary["mean_assessment_ndu"], statistics.mean(r["scores"][optimizer][method]["ndu"] for r in rows))
            close(summary["mean_gain_over_initial"], statistics.mean(gains))
            assert summary["improved_families"] == sum(g > 0 for g in gains)
            assert summary["worsened_families"] == sum(g < 0 for g in gains)
            assert summary["worst_gain_over_initial"] == min(gains)
            assert summary["counts"] == {k: sum(counters[(s, optimizer, method)][k] for s in p["replicate_seeds"]) for k in summary["counts"]}
            if method != "recursive":
                computed = paired(rows, optimizer, method, p["bootstrap"])
                for field, value in computed.items():
                    expected = result["paired_comparisons"][optimizer][method][field]
                    for a, b in zip(value if isinstance(value, list) else [value], expected if isinstance(expected, list) else [expected]):
                        close(a, b); comparison_residuals.append(abs(a - b))
    assert result["primary_endpoint"] == result["paired_comparisons"]["l2_normalized"]["unit"]
    record = {"schema": "hepta.cell.T5.independent-record-audit.v1", "passed": True,
        "archive_sha256": digest(archive.read_bytes()), "archive_bytes": archive.stat().st_size,
        "manifest_members_verified": len(manifest), "frozen_source_files_verified": len(lock["files"]),
        "native_calls_reconstructed": sum(cursors.values()), "calls_by_optimizer": cursors,
        "journal_order_and_all_returns_verified": True, "curve_rows": len(curves), "parameter_chains": len(chains),
        "normalized_steps_checked": sum(len(v) for k, v in norms.items() if k[1] == "l2_normalized"),
        "normalized_actual_squared_q32_range": [normalized_squared_min, normalized_squared_max],
        "maximum_independent_score_residual": max(score_residuals),
        "all_six_paired_bootstrap_summaries_verified": True,
        "maximum_paired_summary_residual": max(comparison_residuals),
        "colab_collection_and_owned_release_confirmed": True,
        "native_reexecution_performed": False, "training_rerun_performed": False,
        "independent_gradient_recomputation_performed": False,
        "audit_cpu_seconds": time.process_time() - start_cpu, "audit_wall_seconds": time.perf_counter() - start_wall,
        "audit_source_sha256": digest(Path(__file__).read_bytes())}
    with destination.open("x") as out:
        json.dump(record, out, sort_keys=True, indent=2); out.write("\n")
    print(json.dumps(record, sort_keys=True, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
