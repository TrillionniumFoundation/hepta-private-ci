"""One synthetic interface check of all 21 frozen candidate implementations."""

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import time
from unittest.mock import patch

from experiment_common import HERE, file_sha256, np, write_json
from run_stage1 import run_seed


def main():
    started = time.perf_counter()
    protocol = json.loads((HERE / "PROTOCOL.json").read_text())
    output = HERE / ".synthetic_preflight"
    output.mkdir(exist_ok=True)
    rng = np.random.default_rng(9900261230)
    inputs = rng.uniform(size=(3400, 8, 8))
    labels = rng.integers(0, 10, size=2000)
    with patch("urllib.request.urlopen", side_effect=AssertionError("Synthetic integration cannot use the network")):
        with redirect_stdout(io.StringIO()):
            record = run_seed(8201, inputs, labels, protocol, output)
    report = json.loads((output / record["report"]).read_text())
    assert all(row["status"] == "ok" for row in report["candidates"])
    assert all(selected not in ("base", "supervised_refit_same_2000_labels")
               for selected in report["selected_ids"].values())
    bounded = [row for row in report["candidates"] if row["radius_used"] is not None]
    assert all(row["centered_update_norm"] <= row["radius_used"] + 1e-8 + 1e-9 * row["radius_used"] for row in bounded)
    with np.load(output / record["checkpoint"], allow_pickle=False) as archive:
        assert all(archive[row["head_key"]].shape == (10, 33) for row in report["candidates"])
    assert not (HERE / "cache").exists()
    result = {"input_kind": "synthetic uniform arrays and random categorical labels only",
        "synthetic_rng_seed": 9900261230, "all_candidate_interfaces_passed": len(report["candidates"]),
        "stored_budget_checks_passed": len(bounded), "selected_ids_obey_body_and_information_constraints": True,
        "checkpoint_loaded_without_pickle": True, "no_network_or_fashion_data_access": True,
        "protocol_sha256": file_sha256(HERE / "PROTOCOL.json"),
        "stable_solver_sha256": file_sha256(HERE / "frozen_solver/stable_transport.py"),
        "wall_seconds": time.perf_counter() - started,
        "scope": "Interface/serialization checks only; synthetic candidate quality is not Fashion-MNIST evidence and does not alter the frozen grid."}
    write_json(HERE / "integration_preflight.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
