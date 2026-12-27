"""Bounded synthetic checks; no model, training dataset, or stochastic claim."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np

L, GAMMA, RADIUS = 0.3, 1.0, 1.0
SQRT_Q = np.array([1., 2., 3., 4.])
CHECK_ATOL = 1e-13


def boundary(z):
    return np.array([z[0]+.25*np.sin(z[2])-.1,
                     z[1]+.125*(np.sin(z[2])+np.sin(z[3]))])


def jacobian(z):
    return np.array([[1., 0., .25*np.cos(z[2]), 0.],
                     [0., 1., .125*np.cos(z[2]), .125*np.cos(z[3])]])


def check(name, passed, records, **values):
    records.append({'name':name, 'passed':bool(passed), **values})
    if not passed:
        raise AssertionError(name)


def run_arm(name):
    z = np.zeros(4)
    r0 = float(np.linalg.norm(boundary(z)))
    eta_solver = .05 if name == 'inexact_linear' else 0.
    delta = .01 if name == 'perturbed_jacobian' else 0.
    beta = 1./(GAMMA-delta)
    eta = eta_solver+delta*beta
    q = (1.+eta)/2.
    kappa = L*beta*beta/2.
    checks, trace = [], []
    check('initial_curvature_budget', kappa*r0 <= (1.-eta)/2., checks,
          left=kappa*r0, right=(1.-eta)/2.)
    check('initial_ball_budget', beta*r0/(1.-q) < RADIUS, checks,
          length_bound=beta*r0/(1.-q), radius=RADIUS)
    total_length = 0.
    for iteration in range(20):
        c, a = boundary(z), jacobian(z)
        r = float(np.linalg.norm(c))
        if r <= 1e-12:
            break
        perturbed = a.copy()
        perturbed[:, :2] += delta*np.eye(2)
        step = -(1.-eta_solver)*perturbed.T@np.linalg.solve(perturbed@perturbed.T, c)
        step_norm = float(np.linalg.norm(step))
        true_linear = float(np.linalg.norm(a@step+c))
        next_z = z+step
        next_r = float(np.linalg.norm(boundary(next_z)))
        remainder = float(np.linalg.norm(boundary(next_z)-c-a@step))
        total_length += step_norm
        trace.append({'iteration':iteration, 'z_before':z.tolist(), 'z_after':next_z.tolist(),
                      'residual_before':r, 'residual_after':next_r,
                      'step_norm':step_norm, 'true_linear_residual':true_linear,
                      'taylor_remainder':remainder,
                      'protection_residual_after':float(boundary(next_z)[1])})
        check('linear_error_'+str(iteration), true_linear <= eta*r+CHECK_ATOL, checks)
        check('step_budget_'+str(iteration), step_norm <= beta*r+CHECK_ATOL, checks)
        check('taylor_'+str(iteration), remainder <= L*step_norm**2/2.+CHECK_ATOL, checks)
        check('nonlinear_recurrence_'+str(iteration), next_r <= eta*r+kappa*r*r+CHECK_ATOL, checks)
        check('inside_ball_'+str(iteration), np.linalg.norm(next_z) < RADIUS, checks)
        if name == 'exact':
            # Independently assemble original-coordinate, two-owner Gram.
            j = a*SQRT_Q[None, :]
            owner_columns = ([0, 2], [1, 3])
            gram = sum(j[:, ix]@np.diag(1./SQRT_Q[ix]**2)@j[:, ix].T
                       for ix in owner_columns)
            multiplier = np.linalg.solve(gram, c)
            theta_step = np.zeros(4)
            for ix in owner_columns:
                theta_step[ix] = -(j[:, ix].T@multiplier)/SQRT_Q[ix]**2
            check('weighted_two_owner_equivalence_'+str(iteration),
                  np.max(np.abs(theta_step*SQRT_Q-step)) <= CHECK_ATOL, checks)
        z = next_z
    check('converged_within_fixed_20_steps', np.linalg.norm(boundary(z)) <= 1e-12, checks)
    check('total_length_bound', total_length <= beta*r0/(1.-q)+CHECK_ATOL, checks)
    if name == 'exact':
        check('first_step_protection_not_exact', abs(trace[0]['protection_residual_after']) > 1e-12, checks)
    return {'name':name, 'eta_solver':eta_solver, 'jacobian_perturbation_bound':delta,
            'eta':eta, 'beta':beta, 'trace':trace, 'checks':checks,
            'endpoint':z.tolist(), 'endpoint_residual':boundary(z).tolist(),
            'path_length':total_length, 'passed':all(c['passed'] for c in checks)}


def run():
    started = time.perf_counter()
    arms = [run_arm(name) for name in ('exact', 'inexact_linear', 'perturbed_jacobian')]
    points = [np.array([0.,1.]), np.array([1./np.sqrt(2.),.5]),
              np.array([-1./np.sqrt(2.),.5])]
    counterexample = [{'point':p.tolist(), 'residual':float(p[0]**2+p[1]-1.),
                      'energy':float(p@p/2.)} for p in points]
    assert all(abs(p['residual']) <= CHECK_ATOL for p in counterexample)
    assert abs(counterexample[0]['energy']-.5) <= CHECK_ATOL
    assert all(abs(p['energy']-.375) <= CHECK_ATOL for p in counterexample[1:])
    return {'schema':'pft.nonlinear-boundary-synthetic.v1', 'passed':True,
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'numpy':np.__version__, 'python':platform.python_version(),
            'constants':{'jacobian_L':L,'minimum_singular_value':GAMMA,'radius':RADIUS,
                         'comparison_absolute_slack':CHECK_ATOL,'stop_residual':1e-12},
            'arms':arms,'global_energy_counterexample':counterexample,
            'wall_seconds':time.perf_counter()-started,
            'scope':'Three algorithm variants on one fixed four-parameter smooth synthetic problem and one explicit two-parameter counterexample. Floating-point checks of the stated derivation, not an interval proof or model experiment.',
            'llm_calls':0, 'model_parameters_trained':0, 'physical_owners':0}


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args=parser.parse_args()
    result=run()
    with args.output.open('x') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({'passed':result['passed'],'arms':len(result['arms']),
                      'wall_seconds':result['wall_seconds'],'llm_calls':0}))
