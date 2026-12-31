"""Independent fields, normalization derivatives and a full recurrent loss."""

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
_SPEC = importlib.util.spec_from_file_location("feature_gauge_verified", HERE / "gauge.py")
G = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(G)


def shifted_coupon(theta, shift):
    """Finite equivalence, written separately from the canonicalizer."""
    theta = np.asarray(theta, dtype=float)
    b = G.HX.evaluate(theta, .3, coordinate="log_distance")[0][0]
    rate = theta[0] + theta[5]
    changed = theta.copy()
    changed[7] += shift
    changed[8] += shift / rate
    changed[3] += shift / (rate * b)
    changed[4] = 1 - (1 - theta[4]) * theta[7] / changed[7]
    G.TIME._admit(changed, "finite coupon shift")
    return changed


def field_spectra(theta, assets, chart):
    rows = [G.PF.financial_channels(theta, value)[1][:, :9] for value in assets]
    raw = np.concatenate(rows)
    time_scale = G.PF.SCALES[G.TIME.SELECTED]
    feature_scale = G.PF.SCALES[G.SELECTED]
    spectra = {
        "raw_nine": np.linalg.svd(raw * G.PF.SCALES, compute_uv=False),
        "time_only_eight": np.linalg.svd(raw[:, G.TIME.SELECTED] * time_scale, compute_uv=False),
        "feature_seven": np.linalg.svd(raw[:, G.SELECTED] * feature_scale, compute_uv=False),
    }
    return {key: {"singular_values": value.tolist(),
                  "numerical_rank_relative_1e_9": int(np.count_nonzero(value > 1e-9 * value[0])),
                  "largest_over_smallest": float(value[0] / value[-1])}
            for key, value in spectra.items()}


