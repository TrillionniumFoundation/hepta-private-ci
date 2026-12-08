"""Probe actual semantic objective with fixed analytic controls, no training."""

import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np


def main():
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root / "repo/scripts"))
    from hepta_cells.semantic import LocalObjective

    plan = json.loads((root / "PLAN.json").read_text())
    started = time.perf_counter()
    rows = []
    for case in plan["cases"]:
        logits = case["logits"]
        target = case["target"]
        weights = [math.exp(x - logits[target]) if i != target else 0.0 for i, x in enumerate(logits)]
        mass = math.fsum(weights)
        expected_loss = math.log1p(mass)
        expected_gradient = [x / (1.0 + mass) for x in weights]
        expected_gradient[target] = -mass / (1.0 + mass)
        objective = LocalObjective("cross_entropy", len(logits), "fixed-scalar-oracle")
        loss, gradient = objective.loss_and_gradient(np.array([logits]), np.array([target]))
        rows.append({"input": case, "loss": loss, "expected_loss": expected_loss,
                     "gradient": gradient[0].tolist(), "expected_gradient": expected_gradient,
                     "loss_match": math.isclose(loss, expected_loss, rel_tol=1e-12, abs_tol=0),
                     "gradient_match": all(math.isclose(a, b, rel_tol=1e-12, abs_tol=0) for a, b in zip(gradient[0], expected_gradient))})
    source = root / "repo/scripts/hepta_cells/semantic.py"
    result = {"schema": "hepta.semantic-cross-entropy-fixed-probes.v1", "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
              "plan_sha256": hashlib.sha256((root / "PLAN.json").read_bytes()).hexdigest(), "python": platform.python_version(), "numpy": np.__version__,
              "loss_and_gradient_calls": len(rows), "training_calls": 0, "model_provider_calls": 0,
              "wall_seconds": time.perf_counter() - started, "results": rows}
    (root / "evidence" / sys.argv[1]).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
