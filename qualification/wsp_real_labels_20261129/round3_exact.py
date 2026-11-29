"""Exact graph JVP compiler for the explicitly derivative-assisted arm."""
import numpy as np
import core
import round3_methods


def compile_exact(x, text, parent, labels, q, finite, parent_scores, full_gradient, epsilon):
    _, (u, v, an, bn) = core.scores(x, text, parent, cache=True)
    exact, relative_perturbations = [], []
    for direction in q:
        da, db = x@direction, text@direction
        du = (da-u*np.sum(da*u, axis=1, keepdims=True))/an
        dv = (db-v*np.sum(db*v, axis=1, keepdims=True))/bn
        response = 12*(du@v.T+u@dv.T)
        response -= response.mean(axis=1, keepdims=True)
        exact.append(response)
        relative_perturbations.append(float(max(
            np.max(epsilon*np.linalg.norm(da, axis=1)/an[:, 0]),
            np.max(epsilon*np.linalg.norm(db, axis=1)/bn[:, 0]))))
    exact = np.stack(exact, axis=-1)
    new = labels < 36
    residual = core.softmax(parent_scores[new])-np.eye(72)[labels[new]]
    projected = np.einsum('rij,ij->r', q, full_gradient)
    finite_gradient = np.einsum('nck,nc->k', finite[new], residual)/new.sum()
    delta, evidence = round3_methods.fisher_delta(exact, parent_scores, labels,
                                                 q, parent, full_gradient)
    evidence['exact_jvp_gradient_relative_error'] = evidence.pop('secant_gradient_relative_error')
    evidence.update({
        'compiler_jacobian': 'analytic original two-sided graph JVP',
        'finite_probes_used_for_compilation': False,
        'analytic_jvp_count': 16,
        'diagnostic_probe_epsilon': epsilon,
        'diagnostic_secant_gradient_relative_error': float(
            np.linalg.norm(finite_gradient-projected)/np.linalg.norm(projected)),
        'diagnostic_secant_jacobian_relative_error': float(
            np.linalg.norm(finite-exact)/np.linalg.norm(exact)),
        'maximum_direction_relative_embedding_perturbations': relative_perturbations,
    })
    return delta, evidence
