"""Independent ODE and all-state impulse-control checks of the construction."""

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from scipy.integrate import solve_bvp
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

from nonlinear_channels import (Model, primitives, drift, reward, reward_derivative,
    coefficient, value, value_derivatives, channels, matched_cost, cost_derivative,
    boundary_from_cost, force_decomposition, risk_force_derivative_in_h)


def independent_value_bvp(cost, model, protocol):
    """Solve two reset-matched BVPs with an unknown lower free boundary."""
    right = protocol['bvp_upper_endpoint']
    reset = model.reset
    guess = protocol['bvp_initial_boundary_guess']
    x = np.linspace(0, 1, 151)

    def equation(x, w, p):
        boundary = p[0]
        y1 = boundary+(reset-boundary)*x
        y2 = reset+(right-reset)*x
        result = np.empty_like(w)
        result[0] = (reset-boundary)*w[1]
        result[1] = (reset-boundary)*(model.discount*w[0]-drift(y1, model)*w[1]-reward(y1, model))/model.diffusion
        result[2] = (right-reset)*w[3]
        result[3] = (right-reset)*(model.discount*w[2]-drift(y2, model)*w[3]-reward(y2, model))/model.diffusion
        return result

    def conditions(left, right_values, p):
        return np.array([left[1], right_values[0]-left[2],
                         right_values[1]-left[3],
                         left[0]+cost-model.renewal_discount*left[2],
                         right_values[2]-primitives(right, model)[0]])

    y1 = guess+(reset-guess)*x
    y2 = reset+(right-reset)*x
    initial = np.stack([primitives(y1, model)[0], primitives(y1, model)[1],
                        primitives(y2, model)[0], primitives(y2, model)[1]])
    sol = solve_bvp(equation, conditions, x, initial, p=[guess],
                    tol=protocol['bvp_tolerance'], max_nodes=20000)
    if not sol.success:
        raise ArithmeticError('Independent free-boundary BVP failed: '+sol.message)
    boundary = float(sol.p[0])
    grid1 = np.linspace(boundary, reset, 251)
    grid2 = np.linspace(reset, right, 501)
    got = np.concatenate([sol.sol((grid1-boundary)/(reset-boundary))[0],
                          sol.sol((grid2-reset)/(right-reset))[2]])
    grid = np.concatenate([grid1, grid2])
    exact = value(grid, boundary, model)
    return {'boundary': boundary, 'maximum_value_error': float(np.max(abs(got-exact))),
            'upper_boundary_truncation': float(abs(coefficient(boundary, model)*primitives(right, model)[3])),
            'maximum_solver_residual': float(np.max(sol.rms_residuals)),
            'mesh_nodes': len(sol.x),
            'boundary_condition_residual': float(np.max(abs(conditions(sol.y[:, 0], sol.y[:, -1], sol.p))))}


def independent_risk_bvp(boundary, model, right):
    y = np.linspace(boundary, right, 251)
    def fun(y, w):
        return np.stack([w[1], (model.discount*w[0]-drift(y, model)*w[1])/model.diffusion])
    def bc(left, end):
        return np.array([left[0]-1, end[0]])
    guess = np.exp(-(y-boundary))
    sol = solve_bvp(fun, bc, y, np.stack([guess, -guess]), tol=1e-10, max_nodes=20000)
    if not sol.success:
        raise ArithmeticError('Independent first-passage BVP failed: '+sol.message)
    probe = np.linspace(boundary, right, 501)
    h = sol.sol(probe)[0]
    ha = float(sol.sol(model.reset)[0])
    count = h/(1-model.renewal_discount*ha)
    _, exact_h, exact_count = channels(probe, boundary, model)
    return {'first_passage_maximum_error': float(np.max(abs(h-exact_h))),
            'renewal_count_maximum_error': float(np.max(abs(count-exact_count))),
            'solver_residual': float(np.max(sol.rms_residuals))}


