"""Frozen, single-attempt comparison for the same 33-dimensional convex problem."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback

ENTRY_WALL = time.monotonic()
ENTRY_CPU = time.process_time()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def load_field(path):
    spec = importlib.util.spec_from_file_location('frozen_field', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Objective:
    """Identical fun/jac cache policy for analytic and torch-gradient SLSQP."""

    def __init__(self, margins, sqrt_q, alpha, mode, np, expit, torch):
        self.np, self.expit, self.torch = np, expit, torch
        self.s, self.d, self.alpha, self.mode = margins, sqrt_q, alpha, mode
        self.cache = {}
        self.counts = {'objective_fun_requests': 0, 'objective_jac_requests': 0,
                       'constraint_fun_requests': 0, 'constraint_jac_requests': 0,
                       'objective_evaluations': 0, 'constraint_evaluations': 0,
                       'autograd_gradient_calls': 0, 'iteration_callbacks': 0}
        self.last_point = np.zeros_like(margins)
        if mode == 'autograd':
            self.ts = torch.tensor(margins, dtype=torch.float64, device='cpu')
            self.td = torch.tensor(sqrt_q, dtype=torch.float64, device='cpu')

    def evaluate(self, point, kind):
        np = self.np
        point = np.asarray(point, dtype=np.float64)
        self.last_point = point.copy()
        key = point.tobytes()
        cached = self.cache.get(kind)
        if cached is not None and cached[0] == key:
            return cached[1], cached[2].copy()
        self.counts[kind+'_evaluations'] += 1
        if self.mode == 'analytic':
            if kind == 'objective':
                value, gradient = .5*float(np.dot(point, point)), point.copy()
            else:
                shifted = self.s-self.d*point
                value = self.alpha-float(np.logaddexp(0., shifted).sum())
                gradient = self.d*self.expit(shifted)
        else:
            torch = self.torch
            variable = torch.tensor(point, dtype=torch.float64, device='cpu',
                                    requires_grad=True)
            if kind == 'objective':
                scalar = .5*torch.dot(variable, variable)
            else:
                shifted = self.ts-self.td*variable
                scalar = self.alpha-torch.logaddexp(torch.zeros_like(shifted), shifted).sum()
            gradient_tensor, = torch.autograd.grad(scalar, variable)
            self.counts['autograd_gradient_calls'] += 1
            value = float(scalar.detach())
            gradient = gradient_tensor.detach().numpy().copy()
        if not math.isfinite(value) or not np.isfinite(gradient).all():
            raise FloatingPointError('nonfinite objective or derivative')
        self.cache[kind] = (key, value, gradient.copy())
        return value, gradient

    def objective(self, point):
        self.counts['objective_fun_requests'] += 1
        return self.evaluate(point, 'objective')[0]

    def objective_jac(self, point):
        self.counts['objective_jac_requests'] += 1
        return self.evaluate(point, 'objective')[1]

    def constraint(self, point):
        self.counts['constraint_fun_requests'] += 1
        return self.evaluate(point, 'constraint')[0]

    def constraint_jac(self, point):
        self.counts['constraint_jac_requests'] += 1
        return self.evaluate(point, 'constraint')[1]


def assess(point, margins, sqrt_q, alpha, quality, np, expit, multiplier=None):
    point = np.asarray(point, dtype=np.float64)
    if not np.isfinite(point).all():
        return {'finite': False, 'quality_pass': False}
    loss = float(np.logaddexp(0., margins-sqrt_q*point).sum())
    energy = .5*float(np.dot(point, point))
    r = sqrt_q*expit(margins-sqrt_q*point)
    if multiplier is None:
        denominator = float(np.dot(r, r))
        multiplier = max(0., float(np.dot(point, r))/denominator) if denominator else 0.
    residual = point-multiplier*r
    lower = energy+multiplier*(loss-alpha)-.5*float(np.dot(residual, residual))
    gap = energy-lower
    relative_gap = gap/max(abs(energy), 1e-30)
    checks = {
        'loss_violation_within_numerical_comparison_tolerance':
            loss-alpha <= quality['absolute_loss_violation_max'],
        'coordinates_nonnegative_within_numerical_comparison_tolerance':
            float(point.min()) >= quality['minimum_coordinate_min'],
        'stationarity_small': float(np.max(np.abs(residual))) <= quality['stationarity_inf_max'],
        'relative_gap_small': -1e-10 <= relative_gap <= quality['relative_primal_dual_gap_max']
    }
    return {'finite': True, 'energy': energy, 'loss': loss,
            'path_probability': math.exp(-loss), 'loss_minus_alpha': loss-alpha,
            'strict_loss_feasible': loss <= alpha, 'minimum_coordinate': float(point.min()),
            'multiplier': float(multiplier), 'stationarity_inf': float(np.max(np.abs(residual))),
            'floating_dual_lower': lower, 'floating_primal_dual_gap': gap,
            'floating_relative_gap': relative_gap, 'checks': checks,
            'quality_pass': all(checks.values())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--fit-results', required=True)
    parser.add_argument('--field-source', required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    manifest_path = root/'SOURCE_MANIFEST.json'
    if sha256(manifest_path) != args.manifest_sha256:
        raise ValueError('external manifest identity mismatch')
    manifest = json.loads(manifest_path.read_text())
    for name, expected in manifest['source_sha256'].items():
        if sha256(root/name) != expected:
            raise ValueError('source identity mismatch: '+name)
    protocol = json.loads((root/'PROTOCOL.json').read_text())
    bound_inputs = {args.candidate: protocol['candidate_sha256'],
                    args.fit_results: protocol['fit_results_sha256'],
                    args.field_source: protocol['field_source_sha256']}
    for path, expected in bound_inputs.items():
        if sha256(path) != expected:
            raise ValueError('input identity mismatch: '+str(path))
    if any(os.environ.get(key) != '1' for key in
           ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')):
        raise ValueError('single-thread BLAS environment must be set before process start')
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    state = {'schema': 'pft.local-field.solver-comparison-results.v1', 'completed': False,
             'protocol_sha256': sha256(root/'PROTOCOL.json'),
             'manifest_sha256': args.manifest_sha256, 'methods': [],
             'backbone_evaluations': 0, 'third_panel_reads': 0, 'model_parameter_writes': 0,
             'scope': protocol['scope'], 'failure': None}
    try:
        import_wall, import_cpu = time.monotonic(), time.process_time()
        import numpy as np
        import scipy
        from scipy.optimize import minimize
        from scipy.special import expit
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        field = load_field(args.field_source)
        state['imports_and_thread_setup_wall_seconds'] = time.monotonic()-import_wall
        state['imports_and_thread_setup_cpu_seconds'] = time.process_time()-import_cpu
        state['software'] = {'python': platform.python_version(), 'machine': platform.machine(),
                             'numpy': np.__version__, 'scipy': scipy.__version__,
                             'torch': torch.__version__, 'torch_threads': torch.get_num_threads(),
                             'torch_interop_threads': torch.get_num_interop_threads(),
                             'torch_device': 'cpu', 'dtype': 'float64'}
        load_wall, load_cpu = time.monotonic(), time.process_time()
        with np.load(args.candidate, allow_pickle=False) as archive:
            q = np.array(archive['norms2'], dtype=np.float64)
            margins = np.array(archive['margins'], dtype=np.float64)
        alpha = float(json.loads(Path(args.fit_results).read_text())['alpha'])
        sqrt_q = np.sqrt(q)
        if (q.shape != (33,) or margins.shape != (33,) or not np.isfinite(q).all()
                or not np.all(q > 0) or not np.isfinite(margins).all()
                or not math.isfinite(alpha) or alpha <= 0):
            raise ValueError('frozen coefficient contract mismatch')
        state['input_preparation_wall_seconds'] = time.monotonic()-load_wall
        state['input_preparation_cpu_seconds'] = time.process_time()-load_cpu
        state['inputs'] = {'candidate_sha256': sha256(args.candidate),
                           'fit_results_sha256': sha256(args.fit_results),
                           'field_source_sha256': sha256(args.field_source),
                           'read_members': ['norms2', 'margins'], 'alpha': alpha,
                           'dimension': 33}
        warm_wall, warm_cpu = time.monotonic(), time.process_time()
        warm = torch.tensor(.25, dtype=torch.float64, requires_grad=True)
        warm_gradient, = torch.autograd.grad(.5*warm*warm, warm)
        if float(warm_gradient) != .25:
            raise ArithmeticError('autograd scalar warmup mismatch')
        state['warmup'] = {'autograd_gradient_calls': 1, 'fit_data_reads': 0,
                           'wall_seconds': time.monotonic()-warm_wall,
                           'cpu_seconds': time.process_time()-warm_cpu}
        for method in protocol['method_order']:
            record = {'method': method, 'attempt': 1, 'completed': False, 'failure': None}
            point, multiplier, objective = None, None, None
            method_wall, method_cpu = time.monotonic(), time.process_time()
            try:
                if method == 'monotone_dual':
                    amplitudes, multiplier, counts = field.solve_boundary(
                        margins, q, alpha, protocol['dual']['outer_steps'],
                        protocol['dual']['inner_steps'])
                    point = amplitudes/sqrt_q
                    record.update({'algorithm_counters': counts, 'autograd_gradient_calls': 0,
                                   'optimizer_success': True, 'optimizer_status': 0,
                                   'optimizer_message': 'fixed monotone root protocol completed'})
                else:
                    mode = 'analytic' if method == 'slsqp_analytic' else 'autograd'
                    objective = Objective(margins, sqrt_q, alpha, mode, np, expit, torch)
                    def callback(value):
                        objective.counts['iteration_callbacks'] += 1
                        if time.monotonic()-method_wall > protocol['slsqp']['method_wall_limit_seconds']:
                            raise TimeoutError('frozen per-method wall budget exceeded')
                    result = minimize(objective.objective, np.zeros(33, dtype=np.float64),
                        jac=objective.objective_jac, method='SLSQP', bounds=[(0., None)]*33,
                        constraints=[{'type': 'ineq', 'fun': objective.constraint,
                                      'jac': objective.constraint_jac}], callback=callback,
                        options={'maxiter': protocol['slsqp']['maxiter'],
                                 'ftol': protocol['slsqp']['ftol'], 'disp': False})
                    point = np.array(result.x, dtype=np.float64)
                    record.update({'optimizer_success': bool(result.success),
                                   'optimizer_status': int(result.status),
                                   'optimizer_message': str(result.message),
                                   'iterations': int(result.nit), 'nfev': int(result.nfev),
                                   'njev': int(result.njev)})
                record['completed'] = True
            except Exception as error:
                record['failure'] = {'type': type(error).__name__, 'message': str(error),
                                     'traceback': traceback.format_exc()}
                if objective is not None:
                    point = objective.last_point.copy()
            record['solver_wall_seconds'] = time.monotonic()-method_wall
            record['solver_cpu_seconds'] = time.process_time()-method_cpu
            if objective is not None:
                record['algorithm_counters'] = objective.counts
                record['autograd_gradient_calls'] = objective.counts['autograd_gradient_calls']
            if point is not None:
                validation_wall, validation_cpu = time.monotonic(), time.process_time()
                record['assessment'] = assess(point, margins, sqrt_q, alpha, protocol['quality'],
                                              np, expit, multiplier)
                record['scaled_coefficients_b'] = point.tolist()
                record['validation_wall_seconds'] = time.monotonic()-validation_wall
                record['validation_cpu_seconds'] = time.process_time()-validation_cpu
            state['methods'].append(record)
            save(output/(method+'.json'), record)
        state['attempted_method_count'] = len(state['methods'])
        state['completed'] = (len(state['methods']) == len(protocol['method_order'])
                              and all(item['completed'] for item in state['methods']))
    except Exception as error:
        state['failure'] = {'type': type(error).__name__, 'message': str(error),
                            'traceback': traceback.format_exc()}
    finally:
        state['inputs_unchanged'] = {str(Path(path).name): sha256(path) == expected
                                     for path, expected in bound_inputs.items()}
        state['total_wall_seconds'] = time.monotonic()-ENTRY_WALL
        state['total_cpu_seconds'] = time.process_time()-ENTRY_CPU
        state['comparison_quality_all_methods'] = all(
            item['completed'] and item.get('assessment', {}).get('quality_pass', False)
            for item in state['methods']
        ) and len(state['methods']) == 3
        state['scientific_candidate_changed'] = False
        save(output/'RESULTS.json', state)
    print(json.dumps({'completed': state['completed'],
                      'comparison_quality_all_methods': state['comparison_quality_all_methods'],
                      'failure': state['failure']}, sort_keys=True, allow_nan=False))
    return 0 if state['completed'] and all(state['inputs_unchanged'].values()) else 1


if __name__ == '__main__':
    sys.exit(main())
