"""All-coordinate adjoint and complete-state invariants before fitting."""
import time

import numpy as np

from common import diagnostics, sources, task, write_json
from model import ARMS, CELLS, GRID, TRAINABLE, Network, copy_parameters, initialize, solve


def qualify(output):
    began = time.perf_counter()
    x, y = task(870199, 4)
    rows, summaries, solve_errors = [], [], []
    predictions = []
    for arm in ARMS:
        model, p = Network(arm), initialize(870197)
        initial = model.forward(p, x)
        p['center'] = initial['features'].mean(0)
        p['scale'] = np.maximum(initial['features'].std(0), .001)
        run = model.forward(p, x, y, gradient=True)
        predictions.append(run['prediction'])
        block_norm = {k: float(np.linalg.norm(run['gradient'][k])) for k in TRAINABLE}
        for key in TRAINABLE:
            for index in np.ndindex(p[key].shape):
                eps = 1e-4
                plus, minus = copy_parameters(p), copy_parameters(p)
                plus[key][index] += eps
                minus[key][index] -= eps
                finite = (model.forward(plus, x, y)['loss']
                          -model.forward(minus, x, y)['loss'])/(2*eps)
                exact = float(run['gradient'][key][index])
                rows.append({'arm': arm, 'block': key, 'index': list(index),
                             'epsilon': eps, 'analytic': exact,
                             'finite_difference': finite, 'error': abs(exact-finite),
                             'passed': bool(abs(exact-finite) <= 3e-7+3e-5*abs(finite))})
        # A second, jointly coupled direction at a distinct parameter seed.
        p2 = initialize(870193)
        p2['center'], p2['scale'] = p['center'].copy(), p['scale'].copy()
        r2 = model.forward(p2, x, y, gradient=True)
        rng = np.random.default_rng(870191)
        direction = {k: rng.normal(size=p2[k].shape) for k in TRAINABLE}
        norm = np.sqrt(sum(np.sum(v*v) for v in direction.values()))
        direction = {k: v/norm for k, v in direction.items()}
        plus, minus = copy_parameters(p2), copy_parameters(p2)
        for key in TRAINABLE:
            plus[key] += 1e-5*direction[key]
            minus[key] -= 1e-5*direction[key]
        finite = (model.forward(plus, x, y)['loss']-model.forward(minus, x, y)['loss'])/2e-5
        analytic = sum(float(np.sum(r2['gradient'][k]*v)) for k, v in direction.items())
        negative_error = None
        if arm == 'moving_boundary':
            wrong = model.forward(p, x, y, gradient=True, omit_velocity_gradient=True)
            negative_error = max(float(abs(wrong['gradient'][k]-run['gradient'][k]).max())
                                 for k in TRAINABLE)
        up, down, _, _ = model.rates(np.array([[-29., -5., 5., 29.]]))
        rhs = np.random.default_rng(870189).uniform(size=up.shape)
        for transpose in (False, True):
            actual = solve(up, down, rhs, model.dt, transpose)
            for cell in range(CELLS):
                matrix = np.diag(1+model.dt*(up[0, cell]+down[0, cell]))
                matrix += np.diag(-model.dt*up[0, cell, :-1], -1)
                matrix += np.diag(-model.dt*down[0, cell, 1:], 1)
                expected = np.linalg.solve(matrix.T if transpose else matrix, rhs[0, cell])
                solve_errors.append(float(abs(actual[0, cell]-expected).max()))
        summaries.append({'arm': arm, **diagnostics(run), 'parameter_block_gradient_norms': block_norm,
                          'second_seed_direction_error': abs(analytic-finite),
                          'omitted_velocity_gradient_error': negative_error})
        print({'phase': 'qualify', 'arm': arm, 'coordinates': sum(p[k].size for k in TRAINABLE)}, flush=True)
    gates = {'all_322_coordinates': len(rows) == 322 and all(r['passed'] for r in rows),
             'all_parameter_blocks_nonzero': all(min(r['parameter_block_gradient_norms'].values()) > 1e-10 for r in summaries),
             'second_seed_directions': max(r['second_seed_direction_error'] for r in summaries) < 3e-6,
             'negative_control_detected': summaries[0]['omitted_velocity_gradient_error'] > 1e-7,
             'dense_solve_agreement': max(solve_errors) < 1e-11,
             'complete_mass_conserved': max(r['mass_error'] for r in summaries) < 1e-10,
             'nonnegative_state': min(r['minimum_state'] for r in summaries) >= -1e-13,
             'positive_boundary': min(r['boundary_range'][0] for r in summaries) > 0,
             'physical_coordinate_identity': summaries[0]['coordinate_error'] < 5e-15,
             'actual_boundary_motion': min(r['max_log_boundary_motion'] for r in summaries) > 1e-5,
             'actual_intercell_level_transmission': min(r['max_intercell_level_signal'] for r in summaries) > 1e-6,
             'different_physical_models': float(abs(predictions[0]-predictions[1]).max()) > 1e-7}
    result = {'passed': all(gates.values()), 'gates': gates, 'source_sha256': sources(),
              'model_summaries': summaries, 'coordinate_checks': rows,
              'maximum_coordinate_error': max(r['error'] for r in rows),
              'maximum_solve_error': max(solve_errors),
              'base_stored_state_scalars': CELLS*(GRID+2)+CELLS,
              'trainable_scalars_per_joint_arm': 161,
              'seconds': time.perf_counter()-began}
    write_json(output/'QUALIFICATION.json', result)
    return result
