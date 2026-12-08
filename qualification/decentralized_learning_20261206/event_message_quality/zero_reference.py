"""Post-hoc, read-only zero-predictor reference; no new samples or model work."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    for path in sorted(args.fresh.glob("*_data.npz")):
        with np.load(path, allow_pickle=False) as data:
            target, query = data["y"], data["query"]
            assert set(np.unique(query)) == {-1, 1}
            # Same branch convention as the sealed sample() and engine.metrics().
            a, b = query == -1, query == 1
            error = np.square(target)
            rows.append({
                "data": path.name,
                "data_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "zero_predictor_mse": float(error.mean()),
                "zero_predictor_a_mse": float(error[a].mean()),
                "zero_predictor_b_mse": float(error[b].mean()),
            })
    assert len(rows) == 12
    result = {
        "schema": "hepta.event-message-quality.zero-reference.v1",
        "phase": "post-hoc-read-only-diagnostic",
        "added_fits": 0, "added_forwards": 0,
        "affects_selection_or_gates": False,
        "branch_convention": {"a": -1, "b": 1},
        "population_reference": {"wide": 1 / 3, "late": .75},
        "correction": "The first ad-hoc diagnostic reversed A/B labels. Its unchanged overall zero-MSE values and original file are preserved separately. This script uses the original study convention; no study result or gate changed.",
        "rows": rows,
    }
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"data_files": len(rows), "added_fits": 0, "added_forwards": 0}))


if __name__ == "__main__":
    main()
