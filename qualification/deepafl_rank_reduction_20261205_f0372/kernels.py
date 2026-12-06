"""Exact algebraic rank reduction of a regularized residual subproblem.

This module does not truncate numerical singular values, grant ModelUpdate,
or claim equivalent floating-point answers for arbitrarily ill-conditioned data.
"""
import time

import numpy as np


def timed(call):
    wall, cpu = time.perf_counter(), time.process_time()
    value = call()
    return value, {'wall_seconds': time.perf_counter() - wall,
                   'cpu_seconds': time.process_time() - cpu}


def validate(f, residual, w, gamma):
    if not np.isfinite(gamma) or gamma <= 0:
        raise ValueError('gamma must be finite and strictly positive')
    if any(a.ndim != 2 or a.dtype != np.float64 for a in (f, residual, w)):
        raise ValueError('float64 matrices are required')
    if f.shape[0] != residual.shape[0] or w.shape[1] != residual.shape[1]:
        raise ValueError('incompatible matrix dimensions')
    if any(min(a.shape) == 0 or not np.isfinite(a).all() for a in (f, residual, w)):
        raise ValueError('nonempty finite matrices are required')


def eigen_psd(matrix):
    require_finite(matrix)
    values, vectors = np.linalg.eigh(matrix * 0.5 + matrix.T * 0.5)
    require_finite(values, vectors)
    if values.min() < -1e-10 * max(1.0, float(np.max(np.abs(matrix)))):
        raise ValueError('normal matrix is not numerically PSD')
    return np.maximum(values, 0), vectors


def require_finite(*arrays):
    if not all(np.isfinite(value).all() for value in arrays):
        raise ValueError('nonfinite intermediate or update; unsupported numeric range')


def dense_update(f, residual, w, gamma):
    validate(f, residual, w, gamma)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        a, c = f.T @ f, w @ w.T
        cross = f.T @ residual @ w.T
        require_finite(cross)
        av, aq = eigen_psd(a)
        cv, cq = eigen_psd(c)
        omega = aq @ ((aq.T @ cross @ cq) / (av[:, None] * cv[None, :] + gamma)) @ cq.T
        delta = f @ omega
        require_finite(omega, delta)
        return {'kind': 'dense', 'omega': omega, 'delta': delta}


def reduced_update(f, residual, w, gamma):
    validate(f, residual, w, gamma)
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        av, aq = eigen_psd(f.T @ f)
        u, singulars, vt = np.linalg.svd(w, full_matrices=False)
        require_finite(u, singulars, vt)
        # All min(d,c) directions are retained, including tiny nonzero singulars.
        # Each U belongs to this incoming W, not to a subsequently refitted head.
        numerator = (aq.T @ (f.T @ residual) @ vt.T) * singulars[None, :]
        left = aq @ (numerator / (av[:, None] * singulars[None, :]**2 + gamma))
        delta = (f @ left) @ u.T
        require_finite(left, delta)
        return {'kind': 'reduced', 'left': left, 'u': u, 'singulars': singulars, 'delta': delta}


def materialize(layer):
    if 'materialized_omega' in layer:
        return layer['materialized_omega']
    return layer['omega'] if layer['kind'] == 'dense' else layer['left'] @ layer['u'].T


def project(layer, matrix):
    if layer['kind'] == 'dense':
        return layer['omega'] @ matrix
    return layer['left'] @ (layer['u'].T @ matrix)


def stored_parameters(layer):
    if layer['kind'] == 'dense':
        return layer['omega'].size
    return layer['left'].size + layer['u'].size


def certificate(f, residual, w, gamma, layer):
    omega = materialize(layer)
    error = f @ omega @ w - residual
    gradient_half = f.T @ error @ w.T + gamma * omega
    rhs_norm = np.linalg.norm(f.T @ residual @ w.T)
    norm = np.linalg.norm(omega)
    # ||Omega - Omega*|| <= ||gradient_half|| / gamma, since H >= gamma I.
    absolute_bound = np.linalg.norm(gradient_half) / gamma
    return {'objective': float(np.sum(error**2) + gamma*np.sum(omega**2)),
            'stationarity_relative': float(np.linalg.norm(gradient_half) / max(1.0, rhs_norm)),
            'computed_residual_over_gamma': float(absolute_bound),
            'scaled_computed_residual_over_gamma': float(absolute_bound / max(1.0, norm)),
            'omega_norm': float(norm),
            'normal_condition_upper': float(1 + (np.linalg.norm(f, 2)*np.linalg.norm(w, 2))**2/gamma)}


def ridge(hidden, y, lam):
    return np.linalg.solve(hidden.T @ hidden + lam*np.eye(hidden.shape[1]), hidden.T @ y)


def fit_model(x, y, initial_map, maps, lam, gamma, method):
    if method not in {'dense', 'reduced'}:
        raise ValueError('unknown solver')
    costs = []
    hidden, cost = timed(lambda: np.tanh(x @ initial_map))
    costs.append({'phase': 'initial_features', **cost})
    head, cost = timed(lambda: ridge(hidden, y, lam))
    costs.append({'phase': 'initial_ridge', **cost})
    layers = []
    update = dense_update if method == 'dense' else reduced_update
    for index, b in enumerate(maps):
        f, cost = timed(lambda: np.tanh(hidden @ b))
        costs.append({'phase': 'residual_features', 'layer': index, **cost})
        layer, cost = timed(lambda: update(f, y - hidden @ head, head, gamma))
        costs.append({'phase': 'residual_solve_and_increment', 'layer': index, **cost})
        hidden, cost = timed(lambda: hidden + layer.pop('delta'))
        costs.append({'phase': 'feature_addition', 'layer': index, **cost})
        layers.append(layer)
        head, cost = timed(lambda: ridge(hidden, y, lam))
        costs.append({'phase': 'refit_ridge', 'layer': index, **cost})
    return {'layers': layers, 'head': head, 'training_hidden': hidden, 'component_costs': costs}


def forward(x, initial_map, maps, model):
    hidden = np.tanh(x @ initial_map)
    for b, layer in zip(maps, model['layers']):
        f = np.tanh(hidden @ b)
        if layer['kind'] == 'dense':
            hidden = hidden + f @ layer['omega']
        else:
            hidden = hidden + (f @ layer['left']) @ layer['u'].T
    return hidden @ model['head']


def compile_folded_two_layer(maps, model):
    if len(maps) != 2:
        raise ValueError('this exact folded baseline has two residual layers')
    first, second = model['layers']
    final_head = model['head']
    return {'cross': project(first, maps[1]), 'out0': project(first, final_head),
            'out1': project(second, final_head), 'head': final_head}


def forward_folded(x, initial_map, maps, compiled):
    # The SAME strongest simple folded expression is used for both solvers.
    # Its coefficients use the FINAL refitted head, not the incoming layer head.
    phi = np.tanh(x @ initial_map)
    first = np.tanh(phi @ maps[0])
    second = np.tanh(phi @ maps[1] + first @ compiled['cross'])
    return phi @ compiled['head'] + first @ compiled['out0'] + second @ compiled['out1']
