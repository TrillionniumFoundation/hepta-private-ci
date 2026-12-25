"""Post-hoc geometry of saved v2 training states; no weight updates."""

import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.linalg import block_diag
from scipy.optimize import linprog
from scipy.special import ndtr

from verify_inverse_target import evaluate, raw_physical


def physical_jacobian(theta, horizon, reset):
    x, sigma, refractory, kappa = theta
    duration = horizon - refractory
    w, v = x / (sigma * np.sqrt(horizon)), (x + reset) / (sigma * np.sqrt(duration))
    pw, pv = np.exp(-w * w / 2) / np.sqrt(2 * np.pi), np.exp(-v * v / 2) / np.sqrt(2 * np.pi)
    risk_w = -4 * w * ndtr(-w)
    return np.array([
        [2 * kappa * x, 0, 0, x * x],
        [risk_w / (sigma * np.sqrt(horizon)), -risk_w * w / sigma, 0, 0],
        [-2 * pw / (sigma * np.sqrt(horizon)) - 2 * pv / (sigma * np.sqrt(duration)),
         2 * (w * pw + v * pv) / sigma, -v * pv / duration, 0],
        [pw * (1 - w * w) / (horizon * sigma * np.sqrt(horizon))
         + pv * (1 - v * v) / (duration * sigma * np.sqrt(duration)),
         -(w * pw * (1 - w * w) / horizon + v * pv * (1 - v * v) / duration) / sigma,
         v * pv * (3 - v * v) / (2 * duration**2), 0]])


def main():
    started = time.perf_counter()
    audit = Path(__file__).resolve().parent
    module = audit.parent / 'hcsn_continuation_20261218/inverse_target_learning'
    protocol = json.loads((module / 'protocol_v2.json').read_text())
    case = module / 'results/run_v2/seed_20261219_normalized_overcomplete'
    with np.load(case / 'arrays.npz', allow_pickle=False) as arrays:
        inputs, encoder, readout, bias, labels = (arrays[k] for k in ('X', 'A_final', 'B_initial', 'b_initial', 'labels'))
        _, physical, _, _ = evaluate(encoder, inputs, readout, bias, protocol)
        low, high = np.tile(protocol['physical_box']['lower'], 4), np.tile(protocol['physical_box']['upper'], 4)
        width = high - low
        records, max_fd_error = [], 0.0
        for sample in range(inputs.shape[1]):
            theta = physical[:, :, sample].reshape(-1)
            fraction = (theta - low) / width
            blocks = [physical_jacobian(row, protocol['physics']['horizon'], protocol['physics']['reset_margin'])
                      for row in physical[:, :, sample]]
            jacobian = block_diag(*blocks)
            for group, block in enumerate(blocks):
                local = physical[group, :, sample]
                numeric = np.empty((4, 4))
                for column in range(4):
                    step = 1e-6 * max(0.1, abs(local[column]))
                    plus, minus = local.copy(), local.copy()
                    plus[column] += step
                    minus[column] -= step
                    numeric[:, column] = (raw_physical(plus[None, :, None], protocol['physics']['horizon'], protocol['physics']['reset_margin']).ravel()
                        - raw_physical(minus[None, :, None], protocol['physics']['horizon'], protocol['physics']['reset_margin']).ravel()) / (2 * step)
                max_fd_error = max(max_fd_error, float(np.max(np.abs(numeric - block))))
            target = readout[labels[sample]] / 400
            original_velocity = np.linalg.solve(jacobian, target)
            normalized_velocity = original_velocity / width
            lower_bound, upper_bound = -0.5 * fraction, 0.5 * (1 - fraction)
            positive, negative = normalized_velocity > 0, normalized_velocity < 0
            first = upper_bound[positive] / normalized_velocity[positive]
            second = lower_bound[negative] / normalized_velocity[negative]
            original_step = float(min(first.min(initial=np.inf), second.min(initial=np.inf)))
            others = np.arange(readout.shape[0]) != labels[sample]
            margin = readout[labels[sample]][None, :] - readout[others]
            local_map = jacobian * width[None, :]
            inequality = np.column_stack((-margin @ local_map, np.ones(others.sum())))
            result = linprog(np.r_[np.zeros(len(theta)), -1.0], A_ub=inequality,
                b_ub=np.zeros(others.sum()), bounds=list(zip(lower_bound, upper_bound)) + [(0, None)],
                method='highs', options={'dual_feasibility_tolerance': 1e-9, 'primal_feasibility_tolerance': 1e-9})
            near = int(np.argmin(np.minimum(fraction, 1 - fraction)))
            row = {'sample': sample, 'label': int(labels[sample]),
                   'minimum_normalized_slack': float(np.minimum(fraction, 1 - fraction).min()),
                   'closest_coordinate': near, 'closest_theta': float(theta[near]),
                   'physical_jacobian_condition': float(np.linalg.cond(jacobian)),
                   'latent_jacobian_condition': float(np.linalg.cond(jacobian * (width * fraction * (1 - fraction))[None, :])),
                   'original_ray_linear_half_slack_eta': original_step,
                   'original_ray_margin_at_half_slack': original_step * float(np.min(margin @ target)),
                   'original_physical_velocity_at_closest_coordinate': float(original_velocity[near]),
                   'lp_success': bool(result.success), 'lp_status': result.message}
            if result.success:
                velocity = result.x[:-1]
                row.update({'lp_minimum_linearized_margin_gain': float(np.min(margin @ (local_map @ velocity))),
                            'lp_gamma': float(result.x[-1]),
                            'lp_physical_velocity_at_closest_coordinate': float((width * velocity)[near]),
                            'lp_primal_max_violation': float(np.maximum(inequality @ result.x, 0).max(initial=0)),
                            'lp_physical_direction': (width * velocity).tolist(), 'physical_jacobian': jacobian.tolist()})
            records.append(row)
    report = {'schema': 'hcsn.inverse-target.saved-state-geometry.v1',
              'scope': 'post-hoc analytic local geometry and LP directions; no inverse-target construction or candidate weight updates',
              'training_executed': False, 'heldout_used': False,
              'saved_arrays_sha256': hashlib.sha256((case / 'arrays.npz').read_bytes()).hexdigest(),
              'protocol_sha256': hashlib.sha256((module / 'protocol_v2.json').read_bytes()).hexdigest(),
              'diagnostic_source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'physical_jacobian_fd_max_absolute_error': max_fd_error, 'fraction_bound': 0.5,
              'records': records, 'wall_seconds': time.perf_counter() - started}
    (audit / 'INVERSE_TARGET_STALL_GEOMETRY.json').write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'derivative_error': max_fd_error,
                      'closest_sample': min(records, key=lambda row: row['minimum_normalized_slack']),
                      'all_lp_succeeded': all(row['lp_success'] for row in records)}))


if __name__ == '__main__':
    main()
