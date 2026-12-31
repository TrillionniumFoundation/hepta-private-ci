"""Full coupled trajectory and loss derivatives after both feature gauges."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location("phase_feature_chart_verified", HERE / "feature_chart.py")
M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(M)


def qualify():
    start = time.monotonic()
    adapter = M.FeaturePhaseNetwork(segment_duration=.6, rtol=5e-10, atol=5e-12)
    raw = np.array([[.0821, .0188, .235, .588, .28, .0106, .98, 6.465, 61.18],
                    [.0785, .021, .2225, .608, .262, .0104, 1.03, 6.3, 62.18]])
    eta, _ = adapter.chart.from_theta(raw, with_jacobian=True)
    eta_time = adapter.network.chart.from_theta(raw)
    inputs = np.array([-.3, .55, .12, -.42])
    target = np.array([[-.02, .015], [-.015, .012], [-.01, .009], [-.004, .006]])
    baseline = adapter.network.loss(eta_time, inputs, target, gradient=True)
    actual = adapter.loss(eta, inputs, target, gradient=True)
    scales = M.FEATURE.PF.SCALES[M.FEATURE.SELECTED] / adapter.chart.scale
    analytic = actual["gradient"] * scales
    comparisons = []
    for step in (1e-4, 3e-5):
        numeric = np.zeros_like(eta)
        for index in np.ndindex(eta.shape):
            perturbation = np.zeros_like(eta)
            perturbation[index] = step * scales[index[-1]]
            numeric[index] = (adapter.loss(eta + perturbation, inputs, target)["loss"]
                              - adapter.loss(eta - perturbation, inputs, target)["loss"]) / (2 * step)
        error = numeric - analytic
        comparisons.append(dict(step=step, max_abs_error=float(np.max(np.abs(error))),
                                relative_l2_error=float(np.linalg.norm(error) / np.linalg.norm(analytic))))
    prediction_error = float(np.max(np.abs(actual["prediction"] - baseline["prediction"])))
    state_error = float(np.max(np.abs(actual["states"] - baseline["states"])))
    initial_error = float(np.max(np.abs(actual["initial_gradient"] - baseline["initial_gradient"])))
    input_error = float(np.max(np.abs(actual["input_gradient"] - baseline["input_gradient"])))
    sensitivity_gradient = np.einsum("ti,tij->j", (actual["prediction"] - target) / target.size,
                                     actual["sensitivities"][:, 2:])[:14].reshape(2, 7)
    rejected = False
    try:
        adapter.loss(eta, inputs, target.astype(complex) + 1j)
    except ValueError:
        rejected = True
    checks = dict(full_trajectory_preserved=state_error < 2e-10,
                  full_prediction_preserved=prediction_error < 2e-10,
                  all_14_scaled_gradients_nonzero=bool(np.min(np.abs(analytic)) > 1e-12),
                  two_full_loss_fd_steps=max(row["relative_l2_error"] for row in comparisons) < 3e-6,
                  initial_gradient_preserved=initial_error < 2e-10,
                  input_gradient_preserved=input_error < 2e-10,
                  sensitivity_column_contract=actual["sensitivities"].shape == (len(inputs), 4, 14 + len(inputs) + 4),
                  sensitivity_and_loss_pullbacks_agree=bool(np.max(np.abs(sensitivity_gradient - actual["gradient"])) < 1e-13),
                  whole_asset_chart_is_admitted=bool(np.min(actual["guaranteed_log_distance_lower_bounds"]) > .01),
                  complex_target_rejected=rejected)
    sources = (HERE / "feature_chart.py", HERE / "verify_feature_chart.py", HERE / "model.py", M.FEATURE_SOURCE,
               M.FEATURE.SOURCE, M.FEATURE.TIME.FLOW_SOURCE, M.FEATURE.PF.SOURCE)
    return dict(scope="Seven coordinates per layer through the actual coupled forced ODE; no autonomous Hopf or global identifiability claim",
                environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
                source_sha256={str(p.relative_to(HERE.parents[2])): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
                raw_parameters=raw.tolist(), coordinates=eta.tolist(), inputs=inputs.tolist(), target=target.tolist(),
                canonical_theta=actual["canonical_theta"].tolist(), scaled_gradients=analytic.tolist(),
                prediction_max_abs_error=prediction_error, trajectory_max_abs_error=state_error,
                initial_gradient_max_abs_error=initial_error, input_gradient_max_abs_error=input_error,
                finite_differences=comparisons, asset_chart_lower_bounds=actual["guaranteed_log_distance_lower_bounds"].tolist(),
                checks=checks, elapsed_seconds=time.monotonic() - start)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = qualify()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"checks": result["checks"], "elapsed_seconds": result["elapsed_seconds"]}))
    raise SystemExit(0 if all(result["checks"].values()) else 1)
