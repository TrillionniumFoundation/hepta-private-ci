"""Two explicit optimization implementations of the same frozen objective."""

import time

import numpy as np
from scipy.optimize import minimize

from objective import ConvexField, task_weights


def direct_fit(train, protection, mu, gamma, bias_only, options):
    objective = ConvexField(train, protection, mu, gamma, bias_only)
    zero = np.zeros(objective.shape, dtype=np.float64)
    wall, cpu = time.perf_counter(), time.process_time()
    result = minimize(objective.value_gradient, zero.ravel(), jac=True,
                      method='L-BFGS-B', options=options)
    fit_wall = time.perf_counter() - wall
    fit_cpu = time.process_time() - cpu
    value, gradient = objective.value_gradient(result.x)
    residual = float(np.linalg.norm(gradient))
    matrix = result.x.reshape(objective.shape).copy()
    return matrix, {'method': 'analytic_gradient_scipy_lbfgsb', 'mu': mu,
                    'gamma': gamma, 'bias_only': bias_only,
                    'iterations': int(result.nit), 'reported_nfev': int(result.nfev),
                    'solver_success': bool(result.success), 'solver_message': str(result.message),
                    'objective': value, 'gradient_l2': residual,
                    'formal_parameter_error_bound': residual / mu,
                    'formal_objective_gap_bound': residual * residual / (2 * mu),
                    'norm_frobenius': float(np.linalg.norm(matrix)),
                    'kernel_calls_including_final_check': objective.calls,
                    'row_evaluations_including_final_check': objective.row_evaluations,
                    'kernel_seconds_including_final_check': objective.kernel_seconds,
                    'fit_wall_seconds': fit_wall, 'fit_cpu_seconds': fit_cpu,
                    'numeric_residual_is_interval_bound': False}


def autodiff_fit(train, protection, mu, gamma, columns, options):
    import torch
    dtype = torch.float64
    z = torch.tensor(train['z'], dtype=dtype)
    phi = torch.tensor(train['phi'][:, :columns], dtype=dtype)
    labels = torch.tensor(train['y'], dtype=torch.long)
    w = torch.tensor(task_weights(train['task']), dtype=dtype)
    protect_z = torch.tensor(protection['z'], dtype=dtype)
    protect_phi = torch.tensor(protection['phi'][:, :columns], dtype=dtype)
    protect_w = torch.tensor(task_weights(protection['task']), dtype=dtype)
    lp0 = torch.log_softmax(protect_z, dim=1)
    p0 = lp0.exp()
    matrix = torch.zeros((z.shape[1], columns), dtype=dtype, requires_grad=True)
    optimizer = torch.optim.LBFGS([matrix], lr=1.0, max_iter=options['maxiter'],
                                 max_eval=options['maxfun'], history_size=options['maxcor'],
                                 tolerance_grad=options['gtol'], tolerance_change=options['ftol'],
                                 line_search_fn='strong_wolfe')
    calls = 0

    def closure():
        nonlocal calls
        optimizer.zero_grad(set_to_none=True)
        lp = torch.log_softmax(z + phi @ matrix.T, dim=1)
        protect_lp = torch.log_softmax(protect_z + protect_phi @ matrix.T, dim=1)
        ce = -(w * lp[torch.arange(len(z)), labels]).sum()
        kl = (protect_w * (p0 * (lp0 - protect_lp)).sum(dim=1)).sum()
        value = ce + gamma * kl + mu * (matrix * matrix).sum() / 2
        value.backward()
        calls += 1
        return value

    wall, cpu = time.perf_counter(), time.process_time()
    optimizer.step(closure)
    fit_wall = time.perf_counter() - wall
    fit_cpu = time.process_time() - cpu
    value = closure()
    gradient = matrix.grad.detach().numpy().copy()
    answer = matrix.detach().numpy().copy()
    direct = ConvexField(train, protection, mu, gamma, columns == 1)
    direct_value, direct_gradient = direct.value_gradient(answer.ravel())
    residual = float(np.linalg.norm(gradient))
    return answer, {'method': 'torch_autodiff_lbfgs', 'mu': mu, 'gamma': gamma,
                    'columns': columns, 'objective': float(value.detach()),
                    'gradient_l2': residual, 'formal_objective_gap_bound': residual ** 2 / (2 * mu),
                    'formal_parameter_error_bound': residual / mu,
                    'fit_wall_seconds': fit_wall, 'fit_cpu_seconds': fit_cpu,
                    'closure_calls_including_final_check': calls,
                    'row_evaluations_including_final_check': calls * (len(z) + len(protect_z)),
                    'direct_objective_difference': abs(direct_value - float(value.detach())),
                    'direct_gradient_max_difference': float(np.max(np.abs(direct_gradient - gradient.ravel()))),
                    'backbone_backward_calls': 0,
                    'comparison_scope': 'Same cached features, objective, initial zero, F64 and declared quasi-Newton limits; optimizer implementations and line searches differ.'}


def choose(candidates, evaluations, family, kl_limit, residual_limit):
    eligible = []
    for key, info in candidates.items():
        if info['family'] != family or info['fit']['gradient_l2'] > residual_limit:
            continue
        metrics = evaluations[key]
        if metrics['development']['kl'] <= kl_limit and metrics['protection']['kl'] <= kl_limit:
            eligible.append(key)
    return min(['parent'] + eligible,
               key=lambda key: (evaluations[key]['development']['nll'],
                                0 if key == 'parent' else 1, key))
