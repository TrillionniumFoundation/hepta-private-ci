"""Small gauge-interface checks; does not rerun the original flow's suite."""

import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

from gauge import FLOW_SOURCE, HX, NAMES, PF, SELECTED, FixedMaturity, GaugeFlow


def main():
    started = time.perf_counter()
    sources = {"gauge.py": Path(__file__).with_name("gauge.py"), "verify.py": Path(__file__),
               "parameter_flow/model.py": FLOW_SOURCE, "financial_kernel.py": PF.SOURCE}
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in sources.items()}
    model = GaugeFlow(.8)
    inputs = np.array([-.5, .3, -.2, .7, .1, -.6, .4, 0.])
    base = np.tile(HX.BASE, (2, 1))
    raw = base + PF.SCALES * np.array([
        [.35, -.3, .2, -.3, .25, .3, -.2, .25, -.25],
        [-.25, .25, -.3, .2, -.2, .2, .3, -.3, .25],
    ])
    eta = model.chart.from_theta(raw)
    canonical = model.chart.to_theta(eta)
    target = model.flow.prediction(model.flow.forward(base, inputs)["outputs"])
    original = model.flow.loss(raw, inputs, target, gradient=True)
    result = model.loss(eta, inputs, target, gradient=True)
    prediction_error = float(np.max(np.abs(result["prediction"] - original["prediction"])))
    output_error = float(np.max(np.abs(result["outputs"] - original["outputs"])))
    scales = PF.SCALES[SELECTED] / model.chart.scale
    analytic = result["gradient"] * scales
    differences = []
    for step in (2e-4, 5e-5):
        numerical = np.zeros_like(eta)
        for index in np.ndindex(eta.shape):
            perturbation = np.zeros_like(eta)
            perturbation[index] = step * scales[index[-1]]
            numerical[index] = (model.loss(eta + perturbation, inputs, target)["loss"]
                                - model.loss(eta - perturbation, inputs, target)["loss"]) / (2 * step)
        absolute = np.abs(numerical - analytic)
        relative = absolute / np.maximum(1e-12, np.maximum(np.abs(numerical), np.abs(analytic)))
        differences.append(dict(step_in_scaled_coordinates=step, numerical=numerical.tolist(),
                                max_absolute_error=float(absolute.max()), max_relative_error=float(relative.max())))
    financial, reconstruction = [], np.zeros_like(raw)
    for layer in range(2):
        asset = float(original["assets"][0, layer])
        before = HX.evaluate(raw[layer], asset)[0]
        after = HX.evaluate(canonical[layer], asset)[0]
        factor = raw[layer, 6] / model.chart.m_ref
        financial.append(dict(layer=layer, asset=asset, factor=factor,
            before=before.tolist(), after=after.tolist(),
            boundary_equity_F_G_max_abs_error=float(np.max(np.abs(before[:4] - after[:4]))),
            debt_scaling_abs_error=float(abs(after[4] - factor * before[4]))))
        r, delta, sigma, _, _, liquidity, maturity, coupon, _ = raw[layer]
        encode_jac = np.zeros((8, 9))
        encode_jac[np.arange(8), SELECTED] = [maturity, maturity, np.sqrt(maturity), 1., 1., maturity, maturity, 1.]
        encode_jac[:, 6] = [r, delta, sigma / (2 * np.sqrt(maturity)), 0., 0., liquidity, coupon, 0.]
        reconstruction[layer] = encode_jac.T @ result["gradient"][layer]
    reconstruction_error = float(np.max(np.abs(reconstruction - original["gradient"])))
    idempotence_error = float(np.max(np.abs(model.chart.from_theta(canonical) - eta)))
    bad_raw = HX.BASE.copy()
    bad_raw[[0, 1, 5, 7]] *= .4
    bad_raw[2] *= np.sqrt(.4)
    bad_raw[6] /= .4
    bad_stop = HX.BASE.copy()
    bad_stop[3], bad_stop[7] = 1., .5
    bad_stop_eta = bad_stop[SELECTED].copy()  # Its raw maturity is exactly one.
    nonfinite = eta.copy()
    nonfinite[0, 0] = np.nan
    complex_eta = eta.astype(complex)
    complex_eta[0, 0] += 1j
    rejection_cases = [
        ("raw_box_even_if_canonical_legal", lambda: model.chart.from_theta(bad_raw), "raw endpoint"),
        ("canonical_box_even_if_raw_legal", lambda: FixedMaturity(.5).from_theta(HX.BASE), "canonical endpoint"),
        ("raw_stopping", lambda: model.chart.from_theta(bad_stop), "stopping-admission"),
        ("canonical_stopping", lambda: model.chart.to_theta(bad_stop_eta), "stopping-admission"),
        ("nonfinite_coordinates", lambda: model.chart.to_theta(nonfinite), "finite"),
        ("complex_numpy_coordinates", lambda: model.chart.to_theta(complex_eta), "complex"),
        ("zero_reference_maturity", lambda: FixedMaturity(0.), "m_ref"),
        ("reference_maturity_outside_box", lambda: FixedMaturity(21.), "m_ref"),
        ("complex_reference_maturity", lambda: FixedMaturity(.8 + 1j), "real numeric scalar"),
        ("nonnumeric_reference_maturity", lambda: FixedMaturity("0.8"), "real numeric scalar"),
    ]
    rejections = []
    for name, operation, message in rejection_cases:
        try:
            operation()
        except ValueError as error:
            rejections.append(dict(name=name, passed=message in str(error), error=str(error)))
        else:
            rejections.append(dict(name=name, passed=False, error="not rejected"))
    checks = dict(
        full_predictions_preserved=prediction_error < 1e-10 and output_error < 1e-10,
        loss_preserved=bool(abs(result["loss"] - original["loss"]) < 1e-12),
        boundary_and_three_channels_preserved=all(row["boundary_equity_F_G_max_abs_error"] < 1e-9 for row in financial),
        debt_unit_change_preserved=all(row["debt_scaling_abs_error"] < 1e-9 for row in financial),
        all_16_scaled_gradients_nonzero=bool(np.all(np.abs(analytic) > 1e-10)),
        two_central_difference_steps_pass=all(row["max_relative_error"] < 5e-4 for row in differences),
        full_raw_gradient_reconstructed=reconstruction_error < 1e-9,
        canonicalization_idempotent=idempotence_error < 1e-12,
        all_rejections_pass=all(row["passed"] for row in rejections),
        frozen_sources_unchanged=all(hashlib.sha256(path.read_bytes()).hexdigest() == hashes[name]
                                     for name, path in sources.items()),
    )
    payload = dict(
        scope="one time-unit gauge removed; fixed-maturity eight-coordinate adapter; no remaining-identifiability claim",
        source_sha256=hashes, environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        parameter_names=NAMES, m_ref=model.chart.m_ref, raw_parameters=raw.tolist(), canonical_parameters=canonical.tolist(),
        eta=eta.tolist(), eta_scales=scales.tolist(), inputs=inputs.tolist(), target=target.tolist(),
        original_loss=float(original["loss"]), canonical_loss=float(result["loss"]),
        prediction_max_abs_error=prediction_error, all_outputs_max_abs_error=output_error,
        financial_unit_checks=financial, analytic_eta_gradients=result["gradient"].tolist(),
        analytic_scaled_eta_gradients=analytic.tolist(), finite_differences=differences,
        raw_gradient=original["gradient"].tolist(), reconstructed_raw_gradient=reconstruction.tolist(),
        raw_gradient_reconstruction_max_abs_error=reconstruction_error,
        idempotence_max_abs_error=idempotence_error, rejections=rejections,
        checks=checks, elapsed_seconds=time.perf_counter() - started,
    )
    destination = Path(__file__).with_name("results.json")
    pending = destination.with_name("results.pending.json")
    pending.write_text(json.dumps(payload, indent=2) + "\n")
    pending.replace(destination)
    print(json.dumps(dict(checks=checks, prediction_error=prediction_error,
                         fd_relative_errors=[row["max_relative_error"] for row in differences],
                         elapsed_seconds=payload["elapsed_seconds"]), indent=2))
    if not all(checks.values()):
        raise SystemExit("Gauge validation failed; complete results retained")


if __name__ == "__main__":
    main()
