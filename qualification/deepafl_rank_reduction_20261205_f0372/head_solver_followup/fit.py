"""Independent four-arm analytic fit; no parent edits or monkeypatching."""
import time

import numpy as np
from scipy.linalg import cholesky, lu_factor, lu_solve, solve_triangular


def finite(*arrays):
    if not all(np.isfinite(value).all() for value in arrays):
        raise ValueError('nonfinite input, intermediate or output')


def matrix(*arrays):
    if any(a.ndim != 2 or a.dtype != np.float64 or min(a.shape) == 0 for a in arrays):
        raise ValueError('nonempty float64 matrices are required')
    finite(*arrays)


def positive(value, name):
    if not isinstance(value, (int, float, np.integer, np.floating)) or not np.isfinite(value) or value <= 0:
        raise ValueError(name + ' must be finite and strictly positive')


def clocked(costs, phase, call, layer=None):
    wall, cpu = time.perf_counter(), time.process_time()
    item = {'phase': phase, 'layer': layer, 'completed': False}
    try:
        result = call()
        item['completed'] = True
        return result
    finally:
        item.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        costs.append(item)


def ridge(hidden, targets, lam, method, costs, layer):
    """Same Gram/cross operations for LU and Cholesky; no jitter or fallback."""
    def common():
        positive(lam, 'lambda')
        matrix(hidden, targets)
        if hidden.shape[0] != targets.shape[0]:
            raise ValueError('incompatible ridge dimensions')
        if method not in ('lu', 'cholesky'):
            raise ValueError('unknown head solver')
        normal = hidden.T @ hidden + lam * np.eye(hidden.shape[1])
        cross = hidden.T @ targets
        finite(normal, cross)
        return normal, cross

    with np.errstate(over='raise', invalid='raise', divide='raise'):
        normal, cross = clocked(costs, 'ridge_common_validation_gram_cross', common, layer)
        if method == 'lu':
            factor, pivots = clocked(costs, 'ridge_lu_factor',
                lambda: lu_factor(normal, overwrite_a=False, check_finite=False), layer)
            finite(factor)
            head = clocked(costs, 'ridge_lu_solve',
                lambda: lu_solve((factor, pivots), cross, overwrite_b=False, check_finite=False), layer)
        else:
            factor = clocked(costs, 'ridge_cholesky_factor',
                lambda: cholesky(normal, lower=True, overwrite_a=False, check_finite=False), layer)
            finite(factor)
            intermediate = clocked(costs, 'ridge_triangular_forward',
                lambda: solve_triangular(factor, cross, lower=True, check_finite=False), layer)
            finite(intermediate)
            head = clocked(costs, 'ridge_triangular_backward',
                lambda: solve_triangular(factor, intermediate, lower=True, trans='T', check_finite=False), layer)
        finite(head)
        return head


def fit_model(x, y, initial_map, maps, lam, gamma, residual_method, head_method, kernel, costs):
    """All validation, features, three heads and two residual updates are timed."""
    positive(lam, 'lambda')
    positive(gamma, 'gamma')
    matrix(x, y, initial_map, *maps)
    if residual_method not in ('dense', 'reduced') or head_method not in ('lu', 'cholesky'):
        raise ValueError('unknown solver')
    if x.shape[0] != y.shape[0] or x.shape[1] != initial_map.shape[0] or len(maps) != 2:
        raise ValueError('incompatible fit dimensions')
    if any(b.shape[0] != initial_map.shape[1] for b in maps):
        raise ValueError('incompatible map dimensions')
    update = kernel.dense_update if residual_method == 'dense' else kernel.reduced_update
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        hidden = clocked(costs, 'initial_features', lambda: np.tanh(x @ initial_map))
        finite(hidden)
        head = clocked(costs, 'ridge_total', lambda: ridge(hidden, y, lam, head_method, costs, -1), -1)
        layers = []
        for index, b in enumerate(maps):
            features = clocked(costs, 'residual_features', lambda: np.tanh(hidden @ b), index)
            finite(features)
            layer = clocked(costs, 'residual_solve_and_increment',
                lambda: update(features, y - hidden @ head, head, gamma), index)
            hidden = clocked(costs, 'feature_addition', lambda: hidden + layer.pop('delta'), index)
            finite(hidden)
            layers.append(layer)
            head = clocked(costs, 'ridge_total',
                lambda: ridge(hidden, y, lam, head_method, costs, index), index)
    return {'layers': layers, 'head': head, 'training_hidden': hidden}


def hidden_forward(x, initial_map, maps, model):
    with np.errstate(over='raise', invalid='raise', divide='raise'):
        hidden = np.tanh(x @ initial_map)
        for b, layer in zip(maps, model['layers']):
            features = np.tanh(hidden @ b)
            if layer['kind'] == 'dense':
                hidden = hidden + features @ layer['omega']
            else:
                hidden = hidden + (features @ layer['left']) @ layer['u'].T
        finite(hidden)
        return hidden
