"""Independently recompute frozen CPU/CUDA parity from collected raw arrays."""

import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def verify():
    receipt = json.loads((HERE / "cloud_collection_v2.json").read_text())
    assert receipt["state"] == "COLLECTED"
    assert receipt["cloud_process"]["submit_attempts"] == 1
    assert receipt["cloud_process"]["cloud_execution_stopped"]
    assert receipt["release"]["phase"] == "released"
    assert receipt["release"]["owned_runtime"]
    for item in receipt["downloaded_artifacts"]:
        data = (HERE / item["local_path"]).read_bytes()
        assert len(data) == item["bytes"]
        assert hashlib.sha256(data).hexdigest() == item["sha256"]
    directory = HERE / "cloud_v2_artifacts"
    result = json.loads((directory / "hcsn_gpu_results.json").read_text())
    assert result["status"] == "complete" and result["passed"]
    assert result["failure"] is None
    assert result["payload_sha256"] == receipt["payload_sha256"]
    assert result["protocol"]["allocation_limit_seconds"] == 600
    assert result["protocol"]["deadline_seconds"] == 480
    assert "T4" in result["environment"]["device"]
    expected = set()
    suffixes = ["gradient", "intensity", "boundary", "terminal_density",
                "terminal_queue", "terminal_count", "terminal_boundary",
                "split_gradient", "batch_intensity", "batch_parameter_gradient",
                "batch_input_gradient"]
    for device in ("cpu", "cuda"):
        for steps in result["protocol"]["case_steps"]:
            expected.update(f"{device}_{steps}_{suffix}" for suffix in suffixes)
    names = [item["name"] for item in result["records"]]
    assert len(names) == len(set(names))
    actual = {name for name in names if not name.startswith("timing_")}
    assert actual == expected and len(actual) == 44
    gradient_error, value_error, checked = 0.0, 0.0, 0
    with np.load(directory / "hcsn_gpu_arrays.npz", allow_pickle=False) as arrays:
        for record in result["records"]:
            name = record["name"]
            assert record["passed"]
            if name.startswith("timing_"):
                continue
            observed, reference = arrays[name + "_actual"], arrays[name + "_expected"]
            assert observed.shape == reference.shape
            assert observed.dtype == reference.dtype == np.dtype("float64")
            assert np.isfinite(observed).all() and np.isfinite(reference).all()
            gradient = "gradient" in name
            prefix = "gradient" if gradient else "value"
            error = np.abs(observed - reference)
            allowed = result["protocol"][prefix + "_atol"]
            allowed += result["protocol"][prefix + "_rtol"] * np.abs(reference)
            assert np.all(error <= allowed)
            maximum = float(error.max())
            assert maximum == record["maximum_error"]
            if gradient:
                gradient_error = max(gradient_error, maximum)
            else:
                value_error = max(value_error, maximum)
            checked += 1
    timings = []
    expected_timings = {
        f"timing_{steps}_{batch}"
        for steps in result["protocol"]["case_steps"]
        for batch in result["protocol"]["timing_batches"]
    }
    assert {name for name in names if name.startswith("timing_")} == expected_timings
    for record in result["records"]:
        if not record["name"].startswith("timing_"):
            continue
        assert all(len(values) == result["protocol"]["timing_repeats"]
                   for values in record["seconds"].values())
        assert all(np.isfinite(values).all() and np.all(np.asarray(values) > 0)
                   for values in record["seconds"].values())
        cpu = float(np.median(record["seconds"]["cpu"]))
        cuda = float(np.median(record["seconds"]["cuda"]))
        assert cpu / cuda == record["median_cpu_over_cuda"]
        timings.append({"name": record["name"], "cpu_median_seconds": cpu,
                        "cuda_median_seconds": cuda, "cpu_over_cuda": cpu / cuda,
                        "cuda_peak_allocated_bytes": record["cuda_peak_allocated_bytes"]})
    return {"schema": "hcsn.cloud.independent-recompute.v1", "passed": True,
            "parity_records": checked, "maximum_absolute_gradient_error": gradient_error,
            "maximum_absolute_value_error": value_error, "timings": timings,
            "source": "Saved actual arrays, protocol, hashes and lifecycle receipts; no new cloud execution."}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
