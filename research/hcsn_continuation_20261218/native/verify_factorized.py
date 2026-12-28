"""Recompute frozen factorized-run checks from collected arrays, without Torch."""

import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def verify():
    frozen = json.loads((HERE / "factorized_freeze_v1.json").read_text())
    lifecycle = json.loads((HERE / "factorized_collection_v1.json").read_text())
    directory = HERE / "factorized_v1_artifacts"
    for artifact in lifecycle["downloaded_artifacts"]:
        data = (directory / artifact["name"]).read_bytes()
        assert len(data) == artifact["bytes"]
        assert hashlib.sha256(data).hexdigest() == artifact["sha256"]
    result = json.loads((directory / "factorized_results.json").read_text())
    payload_path = HERE.parent / "causal_network/factorized_run_v1/payload.json"
    payload = json.loads(payload_path.read_text())
    payload_hash = payload.pop("payload_sha256")
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(canonical).hexdigest() == payload_hash
    assert payload_hash == frozen["embedded_scientific_payload_sha256"] == result["payload_sha256"]
    protocol = payload["factorized_protocol"]
    assert result["protocol"] == protocol
    assert result["source_hashes"] == payload["source_hashes"]
    assert result["status"] == "complete" and result["passed"] and result["failure"] is None
    assert "T4" in result["environment"]["device"]
    assert result["environment"]["cpu_threads"] == protocol["cpu_threads"]
    assert lifecycle["state"] == "COLLECTED"
    assert lifecycle["collection_identity_verified"]
    assert lifecycle["cloud_process"]["submit_attempts"] == 1
    assert lifecycle["cloud_process"]["cloud_execution_stopped"]
    assert lifecycle["release"]["phase"] == "released"
    assert lifecycle["source_sha256"] == frozen["source_sha256"]
    expected = set()
    suffixes = ["gradient", "intensity", "boundary", "terminal_density", "terminal_queue",
                "terminal_count", "terminal_boundary", "split_outputs", "split_gradient",
                "batch_intensity", "batch_parameter_gradient", "batch_input_gradient"]
    for steps in protocol["case_steps"]:
        for device in protocol["devices"]:
            for backend in ["dense", "factorized"]:
                expected.update(f"{backend}_{device}_{steps}_{suffix}" for suffix in suffixes)
            expected.update(f"warm_{device}_{steps}_{field}" for field in [
                "outputs", "vector_gradient", "density_gradient", "queue_gradient",
                "count_gradient", "boundary_gradient",
            ])
    guards = {"guard_factor_exponent", "guard_noninteger_delay"}
    guards.update(f"guard_warm_{kind}" for kind in ["shape", "dtype", "nonfinite", "negative", "fixed_padding"])
    timing_names = {f"timing_{steps}_{batch}" for steps in protocol["case_steps"]
                    for batch in protocol["timing_batches"]}
    rows = result["records"]
    assert len(rows) == protocol["expected_records"] == 133
    assert len({row["name"] for row in rows}) == len(rows)
    assert {row["name"] for row in rows} == expected | guards | timing_names
    maximum_gradient_error, maximum_value_error = 0.0, 0.0
    timings = []
    with np.load(directory / "factorized_arrays.npz", allow_pickle=False) as arrays:
        assert all(np.isfinite(arrays[key]).all() for key in arrays.files)
        for row in rows:
            name = row["name"]
            assert row["passed"]
            if name in guards:
                assert row["rejection"] == "ValueError" and row["message"]
                continue
            if name in timing_names:
                continue
            actual, reference = arrays[name + "_actual"], arrays[name + "_expected"]
            assert actual.shape == reference.shape
            assert actual.dtype == reference.dtype == np.dtype("float64")
            gradient = name.endswith("gradient")
            assert row["gradient"] == gradient
            prefix = "gradient" if gradient else "value"
            error = np.abs(actual - reference)
            allowed = protocol[prefix + "_atol"] + protocol[prefix + "_rtol"] * np.abs(reference)
            assert np.all(error <= allowed)
            assert float(error.max()) == row["maximum_error"]
            if gradient:
                maximum_gradient_error = max(maximum_gradient_error, float(error.max()))
            else:
                maximum_value_error = max(maximum_value_error, float(error.max()))
        oracle_bound_records = 0
        for steps in protocol["case_steps"]:
            oracle, batch = payload["oracles"][str(steps)], payload["batches"][str(steps)]
            fixed = {"gradient": oracle["gradient"], "split_gradient": oracle["gradient"],
                     "intensity": oracle["intensity"], "boundary": oracle["boundary"],
                     "batch_intensity": batch["intensity"],
                     "batch_parameter_gradient": batch["shared_gradient"],
                     "batch_input_gradient": batch["input_gradient"]}
            for field in ["density", "queue", "count", "boundary"]:
                fixed["terminal_" + field] = [state[field] for state in oracle["terminal"]]
            for device in protocol["devices"]:
                for backend in ["dense", "factorized"]:
                    tag = f"{backend}_{device}_{steps}"
                    for suffix, saved in fixed.items():
                        assert np.array_equal(arrays[tag + "_" + suffix + "_expected"], np.asarray(saved))
                        oracle_bound_records += 1
                    assert arrays[tag + "_gradient_actual"].shape == (24 + 2 * steps,)
                    assert arrays[tag + "_batch_parameter_gradient_actual"].shape == (24,)
                    assert arrays[tag + "_batch_input_gradient_actual"].shape == (3, steps, 2)
        for row in rows:
            if row["name"] not in timing_names:
                continue
            name = row["name"]
            repeated = protocol["timing_repeats"]
            seconds, gradient_arrays, loss_arrays, memory = {}, {}, {}, {}
            for backend in ["dense", "factorized"]:
                prefix = name + "_" + backend + "_"
                seconds[backend] = arrays[prefix + "seconds"]
                gradient_arrays[backend] = arrays[prefix + "gradient"]
                loss_arrays[backend] = arrays[prefix + "loss"]
                memory[backend] = arrays[prefix + "memory"]
                assert seconds[backend].shape == (repeated,) and np.all(seconds[backend] > 0)
                assert gradient_arrays[backend].shape[0] == repeated
                assert loss_arrays[backend].shape == (repeated,)
                assert memory[backend].shape == (repeated, 4)
                assert np.all(memory[backend] >= 0)
                assert np.array_equal(memory[backend][:, 2], memory[backend][:, 1] - memory[backend][:, 0])
                assert np.all(memory[backend][:, 3] >= memory[backend][:, 1])
                saved = row["records"][backend]
                assert len(saved) == repeated
                assert np.array_equal(seconds[backend], [sample["seconds"] for sample in saved])
                assert np.array_equal(memory[backend], [[sample[key] for key in [
                    "baseline_allocated_bytes", "peak_allocated_bytes", "incremental_peak_bytes", "reserved_bytes"
                ]] for sample in saved])
            gradient_error = np.abs(gradient_arrays["dense"] - gradient_arrays["factorized"])
            gradient_allowed = protocol["gradient_atol"] + protocol["gradient_rtol"] * np.abs(gradient_arrays["dense"])
            loss_error = np.abs(loss_arrays["dense"] - loss_arrays["factorized"])
            loss_allowed = protocol["value_atol"] + protocol["value_rtol"] * np.abs(loss_arrays["dense"])
            assert np.all(gradient_error <= gradient_allowed) and np.all(loss_error <= loss_allowed)
            assert float(gradient_error.max()) == row["maximum_gradient_error"]
            ratio = seconds["dense"] / seconds["factorized"]
            assert np.array_equal(ratio, row["paired_dense_over_factorized"])
            assert float(np.median(ratio)) == row["median_paired_ratio"]
            timings.append({
                "name": name, "paired_repeats": repeated,
                "dense_median_seconds": float(np.median(seconds["dense"])),
                "factorized_median_seconds": float(np.median(seconds["factorized"])),
                "median_paired_dense_over_factorized": float(np.median(ratio)),
                "maximum_gradient_error": float(gradient_error.max()),
                "memory_medians": {backend: dict(zip([
                    "baseline_allocated_bytes", "peak_allocated_bytes", "incremental_peak_bytes", "reserved_bytes"
                ], np.median(memory[backend], axis=0).tolist())) for backend in memory},
            })
    return {
        "schema": "hcsn.factorized.independent-recompute.v1", "passed": True,
        "records": len(rows), "numerical_records": len(expected), "domain_guards": len(guards),
        "oracle_expected_arrays_bound_to_frozen_payload": oracle_bound_records,
        "maximum_absolute_gradient_error": maximum_gradient_error,
        "maximum_absolute_value_error": maximum_value_error,
        "timings": timings, "environment": result["environment"],
        "scientific_elapsed_seconds": result["elapsed_seconds"],
        "new_scientific_execution": False,
        "qualification": "Saved raw arrays, independent retained oracle identities, complete expected record set, paired times and allocated-memory accounting; no training-quality claim",
        "verifier_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