def howard(nodes, target_boundary, model, endpoints):
    """All-state CTMC impulse policy iteration; no threshold is supplied."""
    y = np.linspace(*endpoints, nodes)
    h = y[1]-y[0]
    reset_index = int(np.argmin(abs(y-model.reset)))
    if abs(y[reset_index]-model.reset) > 1e-12:
        raise ArithmeticError('The frozen grid must contain the reset point exactly.')
    mu = drift(y, model)
    up = model.diffusion/h**2+mu/(2*h)
    down = model.diffusion/h**2-mu/(2*h)
    if min(up.min(), down.min()) <= 0:
        raise ArithmeticError('Central CTMC rates are not positive on the frozen grid.')
    generator = lil_matrix((nodes, nodes))
    generator[0, 0] = -2*model.diffusion/h**2
    generator[0, 1] = 2*model.diffusion/h**2
    for j in range(1, nodes-1):
        generator[j, j-1] = down[j]
        generator[j, j] = -up[j]-down[j]
        generator[j, j+1] = up[j]
    generator = generator.tocsr()
    g = reward(y, model)
    cost = float(matched_cost(target_boundary, model))
    action = np.zeros(nodes, dtype=bool)
    history = []
    solution = None
    for iteration in range(100):
        matrix = (-generator).tolil()
        rhs = g.copy()
        for j in range(nodes-1):
            if action[j]:
                matrix.rows[j] = [j, reset_index] if j != reset_index else [j]
                matrix.data[j] = [1., -model.renewal_discount] if j != reset_index else [1-model.renewal_discount]
                rhs[j] = -cost
            else:
                matrix[j, j] += model.discount
        matrix.rows[-1] = [nodes-1]
        matrix.data[-1] = [1.]
        rhs[-1] = float(primitives(y[-1], model)[0])
        solution = spsolve(matrix.tocsr(), rhs)
        continuation = generator@solution-model.discount*solution+g
        intervention = model.renewal_discount*solution[reset_index]-cost-solution
        new_action = intervention > continuation+1e-11
        new_action[-1] = False
        history.append({'iteration': iteration, 'action_nodes': int(action.sum()),
                        'changed_nodes': int(np.count_nonzero(new_action != action))})
        if np.array_equal(action, new_action):
            break
        action = new_action
    else:
        raise ArithmeticError('Howard policy iteration did not converge.')
    exact = np.where(y <= target_boundary, value(target_boundary, target_boundary, model),
                     value(y, target_boundary, model))
    indexes = np.flatnonzero(action)
    contiguous = bool(len(indexes) and np.array_equal(indexes, np.arange(indexes[-1]+1)))
    residual = np.maximum(continuation[:-1], intervention[:-1])
    if np.max(abs(residual)) >= 2e-8:
        raise ArithmeticError('The all-state CTMC QVI residual exceeds the fixed numerical allowance.')
    return {'nodes': nodes, 'spacing': float(h), 'iterations': len(history),
            'cost': cost, 'maximum_value_error': float(np.max(abs(solution-exact))),
            'QVI_maximum_residual': float(np.max(abs(residual))),
            'threshold_emerged_without_policy_restriction': contiguous,
            'last_action_node': float(y[indexes[-1]]) if len(indexes) else None,
            'first_continuation_node': float(y[indexes[-1]+1]) if len(indexes) else None,
            'history': history, 'far_field_terminal_error': float(abs(coefficient(target_boundary, model)*primitives(y[-1], model)[3]))}


