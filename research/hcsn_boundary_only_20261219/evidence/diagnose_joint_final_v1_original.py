"""Post-qualification derivative diagnostics; no optimizer or parameter fitting."""

import hashlib
import json
import os
from pathlib import Path
import sys
import time

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[name] = '1'
sys.dont_write_bytecode = True
BASE = Path('/tmp/hepta-hcsn-56b131d0779f/local_cpu_fallback_v1')
sys.path.insert(0, str(BASE / 'source/research/hcsn_boundary_only_20261219'))
import numpy as np
import run_experiment as frozen


def diagnose(seed):
    started = time.perf_counter()
    record_path = BASE / 'results' / ('seed_' + str(seed) + '.json')
    array_path = record_path.with_suffix('.npz')
    record = json.loads(record_path.read_text())['event_learning_joint']
    data = np.load(array_path)
    u, x, b, target = [data['bp_joint_train_' + key] for key in ('u', 'x', 'b', 'e')]
    config, _, _ = frozen.configuration()
    values = np.asarray(record['learned_parameters'])
    spec = frozen.PROTOCOL['event_learning_joint']
    denominator = spec['loss_scale'] ** 2 * u.shape[0] * u.shape[1]
    calls = {'forward_trajectories': 0, 'reverse_trajectories': 0, 'optimizer_calls': 0}

    def evaluate(theta, reverse=False):
        candidate = frozen.with_parameters(config, theta, joint=True)
        loss, gradient, predictions = 0., np.zeros(5), []
        for i in range(len(u)):
            trace = frozen.model.forward(candidate, u[i], x[i, 0], b[i, 0])
            calls['forward_trajectories'] += 1
            error = trace['e'][:, 1] - target[i, :, 1]
            loss += .5 * float(error @ error) / denominator
            predictions.append(trace['e'][:, 1])
            if reverse:
                ebar = np.zeros_like(trace['e'])
                ebar[:, 1] = error / denominator
                adjoint = frozen.model.reverse(trace, np.zeros(trace['x'].shape[1]), np.zeros(2), ebar)
                calls['reverse_trajectories'] += 1
                gradient += [adjoint['W'][1, 0], *adjoint['channels'][1], *adjoint['H'][0, :2]]
        return loss, gradient, np.asarray(predictions).ravel()

    loss, gradient, prediction = evaluate(values, True)
    checks, jacobian = [], None
    for epsilon in (1e-5, 1e-6):
        finite, jacobian = np.zeros(5), np.zeros((prediction.size, 5))
        for j in range(5):
            displacement = np.zeros(5)
            displacement[j] = epsilon
            plus = evaluate(values + displacement)
            minus = evaluate(values - displacement)
            finite[j] = (plus[0] - minus[0]) / (2 * epsilon)
            jacobian[:, j] = (plus[2] - minus[2]) / (2 * epsilon * np.sqrt(denominator))
        checks.append({'epsilon': epsilon, 'finite_difference': finite.tolist(),
                       'max_absolute_error': float(np.max(np.abs(finite - gradient)))})
    singular = np.linalg.svd(jacobian, compute_uv=False)
    bounds = np.asarray(spec['bounds'])
    projected = gradient.copy()
    projected[(values <= bounds[:, 0] + 1e-12) & (gradient > 0)] = 0
    projected[(values >= bounds[:, 1] - 1e-12) & (gradient < 0)] = 0
    probe = np.clip(values - projected, bounds[:, 0], bounds[:, 1])
    probe_loss = evaluate(probe)[0]
    return {'seed': seed, 'source_commit': '02f19cdf8a9dd6a674a2e4030fdf15bfd1b161ba',
            'source_result_sha256': hashlib.sha256(record_path.read_bytes()).hexdigest(),
            'source_arrays_sha256': hashlib.sha256(array_path.read_bytes()).hexdigest(),
            'parameters': values.tolist(), 'loss': loss,
            'saved_loss': record['final_train_loss'], 'analytic_gradient': gradient.tolist(),
            'finite_difference_checks': checks,
            'projected_gradient_inf_norm': float(np.max(np.abs(projected))),
            'scaled_residual_jacobian_singular_values': singular.tolist(),
            'scaled_residual_jacobian_condition_number': float(singular[0] / singular[-1]),
            'single_feasible_descent_probe': {'step': 1.0, 'parameters': probe.tolist(),
                                             'loss': probe_loss, 'change': probe_loss - loss},
            'counts': calls, 'elapsed_seconds': time.perf_counter() - started,
            'scope': 'Post hoc diagnostic using saved training probes. Central differences evaluate the smooth model extension near optimization bounds. No optimization, no new training, no changed qualification gates or results. Local Jacobian conditioning is not a global identifiability proof.'}


if __name__ == '__main__':
    output = Path('/tmp/hepta-hcsn-56b131d0779f/joint_failure_diagnostics_v1')
    output.mkdir(exist_ok=False)
    (output / Path(__file__).name).write_bytes(Path(__file__).read_bytes())
    results = [diagnose(seed) for seed in (1301, 1303)]
    (output / 'diagnostics.json').write_text(json.dumps(results, indent=2, allow_nan=False) + '\n')
    for result in results:
        print(json.dumps({key: result[key] for key in ('seed', 'finite_difference_checks', 'projected_gradient_inf_norm', 'scaled_residual_jacobian_condition_number', 'single_feasible_descent_probe')}))
