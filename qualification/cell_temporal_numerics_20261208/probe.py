"""Fixed probes of the actual source, with an independent scalar oracle."""

import hashlib
import importlib.util
import json
import math
import platform
import sys
import time
import warnings
from pathlib import Path

import numpy as np


def main():
    root = Path(__file__).resolve().parent
    source = root / "repo/scripts/hepta_pred1/models.py"
    spec = importlib.util.spec_from_file_location("pred1_actual_numerical_probe", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model_class, model_kind = module.Model, "single_step"
    if len(sys.argv) > 2 and sys.argv[2] == "cfc":
        sys.path.insert(0, str(root / "repo/scripts"))
        from hepta_cells.cfc import CfCModel

        model_class, model_kind = CfCModel, "cfc"
        source = root / "repo/scripts/hepta_cells/cfc.py"
    started = time.perf_counter()
    plan = json.loads((root / "PLAN.json").read_text())
    rows = []
    for index, case in enumerate(plan["fixed_probes"]):
        size = len(case["weights"]) if case["weights"] else 1
        model = model_class(model_kind, 1, 1, 2, 1, 20261208)
        for parameter in model.params.values():
            parameter.fill(0.0)
        model.params["by"][:] = case["logits"]
        x, action = np.zeros((size, 1, 1)), np.zeros((size, 1))
        allowed = np.tile(case["allowed"], (size, 1))
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            loss, gradients = model.loss_and_grads(
                x, action, allowed, sample_weights=case["weights"]
            )
        margin = case["logits"][0] - case["logits"][1]
        q = math.exp(-math.log1p(math.exp(margin)))
        expected_loss = math.log1p(math.exp(-margin))
        expected_gradient = [-q, q]
        observed_gradient = gradients["by"].tolist()
        rows.append(
            {
                "probe": index,
                "input": case,
                "loss": loss,
                "expected_loss": expected_loss,
                "bias_gradient": observed_gradient,
                "expected_bias_gradient": expected_gradient,
                "gradient_sum": float(gradients["by"].sum()),
                "loss_relative_match_1e_12": math.isclose(
                    loss, expected_loss, rel_tol=1e-12, abs_tol=0.0
                ),
                "gradient_relative_match_1e_12": all(
                    math.isclose(a, b, rel_tol=1e-12, abs_tol=0.0)
                    for a, b in zip(observed_gradient, expected_gradient)
                ),
                "warnings": [str(row.message) for row in captured],
            }
        )
    result = {
        "schema": "hepta.pred1.coarsened-nll-fixed-probes.v1",
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "model_class": model_class.__name__,
        "pred1_dependency_sha256": hashlib.sha256(
            (root / "repo/scripts/hepta_pred1/models.py").read_bytes()
        ).hexdigest(),
        "probe_runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "plan_sha256": hashlib.sha256((root / "PLAN.json").read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "wall_seconds": time.perf_counter() - started,
        "model_constructions": 3,
        "loss_and_grads_calls": 3,
        "forward_calls": 3,
        "fit_steps": 0,
        "probes": rows,
    }
    target = root / "evidence" / sys.argv[1]
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
