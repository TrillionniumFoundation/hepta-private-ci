"""Bounded one-cycle trajectory experiment; no coupled global-cycle theorem."""

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import time
import uuid

import numpy as np
import scipy

import feature_chart as FC


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FEEDBACK = HERE.parent / "phase_feedback_20261230"
SPEC = importlib.util.spec_from_file_location("periodic_training_feedback", FEEDBACK / "model.py")
P = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(P)
SCALE = FC.NETWORK.SCALES[FC.SELECTED]
TEACHER_OFFSET = np.array([[.04, -.02, .03, .02, -.03, .01, .04],
                           [-.03, .02, -.02, .01, .02, -.02, -.03]])
DIRECTIONS = (
    ("lower_only", np.array([[.3, -.2, .4, .1, -.3, .2, .2], [0., 0., 0., 0., 0., 0., 0.]])),
    ("mixed_layers", np.array([[-.2, .3, .1, -.4, .2, -.1, .3], [.4, -.1, .2, .3, -.2, .1, -.3]])),
)
MAX_STEPS, MAX_BACKTRACKS, MAX_CALLS, MAX_SECONDS = 4, 3, 32, 220.


def run():
    started = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    paths = [HERE / "periodic_training.py", HERE / "feature_chart.py", HERE / "model.py",
             FC.FEATURE_SOURCE, FC.FEATURE.SOURCE, FC.FEATURE.TIME.FLOW_SOURCE, FC.FEATURE.PF.SOURCE,
             FEEDBACK / "model.py", FEEDBACK / "results.json"]
    fingerprint = lambda: {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                           for path in paths}
    before = fingerprint()
    expected = {"feature_chart.py": "045465e951a6630b30b488ac4b47b871445e2bb2caebf95d5daff814bc9c710e",
                "model.py": "942d2365f16b9e818a661e46145481821ae840d2f258c82532239353abfab711"}
    for name, wanted in expected.items():
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != wanted:
            raise ValueError("Frozen phase-network source changed")
    prior = json.loads((FEEDBACK / "results.json").read_text())
    cycle = min((row for row in prior["cycles"] if row["gain_ratio"] == 1.04),
                key=lambda row: row["tolerance"])
    scalar = P.FeedbackCell()
    segments = 4
    net = FC.FeaturePhaseNetwork(segment_duration=cycle["period"] / segments, rtol=2e-9, atol=2e-11)
    net.network.gains[0] = cycle["gain"]
    initial = net.network.initial.copy()
    initial[0] = [0., cycle["a_at_upcrossing"]]
    inputs = np.zeros(segments)
    raw = np.tile(FC.NETWORK.HX.BASE, (2, 1))
    eta = net.chart.from_theta(raw)
    theta = net.chart.to_theta(eta)
    cells = [FC.NETWORK.CachedFinancialCell(row, net.network.chart, asset, True, "full")
             for row, asset in zip(theta, net.network.reference_assets)]
    identity_rows = []
    for z, adaptation in ((-.45, -.1), (-.2, .08), (0., cycle["a_at_upcrossing"]), (.2, -.04), (.45, .12)):
        state = np.array([z, adaptation, -.05, .01])
        network_flow = net.network._flow(state, 0., cells, True)[0][:2]
        scalar_flow = scalar.rhs(cycle["gain"])(0., state[:2])
        identity_rows.append({"state": state[:2].tolist(),
                              "max_abs_error": float(np.max(abs(network_flow - scalar_flow)))})
    calls = []

    def evaluate(at, *, target=None, gradient=False):
        if len(calls) >= MAX_CALLS or time.monotonic() - started > MAX_SECONDS:
            raise RuntimeError("Declared bounded-experiment budget exhausted")
        begin = time.monotonic()
        result = (net.forward(at, inputs, initial=initial, gradient=gradient) if target is None
                  else net.loss(at, inputs, target, initial=initial, gradient=gradient))
        calls.append({"kind": "forward" if target is None else "loss", "gradient": gradient,
                      "seconds": time.monotonic() - begin, "nfev": result["nfev"]})
        return result

    teacher = eta + SCALE * TEACHER_OFFSET
    target = evaluate(teacher)["states"][:, 2:]
    analytic = evaluate(eta, target=target, gradient=True)
    returned = analytic["states"][-1, :2]
    return_error = float(np.max(abs(returned - initial[0])))
    normalized = analytic["gradient"] * SCALE
    differences = []
    for name, direction in DIRECTIONS:
        derivative = float(np.sum(normalized * direction))
        rows = []
        for step in (2e-4, 5e-5):
            plus = evaluate(eta + step * SCALE * direction, target=target)["loss"]
            minus = evaluate(eta - step * SCALE * direction, target=target)["loss"]
            numeric = (plus - minus) / (2 * step)
            rows.append({"step": step, "numeric": numeric, "abs_error": abs(derivative - numeric),
                         "relative_error": abs(derivative - numeric) / max(1e-12, abs(derivative), abs(numeric))})
        differences.append({"name": name, "normalized_direction": direction.tolist(),
                            "analytic": derivative, "finite_differences": rows})
    current, result = eta.copy(), analytic
    history, stop_reason = [], "completed_declared_four_steps"
    for iteration in range(MAX_STEPS):
        if iteration:
            result = evaluate(current, target=target, gradient=True)
        gradient = result["gradient"] * SCALE
        norm = float(np.linalg.norm(gradient))
        if norm < 1e-12:
            stop_reason = "gradient_below_declared_threshold"
            break
        direction = -gradient / norm
        step, accepted = .02, False
        for backtrack in range(MAX_BACKTRACKS + 1):
            candidate = current + step * SCALE * direction
            displacement = float(np.linalg.norm((candidate - eta) / SCALE))
            try:
                trial = evaluate(candidate, target=target)
                accepted = displacement <= .12 and trial["loss"] <= result["loss"] - 1e-4 * step * norm
            except ValueError:
                accepted = False
            if accepted:
                history.append({"iteration": iteration, "before": result["loss"], "after": trial["loss"],
                                "step": step, "backtracks": backtrack, "normalized_gradient_norm": norm,
                                "normalized_displacement_from_base": displacement,
                                "minimum_sampled_margin": trial["minimum_sampled_log_distance"],
                                "guaranteed_lower_bounds": trial["guaranteed_log_distance_lower_bounds"].tolist(),
                                "eta": candidate.tolist()})
                current = candidate
                break
            step /= 2
        if not accepted:
            stop_reason = "bounded_line_search_rejected"
            break
    final_loss = history[-1]["after"] if history else analytic["loss"]
    checks = {
        "lower_cell_matches_declared_scalar_vector_field": max(row["max_abs_error"] for row in identity_rows) < 1e-10,
        "lower_cell_returns_after_recorded_period": return_error < 5e-7,
        "baseline_cycle_has_nonzero_endpoint_excursion": float(np.ptp(analytic["states"][:, 0])) > .1,
        "two_predeclared_directions_match": all(row["relative_error"] < 5e-4
                                                for entry in differences for row in entry["finite_differences"]),
        "finite_second_layer_loss_decreases": len(history) > 0 and final_loss < analytic["loss"],
        "optimization_stays_bounded": len(history) <= MAX_STEPS and all(row["normalized_displacement_from_base"] <= .12 for row in history),
        "source_bytes_unchanged": before == fingerprint(),
    }
    output = {
        "schema": "hepta.hcsn.phase-periodic-training.v1", "execution_id": str(uuid.uuid4()),
        "started_at_utc": started_at, "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "local CPU"),
        "scope": "One recorded autonomous lower-cell cycle embedded in the unchanged feed-forward coupled ODE; finite-interval gradient and four-step synthetic-target experiment only.",
        "reference_cycle": cycle, "segments": segments, "segment_duration": net.network.segment_duration,
        "gains": net.network.gains.tolist(), "initial_state": initial.tolist(), "inputs": inputs.tolist(),
        "reference_assets": net.network.reference_assets.tolist(), "scalar_reference_asset": scalar.reference_asset,
        "same_vector_field_checks": identity_rows, "lower_return_state": returned.tolist(),
        "lower_return_max_abs_error": return_error, "base_states": analytic["states"].tolist(),
        "baseline_eta": eta.tolist(), "teacher_offset_in_declared_scales": TEACHER_OFFSET.tolist(),
        "teacher_eta": teacher.tolist(), "target": target.tolist(), "initial_loss": analytic["loss"],
        "baseline_scaled_full_gradient": normalized.tolist(), "directional_checks": differences,
        "optimization": {"maximum_steps": MAX_STEPS, "maximum_backtracks": MAX_BACKTRACKS,
                         "initial_step": .02, "trust_radius_in_declared_scales": .12,
                         "accepted_steps": len(history), "stop_reason": stop_reason,
                         "final_loss": final_loss, "final_to_initial_loss_ratio": final_loss / analytic["loss"],
                         "history": history, "final_eta": current.tolist()},
        "budget": {"maximum_calls": MAX_CALLS, "maximum_seconds_checked_before_call": MAX_SECONDS},
        "model_calls": calls, "runtime_seconds": time.monotonic() - started,
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "source_sha256": before, "checks": checks, "acceptance": all(checks.values()),
    }
    return output


if __name__ == "__main__":
    output = run()
    (HERE / "PERIODIC_TRAINING.json").write_text(json.dumps(output, indent=2, allow_nan=False) + "\n")
    print(json.dumps({key: output[key] for key in ("execution_id", "acceptance", "checks", "lower_return_max_abs_error",
                     "directional_checks", "initial_loss", "optimization", "runtime_seconds")}, indent=2))
    raise SystemExit(0 if output["acceptance"] else 1)
