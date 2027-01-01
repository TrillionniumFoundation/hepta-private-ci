"""Independent finite-trajectory and pointwise review of the coupled phase ODE."""

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time
import uuid
import warnings

import numpy as np
import scipy


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "tools/hcsn/phase_network_20261230/model.py"
SPEC = importlib.util.spec_from_file_location("independent_phase_network_review", SOURCE)
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


def cells_for(net, eta, gradient=True):
    return [M.CachedFinancialCell(row, net.chart, asset, gradient, "full")
            for row, asset in zip(net.chart.to_theta(eta), net.reference_assets)]


def errors(actual, reference):
    difference = np.asarray(actual) - np.asarray(reference)
    return {"max_abs": float(np.max(abs(difference))),
            "relative_l2": float(np.linalg.norm(difference) / max(1e-12, np.linalg.norm(reference)))}


def run():
    started = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    sources = [SOURCE, SOURCE.with_name("qualify.py"), SOURCE.with_name("README_ZH.md"),
               M.GAUGE_SOURCE, M.GAUGE.FLOW_SOURCE, M.GAUGE.PF.SOURCE]
    fingerprint = lambda: {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sources}
    before = fingerprint()
    net = M.PhaseNetwork(maturity=.9, segment_duration=.33, rtol=1e-10, atol=1e-12)
    raw = np.array([[.082, .019, .238, .585, .285, .011, .95, 6.10, 60.7],
                    [.077, .022, .226, .610, .230, .012, 1.08, 6.55, 63.5]])
    eta = net.chart.from_theta(raw)
    inputs = np.array([.31, -.48, .62, -.17])
    initial = np.array([[.11, -.025], [-.09, .035]])
    target = np.array([[.12, .015], [-.08, .07], [.04, -.02], [.10, .03]])
    reference_assets = net.reference_assets.copy()
    cells = cells_for(net, eta)
    state = np.array([.12, -.03, -.08, .04])
    external = .27
    flow, fy, fp, fu, margins = net._flow(state, external, cells, True)
    scales = np.tile(M.SCALES, 2)
    point_rows = []
    for step in (1e-4, 2.5e-5):
        numeric_y = np.empty_like(fy)
        for column in range(4):
            delta = np.eye(4)[column] * step
            numeric_y[:, column] = (net._flow(state + delta, external, cells, False)[0]
                                     - net._flow(state - delta, external, cells, False)[0]) / (2 * step)
        numeric_p = np.empty_like(fp)
        for column in range(16):
            delta = (np.eye(16)[column] * step * scales).reshape(2, 8)
            plus, minus = cells_for(net, eta + delta, False), cells_for(net, eta - delta, False)
            numeric_p[:, column] = (net._flow(state, external, plus, False)[0]
                                     - net._flow(state, external, minus, False)[0]) / (2 * step)
        numeric_u = (net._flow(state, external + step, cells, False)[0]
                     - net._flow(state, external - step, cells, False)[0]) / (2 * step)
        point_rows.append({"step": step, "state": errors(fy, numeric_y),
                           "parameters_scaled": errors(fp * scales, numeric_p),
                           "input": errors(fu, numeric_u)})
    origin = net._flow(np.zeros(4), 0., cells, True)
    cancellation = {"flow_max_abs": float(np.max(abs(origin[0]))),
                    "parameter_source_max_abs": float(np.max(abs(origin[2]))),
                    "reference_parameter_norms": [float(np.linalg.norm(cell.reference[1])) for cell in cells]}
    actual = net.loss(eta, inputs, target, initial=initial, gradient=True)
    lower_direction = np.zeros_like(eta)
    lower_direction[0] = M.SCALES * np.array([-.4, .3, .2, -.5, .6, .2, .4, -.1])
    mixed_direction = M.SCALES * np.array([[.2, -.3, .4, .1, -.2, .3, -.4, .2],
                                         [-.3, .2, .1, -.4, .3, -.2, .1, .4]])
    input_direction = np.array([.2, -.4, .3, -.1])
    initial_direction = np.array([[.3, -.2], [.1, .4]])
    direction_rows = []
    for name, parameter_delta, input_delta, initial_delta in (
            ("lower_layer_parameters_only", lower_direction, np.zeros_like(inputs), np.zeros_like(initial)),
            ("both_layers_parameters", mixed_direction, np.zeros_like(inputs), np.zeros_like(initial)),
            ("all_segment_inputs", np.zeros_like(eta), input_direction, np.zeros_like(initial)),
            ("both_layers_initial_state", np.zeros_like(eta), np.zeros_like(inputs), initial_direction)):
        analytic = float(np.sum(actual["gradient"] * parameter_delta)
                         + np.sum(actual["input_gradient"] * input_delta)
                         + np.sum(actual["initial_gradient"] * initial_delta))
        finite = []
        for step in (1.5e-4, 3e-5):
            plus = net.loss(eta + step * parameter_delta, inputs + step * input_delta, target,
                            initial=initial + step * initial_delta)["loss"]
            minus = net.loss(eta - step * parameter_delta, inputs - step * input_delta, target,
                             initial=initial - step * initial_delta)["loss"]
            numeric = (plus - minus) / (2 * step)
            finite.append({"step": step, "numeric": numeric, "abs_error": abs(analytic - numeric),
                           "relative_error": abs(analytic - numeric) / max(1e-12, abs(analytic), abs(numeric))})
        direction_rows.append({"name": name, "analytic": analytic, "finite_differences": finite})
    uncoupled = M.PhaseNetwork(maturity=.9, segment_duration=.33, rtol=1e-10, atol=1e-12)
    uncoupled.coupling = 0.
    detached = uncoupled.loss(eta, inputs, target, initial=initial, gradient=True)
    decoupling = {
        "coupled_lower_parameter_scaled_norm": float(np.linalg.norm(actual["gradient"][0] * M.SCALES)),
        "uncoupled_lower_parameter_max_abs": float(np.max(abs(detached["gradient"][0]))),
        "coupled_lower_initial_norm": float(np.linalg.norm(actual["initial_gradient"][0])),
        "uncoupled_lower_initial_max_abs": float(np.max(abs(detached["initial_gradient"][0]))),
    }
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            net.loss(eta, inputs, target.astype(complex) + 2j, initial=initial)
        except ValueError as error:
            complex_target = {"rejected": True, "message": str(error)}
        else:
            complex_target = {"rejected": False}
        complex_target["warnings"] = [str(item.message) for item in caught]
    checks = {
        "pointwise_full_rhs_derivatives": all(max(row[key]["relative_l2"] for key in
                                                   ("state", "parameters_scaled", "input")) < 2e-5
                                             for row in point_rows),
        "reference_subtraction_cancels_parameter_source_at_origin":
            max(cancellation["flow_max_abs"], cancellation["parameter_source_max_abs"]) < 1e-12,
        "reference_derivatives_are_nontrivial": min(cancellation["reference_parameter_norms"]) > 1e-3,
        "finite_trajectory_directions_match": all(item["relative_error"] < 3e-5
                                                  for row in direction_rows for item in row["finite_differences"]),
        "lower_layer_influences_actual_observed_layer":
            min(decoupling["coupled_lower_parameter_scaled_norm"], decoupling["coupled_lower_initial_norm"]) > 1e-8,
        "removing_coupling_removes_both_lower_layer_paths":
            max(decoupling["uncoupled_lower_parameter_max_abs"], decoupling["uncoupled_lower_initial_max_abs"]) < 1e-15,
        "fixed_reference_assets_unchanged": bool(np.array_equal(reference_assets, net.reference_assets)),
        "whole_chart_margin_positive": bool(np.min(actual["guaranteed_log_distance_lower_bounds"]) > .01),
        "complex_target_rejected": complex_target["rejected"],
        "sources_unchanged": before == fingerprint(),
    }
    result = {"schema": "hepta.hcsn.phase-network-independent-review.v1",
              "execution_id": str(uuid.uuid4()), "started_at_utc": started_at,
              "scope": "Pointwise chain rule and finite-time continuous ODE sensitivity on a different non-teacher target; no semantic or autonomous bifurcation claim.",
              "maturity": net.chart.m_ref, "segment_duration": net.segment_duration,
              "raw_parameters": raw.tolist(), "eta": eta.tolist(), "inputs": inputs.tolist(),
              "initial_state": initial.tolist(), "target": target.tolist(),
              "point_state": state.tolist(), "point_input": external, "point_flow": flow.tolist(),
              "point_margins": margins.tolist(), "pointwise_derivative_checks": point_rows,
              "reference_cancellation": cancellation, "loss": actual["loss"],
              "directional_checks": direction_rows, "decoupling_control": decoupling,
              "complex_target": complex_target, "source_sha256": before,
              "reference_assets": reference_assets.tolist(),
              "guaranteed_log_distance_lower_bounds": actual["guaranteed_log_distance_lower_bounds"].tolist(),
              "minimum_sampled_log_distance": actual["minimum_sampled_log_distance"],
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
              "elapsed_seconds": time.monotonic() - started, "checks": checks,
              "passed": all(checks.values())}
    return result


if __name__ == "__main__":
    result = run()
    destination = Path(__file__).with_name("INDEPENDENT_REVIEW.json")
    destination.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: result[key] for key in ("execution_id", "passed", "checks", "pointwise_derivative_checks",
                     "reference_cancellation", "directional_checks", "decoupling_control", "complex_target",
                     "source_sha256", "elapsed_seconds")}, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
