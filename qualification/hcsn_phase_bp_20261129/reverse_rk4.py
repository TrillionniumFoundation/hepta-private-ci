"""Reverse-mode BP through every stage of fixed-step RK4, using the archived price functions."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from check_phase import TAU, rhs, slope, source


def evolve(cell, initial, current, duration, dt, record_gradients=False):
    steps = round(duration / dt)
    if abs(steps * dt - duration) > 1e-12:
        raise ValueError("Duration must be an integer number of fixed steps")
    z = initial
    tape = []
    for _ in range(steps):
        z1 = z
        k1 = rhs(cell, z1, current)
        z2 = z + dt * k1 / 2
        k2 = rhs(cell, z2, current)
        z3 = z + dt * k2 / 2
        k3 = rhs(cell, z3, current)
        z4 = z + dt * k3
        k4 = rhs(cell, z4, current)
        z += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if record_gradients:
            tape.append([slope(cell, stage, current) for stage in (z1, z2, z3, z4)])
    return z, tape


def reverse(tape, dt):
    # The terminal loss is the state z(T) itself.
    z_adjoint = 1.0
    input_adjoint = 0.0
    for slopes in reversed(tape):
        stage_adjoints = [z_adjoint * dt * w / 6 for w in (1, 2, 2, 1)]
        # Each stage draws directly from z and the common repeated external input.
        # Stages 2, 3 and 4 additionally depend on the preceding derivative stage.
        for stage in (3, 2, 1, 0):
            f_i, f_z_minus_one = slopes[stage]
            derivative_adjoint = stage_adjoints[stage]
            stage_state_adjoint = derivative_adjoint * f_z_minus_one / TAU
            input_adjoint += derivative_adjoint * f_i / TAU
            z_adjoint += stage_state_adjoint
            if stage > 0:
                edge_weight = dt if stage == 3 else dt / 2
                stage_adjoints[stage - 1] += edge_weight * stage_state_adjoint
    return input_adjoint, z_adjoint


def evaluate(cell, continuum):
    rows = []
    for point in continuum["points"]:
        z = point["z"]
        current = point["I"]
        for window in point["windows"]:
            t = window["T"]
            for dt in (0.5, 0.25):
                _, tape = evolve(cell, z, current, t, dt, record_gradients=True)
                gradient, initial_gradient = reverse(tape, dt)
                eps = 2e-6
                plus, _ = evolve(cell, z, current + eps, t, dt)
                minus, _ = evolve(cell, z, current - eps, t, dt)
                fd = (plus - minus) / (2 * eps)
                rows.append({
                    "point": point["name"],
                    "T": t,
                    "dt": dt,
                    "reverse_input_gradient": gradient,
                    "reverse_initial_state_gradient": initial_gradient,
                    "discrete_centered_eps": eps,
                    "discrete_centered_gradient": fd,
                    "relative_continuum_error": abs(gradient / window["analytic"] - 1),
                    "absolute_discrete_difference": abs(gradient - fd),
                })
    bound = max(row["relative_continuum_error"] for row in rows if row["dt"] == 0.25)
    fd_error = max(row["absolute_discrete_difference"] for row in rows)
    if bound > 1e-6 or fd_error > 8e-6:
        raise ValueError(f"reverse verification failed: {bound:.7g}/{fd_error:.7g}")
    return {"dt_025_max_relative_to_continuous": bound,
            "all_max_absolute_to_perturbed_discrete_flow": fd_error, "points": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_zip", type=Path)
    parser.add_argument("continuum_result", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        cell = source(args.source_zip, Path(directory))
        result = evaluate(cell, json.loads(args.continuum_result.read_text()))
    print(json.dumps(result, indent=2, allow_nan=False))