def qualify():
    start = time.monotonic()
    base = G.HX.BASE.copy()
    chart = G.FeatureChart()
    b = G.HX.evaluate(base, .3, coordinate="log_distance")[0][0]
    assets = b * np.exp(np.r_[1e-6, 1e-4, .001, np.linspace(.02, 1.2, 24)])
    finite = []
    for shift in (-.2, .17):
        candidate = shifted_coupon(base, shift)
        differences, debt_errors = [], []
        for asset in assets:
            original = G.HX.evaluate(base, asset, coordinate="asset")[0]
            changed = G.HX.evaluate(candidate, asset, coordinate="asset")[0]
            differences.append(float(np.max(np.abs(original[:4] - changed[:4]))))
            debt_errors.append(float(changed[4] - original[4] - shift / (base[6] * (base[0] + base[5]))))
        finite.append(dict(shift=shift, parameters=candidate.tolist(),
                           field_max_abs_error=max(differences),
                           debt_shift_max_abs_error=max(map(abs, debt_errors))))
    rate = base[0] + base[5]
    coupon_direction = np.array([0., 0., 0., 1 / (rate * b), (1 - base[4]) / base[7], 0., 0., 1., 1 / rate])
    time_direction = np.array([base[0], base[1], base[2] / 2, 0., 0., base[5], -base[6], base[7], 0.])
    null_errors = {}
    for name, direction in (("time", time_direction), ("coupon", coupon_direction)):
        null_errors[name] = max(float(np.max(np.abs(G.PF.financial_channels(base, asset)[1][:, :9] @ direction)))
                                for asset in assets)
    group_error = float(np.max(np.abs(shifted_coupon(shifted_coupon(base, -.2), .37) - shifted_coupon(base, .17))))
    inverse_error = float(np.max(np.abs(shifted_coupon(shifted_coupon(base, -.2), .2) - base)))

    raw = np.array([[.0821, .0188, .235, .588, .28, .0106, .98, 6.465, 61.18],
                    [.0785, .021, .2225, .608, .262, .0104, 1.03, 6.3, 62.18]])
    eta, normalizer_jac = chart.from_theta(raw, with_jacobian=True)
    canonical = chart.to_theta(eta)
    inputs = np.array([-.5, .3, -.2, .7, .1, -.6, .4, 0.])
    flow = G.FeatureFlow(flow=G.PF.ParameterFlow(dt=.27))
    original_prediction = flow.flow.prediction(flow.flow.forward(raw, inputs)["outputs"])
    target = original_prediction + .012 * np.sin(np.arange(24).reshape(8, 3) + .4)
    original = flow.flow.loss(raw, inputs, target, gradient=True)
    normalized = flow.loss(eta, inputs, target, gradient=True)
    scales = G.PF.SCALES[G.SELECTED] / chart.scale
    scaled_grad = normalized["gradient"] * scales
    finite_differences = []
    for step in (2e-4, 5e-5):
        numeric = np.zeros_like(eta)
        for index in np.ndindex(eta.shape):
            delta = np.zeros_like(eta)
            delta[index] = step * scales[index[-1]]
            numeric[index] = (flow.loss(eta + delta, inputs, target)["loss"]
                              - flow.loss(eta - delta, inputs, target)["loss"]) / (2 * step)
        error = np.abs(numeric - scaled_grad)
        finite_differences.append(dict(step=step, max_abs_error=float(error.max()),
                                       max_relative_error=float(np.max(error / np.maximum(np.abs(scaled_grad), 1e-12)))))
    reconstruction = np.einsum("...ij,...i->...j", normalizer_jac, normalized["gradient"])
    normalization_fd_error = 0.
    for layer in range(2):
        for index in range(9):
            delta = np.zeros_like(raw)
            delta[layer, index] = 2e-5 * G.PF.SCALES[index]
            derivative = (chart.from_theta(raw + delta)[layer] - chart.from_theta(raw - delta)[layer]) / (4e-5)
            analytic = normalizer_jac[layer, :, index] * G.PF.SCALES[index]
            normalization_fd_error = max(normalization_fd_error, float(np.max(np.abs(derivative - analytic))))

    rejections = []
    def reject(name, action):
        try:
            action()
        except ValueError as error:
            rejections.append(dict(name=name, passed=True, error=str(error)))
        else:
            rejections.append(dict(name=name, passed=False))
    reject("complex_reference_coupon", lambda: G.FeatureChart(coupon_ref=6.39 + 1j))
    reject("boolean_reference_coupon", lambda: G.FeatureChart(coupon_ref=True))
    reject("zero_reference_coupon", lambda: G.FeatureChart(coupon_ref=0.))
    reject("nonfinite_reference_coupon", lambda: G.FeatureChart(coupon_ref=np.inf))
    reject("complex_coordinates", lambda: chart.to_theta(eta.astype(complex) + 1j))
    reject("nonfinite_coordinates", lambda: chart.to_theta(eta * np.nan))
    bad = eta.copy()
    bad[0, 3] = 3.
    reject("canonical_box", lambda: chart.to_theta(bad))
    bad_raw = raw.copy()
    bad_raw[0, 7] = 100.
    reject("raw_box", lambda: chart.from_theta(bad_raw))

    spectra = {name: field_spectra(base, b * np.exp(points), chart)
               for name, points in (("narrow", np.linspace(.22, .38, 20)),
                                    ("wide", np.linspace(.03, 1.2, 24)))}
    prediction_error = float(np.max(np.abs(original["prediction"] - normalized["prediction"])))
    reconstruction_error = float(np.max(np.abs(reconstruction - original["gradient"])))
    idempotence_error = float(np.max(np.abs(chart.from_theta(canonical) - eta)))
    checks = {
        "two_finite_transforms_preserve_four_fields": max(row["field_max_abs_error"] for row in finite) < 2e-10,
        "debt_prices_change_by_the_declared_constant": max(row["debt_shift_max_abs_error"] for row in finite) < 2e-11,
        "two_analytic_null_directions": max(null_errors.values()) < 2e-10,
        "coupon_group_and_inverse": max(group_error, inverse_error) < 2e-11,
        "full_recurrent_prediction_preserved": prediction_error < 2e-12,
        "all_14_scaled_gradients_nonzero": bool(np.min(np.abs(scaled_grad)) > 1e-10),
        "two_full_loss_central_difference_steps": max(row["max_relative_error"] for row in finite_differences) < 2e-5,
        "normalizer_jacobian_central_difference": normalization_fd_error < 2e-8,
        "full_raw_gradient_reconstructed": reconstruction_error < 2e-10,
        "normalization_idempotent": idempotence_error < 2e-12,
        "two_observation_panels_have_numerical_rank_seven": all(panel[key]["numerical_rank_relative_1e_9"] == 7 for panel in spectra.values() for key in panel),
        "all_invalid_inputs_rejected": all(row["passed"] for row in rejections),
    }
    sources = {str(path.relative_to(HERE.parents[2])): hashlib.sha256(path.read_bytes()).hexdigest()
               for path in (HERE / "gauge.py", HERE / "verify.py", G.SOURCE, G.TIME.FLOW_SOURCE, G.PF.SOURCE)}
    return dict(scope="Two exact feature equivalences removed; finite-panel numerical rank is not a global inverse theorem",
                environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
                source_sha256=sources, parameter_names=G.NAMES, m_ref=chart.m_ref, coupon_ref=chart.coupon_ref,
                finite_transforms=finite, coupon_null_direction=coupon_direction.tolist(), null_direction_errors=null_errors,
                group_error=group_error, inverse_error=inverse_error, observation_spectra=spectra,
                raw_parameters=raw.tolist(), canonical_parameters=canonical.tolist(), coordinates=eta.tolist(),
                prediction_max_abs_error=prediction_error, loss_original=float(original["loss"]), loss_canonical=float(normalized["loss"]),
                scaled_gradients=scaled_grad.tolist(), finite_differences=finite_differences,
                normalization_jacobian_fd_max_abs_error=normalization_fd_error,
                raw_gradient_reconstruction_max_abs_error=reconstruction_error,
                idempotence_max_abs_error=idempotence_error, rejections=rejections, checks=checks,
                elapsed_seconds=time.monotonic() - start)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = qualify()
    encoded = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output is not None:
        args.output.write_text(encoded)
    print(json.dumps({"checks": result["checks"], "elapsed_seconds": result["elapsed_seconds"]}))
    raise SystemExit(0 if all(result["checks"].values()) else 1)