def run(output):
    start = time.perf_counter()
    root = Path(__file__).resolve().parent
    protocol_bytes = (root/'PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_bytes)
    model = Model(**protocol['parameters'])
    result = {'scope': protocol['scope'], 'protocol_sha256_before_calculation': hashlib.sha256(protocol_bytes).hexdigest(),
              'parameters': asdict(model), 'boundary_cases': []}
    try:
        for boundary in protocol['target_boundaries']:
            y = np.linspace(boundary, 8, 1001)
            f, fp, fpp, h, hp, hpp = primitives(y, model)
            up, upp = value_derivatives(y, boundary, model)
            cost = float(matched_cost(boundary, model))
            _, _, count = channels(y, boundary, model)
            restoring, panic, background = force_decomposition(y, boundary, model)
            risk_gradient = risk_force_derivative_in_h(h, boundary, model)
            eps = 1e-6
            plus = boundary_from_cost(cost+eps, model, (-.1, .32))
            minus = boundary_from_cost(cost-eps, model, (-.1, .32))
            envelope_fd = (value(y, plus, model)-value(y, minus, model))/(2*eps)
            bvp = independent_value_bvp(cost, model, protocol)
            risk_bvp = independent_risk_bvp(boundary, model, protocol['bvp_upper_endpoint'])
            action_y = np.linspace(model.lower_reflection, boundary, 201)
            action_residual = reward(action_y, model)-model.discount*value(boundary, boundary, model)
            row = {'boundary': boundary, 'cost': cost, 'cost_derivative': float(cost_derivative(boundary, model)),
                   'risk_generator_error': float(np.max(abs(model.diffusion*hpp+drift(y, model)*hp-model.discount*h))),
                   'value_generator_error': float(np.max(abs(model.diffusion*upp+drift(y, model)*up-model.discount*value(y, boundary, model)+reward(y, model)))),
                   'smooth_pasting_error': float(abs(value_derivatives(boundary, boundary, model)[0])),
                   'minimum_continuation_value_derivative': float(up.min()),
                   'maximum_action_generator_residual': float(action_residual.max()),
                   'minimum_reward_derivative': float(reward_derivative(np.linspace(model.lower_reflection, 8, 1001), model).min()),
                   'force_identity_error': float(np.max(abs(restoring-panic+background-drift(y, model)))),
                   'minimum_risk_force': float(panic.min()),
                   'minimum_risk_force_derivative_in_h': float(risk_gradient.min()),
                   'cost_envelope_fd_error': float(np.max(abs(envelope_fd+count))),
                   'mean_active_time_upper_bound': float((model.reset-boundary)/(model.discount/model.kappa-model.diffusion*model.kappa)),
                   'independent_value_BVP': bvp, 'independent_risk_BVP': risk_bvp}
            bvp['boundary_error_to_target'] = abs(bvp['boundary']-boundary)
            result['boundary_cases'].append(row)
        result['all_state_Howard'] = [howard(n, protocol['howard_target_boundary'], model, protocol['howard_domain'])
                                      for n in protocol['howard_grid_points']]
        gates = protocol['fixed_gates']
        rows = result['boundary_cases']
        howard_rows = result['all_state_Howard']
        errors = [x['maximum_value_error'] for x in howard_rows]
        result['gates'] = {
            'generator': all(max(x['risk_generator_error'], x['value_generator_error']) < gates['generator_max_residual'] for x in rows),
            'unknown_boundary_BVP': all(x['independent_value_BVP']['boundary_error_to_target'] < gates['bvp_boundary_error'] for x in rows),
            'value_and_risk_BVP': all(max(x['independent_value_BVP']['maximum_value_error'], x['independent_risk_BVP']['renewal_count_maximum_error']) < gates['bvp_value_error'] for x in rows),
            'positive_cost_and_QVI_signs': all(x['cost'] > 0 and x['cost_derivative'] < 0 and x['maximum_action_generator_residual'] < 0 and x['minimum_reward_derivative'] > 0 and x['minimum_continuation_value_derivative'] > -1e-12 for x in rows),
            'force_identity_and_positive_risk': all(x['force_identity_error'] < gates['force_identity_error'] and x['minimum_risk_force'] >= 0 and x['minimum_risk_force_derivative_in_h'] > 0 for x in rows),
            'cost_envelope': all(x['cost_envelope_fd_error'] < gates['cost_envelope_fd_error'] for x in rows),
            'Howard_convergence_and_unrestricted_threshold': all(b<a for a,b in zip(errors, errors[1:])) and all(x['threshold_emerged_without_policy_restriction'] for x in howard_rows)}
        result['all_gates_passed'] = bool(all(result['gates'].values()))
    except Exception as exc:
        result['failure'] = {'type': type(exc).__name__, 'message': str(exc)}
        result['all_gates_passed'] = False
    result['wall_seconds'] = time.perf_counter()-start
    result['source_sha256'] = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                              for name in ['PROTOCOL.json', 'nonlinear_channels.py', 'verify_nonlinear_channels.py']}
    Path(output).write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))
    if not result['all_gates_passed']:
        raise ArithmeticError('An exploratory nonlinear-channel gate failed; complete result retained.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=Path(__file__).with_name('RESULTS.json'))
    run(parser.parse_args().output)
