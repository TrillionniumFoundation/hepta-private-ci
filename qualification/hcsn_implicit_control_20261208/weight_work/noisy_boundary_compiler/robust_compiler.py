"""Retention-null-space fitting for the sealed strict-2+2 QVI family.

The task teacher and holdout never enter these fitting routines. Only the
declared target systems, exact retention rows, and public domains do.
"""
import itertools
import math
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize, nnls

UPSTREAM = Path(__file__).resolve().parents[2]/'math_work/coupled_boundary'
sys.path.insert(0, str(UPSTREAM))
import compiler as sealed_compiler


def stable_norm(array):
    return float(np.hypot.reduce(np.asarray(array, dtype=float).ravel()))


def retention_bases(design):
    bases, diagnostics = [], []
    for i in range(4):
        _, singular, vt = np.linalg.svd(design[:, i, :], full_matrices=True)
        rank = int(np.sum(singular > 1e-12*singular[0]))
        basis = vt[rank:].T
        bases.append(basis)
        diagnostics.append({'rank': rank, 'singular_values': singular,
                            'null_residual': float(np.max(abs(design[:, i, :]@basis)))})
    return bases, diagnostics


def contraction_coefficients(layer, weights, row):
    if row < 2:
        return np.r_[np.zeros(3), layer.value_control_bounds[row],
                     layer.boundary_control_bounds[row]]
    return np.r_[0., layer.value_control_bounds[row], layer.boundary_control_bounds[row],
                 layer.boundary_control_bounds[:2]*weights[:2]/weights[row]]


def signed_faces(coefficients):
    selected = np.flatnonzero(coefficients)
    result = np.zeros((2**len(selected), len(coefficients)))
    for i, signs in enumerate(itertools.product((-1., 1.), repeat=len(selected))):
        result[i, selected] = np.asarray(signs)*coefficients[selected]
    return result


def certify(layer, original, candidate, retention_design, retention_target, weights,
            contraction_budget=.75, maximum_change=.2, retention_tolerance=2e-10):
    errors = []
    row_bounds = sealed_compiler.weighted_row_bounds(layer, candidate, weights)
    change = stable_norm(candidate.rows-original.rows)
    retention_residual = float(np.max(abs(
        np.einsum('nij,ij->ni', retention_design, candidate.rows)-retention_target)))
    if not np.isfinite(row_bounds).all() or np.max(row_bounds) > contraction_budget:
        errors.append('weighted_contraction_budget')
    if not np.isfinite(change) or change > maximum_change:
        errors.append('edit_budget')
    if not np.isfinite(retention_residual) or retention_residual > retention_tolerance:
        errors.append('retention_equalities')
    domain = None
    try:
        _, gains, links = candidate.expand()
        domain = layer.domain(gains, links)
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        errors.append('execution_domain: '+str(error))
    return {'accepted': not errors, 'refusals': errors,
            'weighted_row_bounds': row_bounds, 'contraction_budget': contraction_budget,
            'edit_norm': change, 'maximum_change': maximum_change,
            'retention_preactivation_residual': retention_residual,
            'execution_contraction': None if domain is None else domain['contraction']}


def ridge_parameter(eta, observed_controls, limits, weights, row, budget, radius):
    cap = float(np.max(abs(observed_controls[:, row]))+eta)
    if cap >= limits[row]:
        raise ValueError('The declared noise ball reaches the control-domain boundary')
    atanh_lipschitz = 1/(1-(cap/limits[row])**2)
    beta = atanh_lipschitz+budget*weights[row]/np.min(weights)
    return (beta*eta/radius)**2, beta, atanh_lipschitz


