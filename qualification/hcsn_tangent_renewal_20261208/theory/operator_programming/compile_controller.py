"""Compile a sparse controller from observed boundaries and emitted fluxes.

The compiler takes no teacher weights, activity density, refractory history,
diffusion coefficient, labels, or gradient callback.  The input is a fully
observed finite trajectory and known controller/geometric constants.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def compile_controller(observation):
    """One least-squares solve for (W00, W11, B10), with rank diagnostics.

    Returns the emitted-to-controller flux correction as an auditable
    intermediate. The latter is a property of the declared midpoint-flux
    numerical scheme, not a general continuum identity.
    """
    start = time.perf_counter()
    b_after = np.asarray(observation['boundary_after'], dtype=float)
    emitted_flux = np.asarray(observation['emitted_flux'], dtype=float)
    forcing = np.asarray(observation['forcing'], dtype=float)
    initial_b = np.asarray(observation['initial_boundary'], dtype=float)
    tau = np.asarray(observation['controller_time'], dtype=float)
    baseline = np.asarray(observation['baseline'], dtype=float)
    dt = float(observation['dt'])
    upper = float(observation['upper'])
    ell = float(observation['lower_guard'])
    guard_upper = float(observation['upper_guard'])
    if b_after.ndim != 2 or b_after.shape[1] != 2 or len(b_after) < 3:
        raise ValueError('At least three post-step observations of two populations are required.')
    if emitted_flux.shape != b_after.shape or forcing.shape != b_after.shape:
        raise ValueError('Boundary, emitted-flux and forcing observations must have the same shape.')
    if initial_b.shape != (2,) or tau.shape != (2,) or baseline.shape != (2,):
        raise ValueError('Known per-population constants must have shape (2,).')
    fields = [b_after, emitted_flux, forcing, initial_b, tau, baseline,
              np.array([dt, upper, ell, guard_upper])]
    if not all(np.all(np.isfinite(v)) for v in fields):
        raise ValueError('All observations and known constants must be finite.')
    if dt <= 0 or np.any(tau <= 0) or not ell < guard_upper < upper:
        raise ValueError('Positive time constants and an ordered guard are required.')
    all_b = np.vstack([initial_b, b_after])
    if np.any(all_b <= ell) or np.any(all_b >= guard_upper):
        raise ValueError('Every observed boundary must lie strictly inside the guard.')
    if np.any(emitted_flux < 0):
        raise ValueError('Conservatively emitted event mass cannot be negative.')

    # Observations at physical t_0,...,t_T; controller rows are n=1,...,T-1.
    previous_b = all_b[:-2]
    current_b = all_b[1:-1]
    next_b = all_b[2:]
    previous_mid_b = (previous_b+current_b)/2
    correction = ((upper-previous_mid_b)/(upper-current_b))**2
    controller_flux = emitted_flux[:-1]*correction
    q_current = np.log((current_b-ell)/(guard_upper-current_b))
    q_next = np.log((next_b-ell)/(guard_upper-next_b))
    target = tau[None, :]*(q_next-q_current)/dt
    target -= baseline[None, :]+forcing[1:]-current_b

    design = np.zeros((len(current_b), 2, 3))
    design[:, 0, 0] = controller_flux[:, 0]
    design[:, 1, 1] = controller_flux[:, 1]
    design[:, 1, 2] = current_b[:, 0]
    matrix = design.reshape(-1, 3)
    rhs = target.reshape(-1)
    theta, residuals, rank, singular = np.linalg.lstsq(matrix, rhs, rcond=None)
    fit = matrix @ theta-rhs
    source_singular = np.linalg.svd(matrix[::2, :1], compute_uv=False)
    receiver_singular = np.linalg.svd(matrix[1::2, 1:], compute_uv=False)
    result = {
        'unknown_parameter_order': ['W[0,0]', 'W[1,1]', 'B[1,0]'],
        'compiled_parameters': theta.tolist(),
        'rows': int(len(rhs)), 'columns': int(matrix.shape[1]), 'rank': int(rank),
        'singular_values': singular.tolist(),
        'raw_condition_number': float(singular[0]/singular[-1]) if singular[-1] > 0 else None,
        'source_singular_values': source_singular.tolist(),
        'receiver_singular_values': receiver_singular.tolist(),
        'receiver_condition_number': (float(receiver_singular[0]/receiver_singular[-1])
                                      if receiver_singular[-1] > 0 else None),
        'maximum_equation_residual': float(abs(fit).max()),
        'residual_l2': float(np.linalg.norm(fit)),
        'lstsq_reported_residual_sums': residuals.tolist(),
        'used_controller_steps': [1, len(b_after)-1],
        'used_teacher_density_or_age': False,
        'used_teacher_weights': False,
        'used_diffusion_coefficient': False,
        'backprop_calls': 0, 'optimizer_updates': 0, 'least_squares_calls': 1,
        'controller_flux_reconstructed': controller_flux.tolist(),
        'compile_wall_seconds': time.perf_counter()-start,
    }
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    result = compile_controller(json.loads(arguments.input.read_text()))
    result['input_sha256'] = hashlib.sha256(arguments.input.read_bytes()).hexdigest()
    result['compiler_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    arguments.output.write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({key: result[key] for key in
                      ['compiled_parameters', 'rank', 'singular_values',
                       'raw_condition_number', 'maximum_equation_residual',
                       'compile_wall_seconds']}, indent=2))
