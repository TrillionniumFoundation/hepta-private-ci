"""Independent, bounded nondefault-coordinate review; never edits author files."""

import hashlib
import importlib.util
import json
import os
import uuid
import platform
import time
from pathlib import Path

import numpy as np
import scipy


HERE = Path(__file__).resolve().parent
REPO = Path(__file__).resolve().parents[3]
SOURCE_PATHS = (
    "tools/hcsn/phase_network_20261230/feature_chart.py",
    "tools/hcsn/phase_network_20261230/model.py",
    "tools/hcsn/feature_gauge_20261230/gauge.py",
    "tools/hcsn/parameter_gauge_20261230/gauge.py",
    "tools/hcsn/parameter_flow_20261230/model.py",
    "tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashes():
    return {path: sha256(REPO / path) for path in SOURCE_PATHS}


def main():
    started = time.perf_counter()
    before = hashes()
    original_path = HERE / "FEATURE_CHART_INDEPENDENT_REVIEW_ORIGINAL.json"
    original = json.loads(original_path.read_text())
    assert sha256(original_path) == "a20bae60caff6b3e9cf459d945d5512175f028a3a39fbbc8c94d4ec90c4e5416"
    assert before == original["source_sha256"]
    assert before[SOURCE_PATHS[1]] == "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711"
    assert before[SOURCE_PATHS[2]] == "d17a6e4ae20c6322c7ca06a5df54145074c0aeb6ee1ed9368cfded6002463e8d"
    spec = importlib.util.spec_from_file_location("independent_phase_feature_chart", REPO / SOURCE_PATHS[0])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    model = module.FeaturePhaseNetwork(maturity=1.35, coupon_ref=5.4,
                                      segment_duration=.43, rtol=2e-11, atol=2e-13)
    raw = np.array([[.084, .022, .24, .58, .29, .011, 1.06, 6.5, 62.],
                    [.077, .019, .225, .61, .25, .0095, .94, 6.2, 60.5]])
    eta = model.chart.from_theta(raw)
    inputs = np.array([.21, -.37, .46])
    initial = np.array([[.12, -.035], [-.075, .022]])
    target = np.array([[.018, -.012], [-.026, .009], [.011, .017]])
    result = model.loss(eta, inputs, target, initial=initial, gradient=True)

    # Build the independent eight-coordinate representation from physical theta,
    # instead of using the wrapper's _expand or its SELECTED constant.
    physical = model.chart.to_theta(eta)
    maturity = physical[:, 6]
    eight = np.column_stack((physical[:, 0] * maturity,
                             physical[:, 1] * maturity,
                             physical[:, 2] * np.sqrt(maturity),
                             physical[:, 3], physical[:, 4],
                             physical[:, 5] * maturity,
                             physical[:, 7] * maturity, physical[:, 8]))
    direct = model.network.loss(eight, inputs, target, initial=initial, gradient=True)
    expected_columns = [0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 15] + list(range(16, 23))
    selection_error = float(np.max(np.abs(result["sensitivities"] - direct["sensitivities"][:, :, expected_columns])))
    direct_raw = model.network.loss(model.network.chart.from_theta(raw), inputs,
                                    target, initial=initial, gradient=True)
    equivalence_errors = {key: float(np.max(np.abs(result[key] - direct_raw[key])))
                          for key in ("states", "prediction", "input_gradient", "initial_gradient")}
    wrong_units = eight.copy()
    wrong_units[:, 6] = model.chart.coupon_ref  # deliberately omit m_ref
    wrong_result = model.network.forward(wrong_units, inputs, initial=initial)
    wrong_unit_effect = float(np.max(np.abs(result["prediction"] - wrong_result["states"][:, 2:])))

    scales = module.FEATURE.PF.SCALES[module.FEATURE.SELECTED] / model.chart.scale
    lower = np.zeros((2, 7))
    lower[0] = [1, -.4, .6, .3, -.2, .5, -.8]
    lower = lower / np.linalg.norm(lower) * scales
    both = np.array([[-.3, .6, -.5, .2, .4, -.25, .1],
                     [.7, -.2, .3, -.6, .5, .4, -.3]])
    both = both / np.linalg.norm(both) * scales
    input_direction = np.array([.6, -.3, .4])
    input_direction /= np.linalg.norm(input_direction)
    initial_direction = np.array([[.45, -.2], [-.3, .35]])
    initial_direction /= np.linalg.norm(initial_direction)
    zero_p, zero_u, zero_y = np.zeros_like(eta), np.zeros_like(inputs), np.zeros_like(initial)
    directions = [("lower_layer_parameters", lower, zero_u, zero_y),
                  ("both_layers_parameters", both, zero_u, zero_y),
                  ("input_sequence", zero_p, input_direction, zero_y),
                  ("initial_state", zero_p, zero_u, initial_direction)]
    differences = []
    for name, dp, du, dy in directions:
        full_direction = np.concatenate((dp.ravel(), du, dy.ravel()))
        analytic_states = np.einsum("tij,j->ti", result["sensitivities"], full_direction)
        analytic_loss = float(np.sum(result["gradient"] * dp)
                              + np.sum(result["input_gradient"] * du)
                              + np.sum(result["initial_gradient"] * dy))
        for step in (2e-4, 6e-5):
            endpoints = []
            for sign in (1, -1):
                states = model.forward(eta + sign * step * dp,
                                       inputs + sign * step * du,
                                       initial=initial + sign * step * dy)["states"]
                # Independent loss oracle: do not use the author's loss routine.
                loss = .5 * float(np.mean((states[:, 2:] - target) ** 2))
                endpoints.append((states, loss))
            numeric_states = (endpoints[0][0] - endpoints[1][0]) / (2 * step)
            numeric_loss = (endpoints[0][1] - endpoints[1][1]) / (2 * step)
            differences.append(dict(direction=name, step=step, analytic_loss=analytic_loss,
                                    finite_difference_loss=numeric_loss,
                                    loss_absolute_error=abs(numeric_loss - analytic_loss),
                                    state_max_absolute_error=float(np.max(np.abs(numeric_states - analytic_states))),
                                    state_relative_l2_error=float(np.linalg.norm(numeric_states - analytic_states)
                                                                  / max(np.linalg.norm(analytic_states), 1e-14))))

    controls = []
    invalid_eta = eta.copy()
    invalid_eta[0, 0] = np.nan
    bad_inputs = inputs.astype(complex)
    bad_inputs[1] += .02j
    bad_initial = initial.astype(complex)
    bad_initial[0, 1] += .03j
    for name, parameters, external, state in (
            ("complex_input", eta, bad_inputs, initial),
            ("complex_initial", eta, inputs, bad_initial),
            ("nonfinite_parameter", invalid_eta, inputs, initial),
            ("outside_entire_continuation_chart", eta, np.array([20.]), initial)):
        try:
            model.forward(parameters, external, initial=state)
            controls.append(dict(name=name, rejected=False))
        except ValueError as error:
            controls.append(dict(name=name, rejected=True, error=str(error)))

    checks = dict(
        independent_expansion=np.max(np.abs(eight - model._expand(eta))) < 2e-14,
        nondefault_coupon_units=np.max(np.abs(eight[:, 6] - 7.29)) < 1e-14,
        wrong_coupon_units_detected=wrong_unit_effect > 1e-4,
        sensitivity_column_selection=selection_error < 1e-10,
        equivalent_raw_feature_dynamics=max(equivalence_errors.values()) < 2e-9,
        directional_loss_derivatives=all(row["loss_absolute_error"] < 2e-11 + 2e-5 * abs(row["analytic_loss"])
                                         for row in differences),
        directional_state_derivatives=all(row["state_relative_l2_error"] < 3e-5 for row in differences),
        sensitivity_shape=result["sensitivities"].shape == (3, 4, 21),
        interior_chart_margin=np.min(result["guaranteed_log_distance_lower_bounds"]) > .05,
        rejection_controls=all(row["rejected"] for row in controls),
        author_sources_unchanged=before == hashes())
    checks = {name: bool(value) for name, value in checks.items()}
    output = dict(scope="independent nondefault-coordinate three-segment direction panel; not full-suite rerun",
                  provider="local CPU independent review archive replay", source_sha256=before,
                  execution_id=os.environ.get("HCSN_EXECUTION_ID", str(uuid.uuid4())),
                  archive_lineage=dict(kind="new execution after path packaging",
                                       original_execution_id="local exec session 31717",
                                       original_result_file=original_path.name,
                                       original_result_sha256=sha256(original_path),
                                       original_script_sha256=original["review_script_sha256"],
                                       original_source_bytes_unchanged=before == original["source_sha256"]),
                  review_script_sha256=sha256(Path(__file__)),
                  environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
                  fixture=dict(maturity=1.35, coupon_ref=5.4, segment_duration=.43,
                               rtol=2e-11, atol=2e-13, raw_theta=raw.tolist(),
                               seven_coordinates=eta.tolist(), canonical_theta=physical.tolist(),
                               inputs=inputs.tolist(), initial=initial.tolist(), target=target.tolist()),
                  loss=result["loss"], prediction=result["prediction"].tolist(),
                  guaranteed_log_distance_lower_bounds=result["guaranteed_log_distance_lower_bounds"].tolist(),
                  sensitivity_shape=list(result["sensitivities"].shape),
                  sensitivity_selection_max_error=selection_error,
                  equivalent_raw_max_errors=equivalence_errors,
                  wrong_coupon_units_prediction_max_error=wrong_unit_effect,
                  directions=[dict(name=name, parameter=dp.tolist(), inputs=du.tolist(), initial=dy.tolist())
                              for name, dp, du, dy in directions],
                  directional_differences=differences, rejection_controls=controls,
                  checks=checks, passed=all(checks.values()), elapsed_seconds=time.perf_counter() - started)
    (HERE / "FEATURE_CHART_INDEPENDENT_REVIEW.json").write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps(dict(passed=output["passed"], checks=checks,
                          max_loss_absolute_error=max(row["loss_absolute_error"] for row in differences),
                          max_state_relative_l2_error=max(row["state_relative_l2_error"] for row in differences),
                          wrong_coupon_units_prediction_max_error=wrong_unit_effect,
                          elapsed_seconds=output["elapsed_seconds"]), indent=2))
    if not output["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
