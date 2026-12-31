"""Independent differences and a small synthetic control fit for the new tape."""

import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy

from model import HX, SOURCE, SCALES, ParameterFlow


def main():
    started = time.perf_counter()
    model = ParameterFlow()
    inputs = np.array([-.5, .3, -.2, .7, .1, -.6, .4, 0.])
    initial = np.tile(HX.BASE, (2, 1))
    teacher = initial + SCALES * np.array([
        [.35, -.3, .2, -.3, .25, .3, -.2, .25, -.25],
        [-.25, .25, -.3, .2, -.2, .2, .3, -.3, .25],
    ])
    target = model.prediction(model.forward(teacher, inputs)["outputs"])
    result = model.loss(initial, inputs, target, gradient=True)
    analytic = result["gradient"] * SCALES
    differences = []
    for step in (2e-4, 5e-5):
        numerical = np.zeros_like(initial)
        for index in np.ndindex(initial.shape):
            perturbation = np.zeros_like(initial)
            perturbation[index] = step * SCALES[index[-1]]
            plus = model.loss(initial + perturbation, inputs, target)["loss"]
            minus = model.loss(initial - perturbation, inputs, target)["loss"]
            numerical[index] = (plus - minus) / (2 * step)
        error = np.abs(numerical - analytic)
        relative = error / np.maximum(1e-12, np.maximum(np.abs(numerical), np.abs(analytic)))
        differences.append(dict(step_in_scaled_coordinates=step, numerical=numerical.tolist(),
                                max_absolute_error=float(error.max()), max_relative_error=float(relative.max())))
    frozen = model.loss(initial, inputs, target, gradient=True, derivative_mode="frozen_boundary")
    frozen_gradient = frozen["gradient"] * SCALES
    frozen_relative_error = np.linalg.norm(frozen_gradient - analytic) / np.linalg.norm(analytic)
    input_fd = np.zeros_like(inputs)
    for t in range(len(inputs)):
        perturbation = np.zeros_like(inputs)
        perturbation[t] = 2e-5
        input_fd[t] = (model.loss(initial, inputs + perturbation, target)["loss"]
                       - model.loss(initial, inputs - perturbation, target)["loss"]) / 4e-5
    input_error = np.max(np.abs(input_fd - result["input_gradient"]))
    unit_checks = []
    for layer in range(2):
        transformed, direction = initial.copy(), np.zeros(9)
        factor = 1.07
        transformed[layer, [0, 1, 5, 7]] *= factor
        transformed[layer, 2] *= np.sqrt(factor)
        transformed[layer, 6] /= factor
        direction[[0, 1, 5, 7]] = initial[layer, [0, 1, 5, 7]]
        direction[2], direction[6] = initial[layer, 2] / 2, -initial[layer, 6]
        transformed_prediction = model.prediction(model.forward(transformed, inputs)["outputs"])
        unit_checks.append(dict(layer=layer, factor=factor,
            maximum_prediction_difference=float(np.max(np.abs(transformed_prediction - result["prediction"]))),
            loss_directional_derivative=float(result["gradient"][layer] @ direction)))
    current = initial.copy()
    history, steps = [float(result["loss"])], []
    for _ in range(12):
        evaluated = model.loss(current, inputs, target, gradient=True)
        normalized_gradient = evaluated["gradient"] * SCALES
        norm = np.linalg.norm(normalized_gradient)
        if norm < 1e-14:
            break
        direction, step, accepted = normalized_gradient / norm, .2, False
        for _ in range(18):
            proposal = current - step * SCALES * direction
            try:
                candidate = model.loss(proposal, inputs, target)
            except ValueError:
                step *= .5
                continue
            if candidate["loss"] <= evaluated["loss"] - 1e-4 * step * norm:
                current, accepted = proposal, True
                history.append(float(candidate["loss"]))
                steps.append(step)
                break
            step *= .5
        if not accepted:
            break
    final = model.loss(current, inputs, target)
    boundary_jac = np.stack([HX.evaluate(initial[l], result["assets"][0, l])[1][0, :9] for l in range(2)])
    recovery = current[:, 3] * final["boundaries"][0]
    stopping_margins = np.column_stack((current[:, 8] - recovery,
                                       current[:, 7] - (current[:, 0] + current[:, 5]) * recovery))
    checks = dict(
        all_18_scaled_gradients_nonzero=bool(np.all(np.abs(analytic) > 1e-10)),
        both_central_difference_steps_pass=all(row["max_relative_error"] < 5e-4 for row in differences),
        boundary_freeze_preserves_forward=bool(np.array_equal(frozen["prediction"], result["prediction"])),
        boundary_freeze_fails_gradient=bool(frozen_relative_error > .05),
        input_tape_matches_difference=bool(input_error < 1e-8),
        financial_time_unit_identity=all(row["maximum_prediction_difference"] < 1e-10
                                         and abs(row["loss_directional_derivative"]) < 1e-10 for row in unit_checks),
        loss_decreases=bool(history[-1] < .5 * history[0]),
        accepted_steps_monotone=bool(np.all(np.diff(history) < 0)),
        all_cells_remain_in_continuation=bool(min(result["margins"].min(), final["margins"].min()) > .05),
        renewal_states_and_counts_admissible=bool(np.all(final["outputs"][:, :, :2] >= 0)
                                                and np.all(final["outputs"][:, :, :2] <= 1)
                                                and np.all(final["outputs"][:, :, 2] >= 0)),
        all_parameter_boundary_derivatives_nonzero=bool(np.all(np.abs(boundary_jac) > 1e-10)),
        sufficient_stopping_margins_positive=bool(np.all(stopping_margins > 0)),
    )
    payload = dict(
        scope="two-layer eight-step frozen continuous renewal; synthetic teacher control; no semantic-learning claim",
        source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        implementation_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                               for name in ("model.py", "verify.py")},
        source_relative=str(SOURCE.relative_to(Path(__file__).resolve().parents[3])),
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        parameter_names=HX.NAMES, scales=SCALES.tolist(), initial_parameters=initial.tolist(),
        teacher_parameters=teacher.tolist(), inputs=inputs.tolist(), target=target.tolist(),
        analytic_scaled_gradients=analytic.tolist(), raw_gradients=result["gradient"].tolist(),
        boundary_jacobians=boundary_jac.tolist(), finite_differences=differences,
        frozen_boundary_scaled_gradients=frozen_gradient.tolist(),
        frozen_boundary_relative_l2_error=float(frozen_relative_error),
        input_gradient=result["input_gradient"].tolist(), input_fd=input_fd.tolist(),
        input_gradient_max_abs_error=float(input_error), financial_time_unit_checks=unit_checks,
        loss_history=history, accepted_step_sizes=steps, final_parameters=current.tolist(),
        final_prediction=final["prediction"].tolist(), initial_boundaries=result["boundaries"][0].tolist(),
        final_boundaries=final["boundaries"][0].tolist(),
        final_stopping_margins=stopping_margins.tolist(),
        minimum_log_margin=float(min(result["margins"].min(), final["margins"].min())),
        checks=checks, elapsed_seconds=time.perf_counter() - started,
    )
    destination = Path(__file__).with_name("results.json")
    pending = destination.with_name("results.pending.json")
    pending.write_text(json.dumps(payload, indent=2) + "\n")
    pending.replace(destination)
    print(json.dumps(dict(checks=checks, initial_loss=history[0], final_loss=history[-1],
                         fd_relative_errors=[d["max_relative_error"] for d in differences],
                         frozen_relative_error=float(frozen_relative_error), elapsed_seconds=payload["elapsed_seconds"]), indent=2))
    if not all(checks.values()):
        raise SystemExit("Parameter-flow validation failed; complete results retained")


if __name__ == "__main__":
    main()