def trust_row(A, y, theta0, N, coefficients, radius, budget):
    """Convex least-squares with a ball and all weighted-l1 affine faces.

    A,y already describe z in theta=theta0+N*z. A feasible unconstrained
    optimum is also the constrained optimum. Otherwise SLSQP starts at z=0.
    The final complete runtime certificate is checked by the caller.
    """
    rows = len(A)
    unconstrained, _, rank, singular = np.linalg.lstsq(A, y, rcond=1e-12)
    inner_radius = radius-1e-10*max(1., radius)
    inner_budget = budget-1e-10*max(1., budget)
    faces = signed_faces(coefficients)
    if (stable_norm(unconstrained) <= inner_radius
            and np.max(faces@(theta0+N@unconstrained)) <= inner_budget):
        return unconstrained, {'solver': 'feasible_unconstrained_global_optimum',
            'success': True, 'iterations': 0, 'rank': int(rank), 'singular_values': singular,
            'active_constraint_count': 0, 'objective_gap_upper_bound':
                2*radius*stable_norm(A.T@(A@unconstrained-y)/rows)}

    # t=z/inner_radius keeps the trust ball at unit scale.
    B = A*inner_radius
    M = B.T@B/rows
    g = -B.T@y/rows
    scale = max(float(np.linalg.norm(M, 2)), stable_norm(g), 1e-30)
    linear = faces@N*inner_radius/inner_budget
    rhs = (inner_budget-faces@theta0)/inner_budget
    constraints = [
        {'type': 'ineq', 'fun': lambda t: rhs-linear@t,
         'jac': lambda t: -linear},
        {'type': 'ineq', 'fun': lambda t: 1.-t@t,
         'jac': lambda t: -2*t}]
    result = minimize(lambda t: (.5*t@M@t+g@t)/scale,
        np.zeros(N.shape[1]), jac=lambda t: (M@t+g)/scale,
        constraints=constraints, method='SLSQP',
        options={'maxiter': 800, 'ftol': 1e-12, 'disp': False})
    t = result.x
    # A numerical convex optimality-gap bound from nonnegative multipliers.
    # For any feasible t and optimum t*: F(t)-F(t*) <=
    # 2||grad F+G'lambda|| - lambda*g_constraints(t), lambda>=0.
    inner_constraint_values = np.r_[linear@t-rhs, t@t-1.]
    # Evaluate the gap against the requested OUTER feasible set. A numerical
    # iterate can slightly violate an inward solver constraint yet still be
    # strictly feasible for this set; there is no clipping or domain change.
    constraint_values = np.r_[linear@t-(budget-faces@theta0)/inner_budget,
                              t@t-(radius/inner_radius)**2]
    constraint_jacobian = np.vstack([linear, 2*t])
    active = constraint_values > -1e-6
    gradient = M@t+g
    multipliers = np.zeros(len(constraint_values))
    if np.any(active):
        try:
            multipliers[active] = nnls(constraint_jacobian[active].T,
                                       -gradient, maxiter=1000)[0]
        except (RuntimeError, np.linalg.LinAlgError):
            pass
    stationary = gradient+constraint_jacobian.T@multipliers
    gap_bound = 2*radius/inner_radius*stable_norm(stationary)-float(multipliers@constraint_values)
    return inner_radius*t, {'solver': 'SLSQP', 'success': bool(result.success),
        'message': str(result.message), 'iterations': int(result.nit),
        'active_constraint_count': int(np.sum(active)),
        'max_inner_constraint_violation': float(max(0., inner_constraint_values.max())),
        'max_outer_constraint_violation': float(max(0., constraint_values.max())),
        'objective_gap_upper_bound': float(max(0., gap_bound)),
        'stationarity_norm': stable_norm(stationary), 'objective_scale': scale,
        'inner_radius': inner_radius, 'inner_contraction_budget': inner_budget}


def fit(layer, original, retention_design, retention_target, requested_design,
        requested_target, observed_requested_controls, bases, weights, eta, method,
        contraction_budget=.75, maximum_change=.2, radius=.1):
    if method == 'exact_projection':
        try:
            result = sealed_compiler.project_design(layer, original,
                np.concatenate([retention_design, requested_design]),
                np.concatenate([retention_target, requested_target]), weights,
                contraction_budget=contraction_budget, equality_tolerance=2e-10,
                maximum_change=maximum_change)
            program = result['program']
            certificate = certify(layer, original, program, retention_design,
                retention_target, weights, contraction_budget, maximum_change)
            return {'program': program, 'certificate': certificate,
                    'solver_records': [], 'accepted': certificate['accepted'],
                    'refusals': certificate['refusals'],
                    'exact_maximum_preactivation_residual': result['maximum_preactivation_residual']}
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            return {'program': None, 'accepted': False, 'refusals': [str(error)],
                    'solver_records': [], 'certificate': None}

    candidate = original.rows.copy()
    diagnostics = []
    solver_failures = []
    for i in range(4):
        N = bases[i]
        A = requested_design[:, i, :]@N
        y = requested_target[:, i]-requested_design[:, i, :]@original.rows[i]
        lam, beta, atanh = ridge_parameter(eta, observed_requested_controls,
            layer.limits, weights, i, contraction_budget, radius)
        regularization = lam if method == 'retention_ridge' else 0.
        singular = np.linalg.svd(A, compute_uv=False)
        if method == 'retention_trust':
            z, solver = trust_row(A, y, original.rows[i], N,
                contraction_coefficients(layer, weights, i), radius, contraction_budget)
            if not solver['success']:
                solver_failures.append('row_'+str(i)+'_optimizer: '+solver.get('message', 'failed'))
            if stable_norm(z) > radius:
                solver_failures.append('row_'+str(i)+'_trust_radius')
        elif method in ('retention_ls', 'retention_ridge'):
            if regularization == 0:
                z, _, rank, _ = np.linalg.lstsq(A, y, rcond=1e-12)
            else:
                augmented = np.vstack([A/math.sqrt(len(A)), math.sqrt(regularization)*np.eye(N.shape[1])])
                rhs = np.r_[y/math.sqrt(len(A)), np.zeros(N.shape[1])]
                z, _, rank, _ = np.linalg.lstsq(augmented, rhs, rcond=1e-12)
            solver = {'solver': 'augmented_svd' if regularization else 'svd',
                      'success': True, 'rank': int(rank)}
        else:
            raise ValueError('Unknown method: '+str(method))
        candidate[i] += N@z
        residual = A@z-y
        diagnostics.append({'row': i, 'z': z, 'singular_values': singular,
            'noise_aware_beta': beta, 'atanh_lipschitz': atanh,
            'regularization': regularization,
            'residual_norm': stable_norm(residual),
            'residual_maximum': float(np.max(abs(residual))),
            'objective': .5*float(residual@residual)/len(A)+.5*regularization*float(z@z),
            **solver})
    program = sealed_compiler.Program(candidate)
    certificate = certify(layer, original, program, retention_design, retention_target,
        weights, contraction_budget, maximum_change)
    refusals = certificate['refusals']+solver_failures
    return {'program': program, 'certificate': certificate,
            'solver_records': diagnostics, 'accepted': not refusals, 'refusals': refusals}
