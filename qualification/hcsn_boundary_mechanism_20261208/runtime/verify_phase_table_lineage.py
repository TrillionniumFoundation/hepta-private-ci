"""Regenerate the main phase fixture's entire two-channel price table.

The archived producer files are exact GitHub blobs at bba0205d... . This check
uses the archived native_contract.py rather than a new implementation and
reproduces gpu_pen/build.py's sampling and normalization. It proves byte-level
lineage of this fixture, not independent correctness of the financial formulas.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def main() -> None:
    lineage = json.loads((HERE / "TABLE_SOURCE_LINEAGE.json").read_text())
    for row in lineage["sources"]:
        value = (HERE / row["local_snapshot"]).read_bytes()
        assert len(value) == row["bytes"]
        assert hashlib.sha256(value).hexdigest() == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(value)).encode() + b"\0" + value).hexdigest() == row["git_blob"]
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(HERE / "lineage"))
    from native_contract import RolloverCell
    cell = RolloverCell()
    margins = np.linspace(0, 0.65, 1025)
    equity = np.array([cell.equity(value) for value in margins])
    credit = np.array([cell.amortized + cell.terminal - cell.bond(value) for value in margins])
    regenerated = np.column_stack([
        (equity - equity[0]) / (equity[-1] - equity[0]),
        (credit - credit[-1]) / (credit[0] - credit[-1]),
    ]).astype("<f4")
    model = (REPO / "codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin").read_bytes()
    assert len(model) == 10664 and model[:8] == b"HCSNPD01"
    model_sha = hashlib.sha256(model).hexdigest()
    assert model_sha == "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74"
    frozen = np.frombuffer(model[8:], dtype="<f4")[4:2054].reshape(1025, 2)
    bitwise_equal = regenerated.tobytes() == frozen.tobytes()
    report = {
        "commit": lineage["source_commit"], "main_pin": lineage["main_pin"],
        "model_sha256": model_sha, "shape": list(frozen.shape),
        "boundary": cell.boundary,
        "equity_gradient_at_small_margin": cell.equity_gradient(1e-8),
        "normalized_table_regeneration_bitwise_equal": bitwise_equal,
        "max_abs": float(np.max(np.abs(regenerated.astype(float) - frozen.astype(float)))),
        "regenerated_table_sha256": hashlib.sha256(regenerated.tobytes()).hexdigest(),
        "frozen_table_sha256": hashlib.sha256(frozen.tobytes()).hexdigest(),
        "scope": "Numerical table lineage verification, not a new PDE proof.",
    }
    assert bitwise_equal, report
    (HERE / "TABLE_REGENERATION.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
