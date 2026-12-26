"""Inspect the pinned maze matrices; no solver, optimizer or private model inputs."""
import hashlib
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent


def main():
    identities = json.loads((ROOT / "AUTHOR_SOURCE_IDENTITIES.json").read_text())
    for item in identities:
        raw = (ROOT / "original" / item["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == item["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == item["Git_blob_sha1"]
    spec = importlib.util.spec_from_file_location("inspect_author_maze", ROOT / "original/weights/run_grid.py")
    author = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(author)
    weights = author.load()
    W1, W2, b1 = (weights[k] for k in ["L0.W1", "L0.W2", "L0.b1"])
    descriptions = [("wave", 0, 6), ("pointer_write", 6, 30),
                    ("pointer_cleanup", 30, 38), ("path_write", 38, 46),
                    ("buffer_cleanup", 46, 86)]
    blocks = []
    for name, lo, hi in descriptions:
        blocks.append({
            "name": name, "rows_half_open": [lo, hi],
            "W1_input_coordinates": np.where(np.any(W1[:, lo:hi] != 0, axis=1))[0].tolist(),
            "W2_output_coordinates": np.where(np.any(W2[lo:hi, :] != 0, axis=0))[0].tolist(),
            "W2_nonzero_count": int(np.count_nonzero(W2[lo:hi, :])),
            "copied_input_L1_preactivation_sensitivity": float(np.abs(W1[15:35, lo:hi]).sum(axis=0).max())})
    reset_pairs = []
    for lo, hi, coordinates in [(30, 38, range(10, 14)), (46, 86, range(15, 35))]:
        for row, coordinate in zip(range(lo, hi, 2), coordinates):
            e = np.zeros(35); e[coordinate] = 1
            assert np.array_equal(W1[:, row], e)
            assert np.array_equal(W1[:, row + 1], -e)
            assert np.array_equal(W2[row, :], -e)
            assert np.array_equal(W2[row + 1, :], e)
            assert b1[row] == b1[row + 1] == 0
            reset_pairs.append({"input_output_coordinate": coordinate, "MLP_rows": [row, row + 1]})
    predicate_pairs = []
    for lo, hi in [(0, 6), (6, 30), (38, 46)]:
        for row in range(lo, hi, 2):
            assert np.array_equal(W1[:, row], W1[:, row + 1])
            assert b1[row + 1] == b1[row] - 1
            assert np.array_equal(W2[row + 1, :], -W2[row, :])
            assert np.count_nonzero(W2[row, :]) == 1
            assert W2[row, np.nonzero(W2[row, :])[0][0]] == 1
            predicate_pairs.append({"rows": [row, row + 1],
                                    "bias_first": float(b1[row]),
                                    "copied_L1": float(np.abs(W1[15:35, row]).sum())})
    assert not np.any(W2[:46, 15:35])
    assert not np.any(weights["L0.b2"])
    record = {
        "schema": "heptatrader.wsp.looped_maze.reset_circuit_inspection.v1",
        "at_utc": datetime.now(timezone.utc).isoformat(),
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "author_commit": "ced6af4f31c0d603ac51f739b59ab1c23e9a724b",
        "blocks": blocks, "exact_reset_pairs": reset_pairs,
        "exact_clipped_relu_pairs": predicate_pairs,
        "buffer_only_modified_by_reset_rows_in_MLP": True,
        "MLP_output_bias_is_zero": True,
        "copied_noise_sufficient_bound": {
            "max_coefficient_L1": 8,
            "assumed_boolean_preactivation_margin": "1/2 outside the [0,1] transition interval",
            "strict_total_copy_error_per_coordinate": "epsilon < 1/16",
            "scope": "Exact real arithmetic, exact other Boolean state and parameters; includes attention-copy error and injected copy error together",
            "not_claimed": "Arbitrary weight error, persistent-state noise, F32 rounding or corrupted position lookup"},
        "full_maze_solver_calls": 0, "optimizer_updates": 0,
        "private_Pocket4_inputs_read": 0}
    output = ROOT / "RESET_CIRCUIT_INSPECTION.json"
    output.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"file": output.name, "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
                      "reset_pairs": len(reset_pairs), "predicate_pairs": len(predicate_pairs),
                      "full_maze_solver_calls": 0}))


if __name__ == "__main__":
    main()
