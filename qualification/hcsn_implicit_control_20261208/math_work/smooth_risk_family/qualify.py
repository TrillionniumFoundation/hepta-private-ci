"""Deterministic PDE, independent integral, sensitivity and QVI checks."""
from dataclasses import asdict, replace
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np

from model import Contract, SmoothRiskFamily
from integral_oracle import renewal_value, global_objective_value

HERE = Path(__file__).resolve().parent
BASE_PATH = HERE.parent/'new_free_boundary/model.py'
P2_PATH = HERE.parents[1]/'weight_work/smooth_risk/model.py'


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


QVI = load_module('_family_base_qvi', BASE_PATH)
P2 = load_module('_family_old_p2', P2_PATH)


def value(contract, x, source=False):
    return float(SmoothRiskFamily(contract).evaluate(x)[
        'running_risk_source' if source else 'risk_plus_events'])


def fd(contract, x, name, step, source=False):
    if name == 'state':
        return (value(contract, x+step, source)-value(contract, x-step, source))/(2*step)
    if name == 'shape' and contract.shape == 2:
        return (-3*value(contract, x, source)
                +4*value(replace(contract, shape=2+step), x, source)
                -value(replace(contract, shape=2+2*step), x, source))/(2*step)
    plus = replace(contract, **{name: getattr(contract, name)+step})
    minus = replace(contract, **{name: getattr(contract, name)-step})
    return (value(plus, x, source)-value(minus, x, source))/(2*step)


def oracle_args(c, risk):
    return (c.drift, c.volatility, c.discount, c.boundary, c.reset_level,
            c.delay, risk.amplitude, risk.kappa, c.shape)


def main():
    started = time.perf_counter()
    network_seed = QVI.Contract(drift=-.5, volatility=.25, discount=.5,
                                reward_slope=1., reset_cost=.2, reset_level=.2, delay=.1)
    network_contract = replace(network_seed,
        reset_cost=QVI.Solution(network_seed).cost_for_boundary(-.25))
    bases = [network_contract,
             QVI.Contract(drift=0., volatility=.5, discount=.2,
                          reward_slope=1., reset_cost=.1, reset_level=.4, delay=0.),
             QVI.Contract(drift=.25, volatility=.7, discount=.3,
                          reward_slope=.8, reset_cost=.2, reset_level=.6, delay=.2),
             QVI.Contract(drift=-.15, volatility=.6, discount=.3,
                          reward_slope=1., reset_cost=.2, reset_level=-4., delay=.2)]
    solutions = [QVI.Solution(c) for c in bases]
    fixtures = [Contract(c.drift, c.volatility, c.discount, s.boundary, c.reset_level, c.delay)
                for c, s in zip(bases, solutions)]
    fixtures += [Contract(drift=-.2, volatility=.4, discount=.4,
                          boundary=.1, reset_level=.1, delay=.1),
                 Contract(drift=.2, volatility=.5, discount=.4,
                          boundary=.2, reset_level=-.1, delay=.3)]
    shapes = (2., 2.5, 3., 5.)
    contracts = [replace(c, shape=p) for c in fixtures for p in shapes]
    records, gradients, source_gradients, p2_checks = [], [], [], []
    for index, c in enumerate(contracts):
        risk = SmoothRiskFamily(c)
        xs = c.boundary+np.array([-.2, 0., .02, .3, 1.5, 10., 100.])
        out = risk.evaluate(xs)
        active = xs > c.boundary
        residual = (c.discount*out['risk_plus_events']-c.drift*out['state_derivative']
                    -.5*c.volatility**2*out['state_second_derivative_away_boundary']
                    -out['running_risk_source'])
        matching = risk.amplitude-1-risk.delta*value(c, c.reset_level)
        integrals = []
        for margin in (-.1, .02, .3, 1.5):
            x = c.boundary+margin
            observed = renewal_value(x, *oracle_args(c, risk))
            expected = value(c, x)
            integrals.append({'margin': margin, 'candidate': expected,
                'integral_value': observed['value'],
                'scaled_error': abs(observed['value']-expected)/(1+abs(expected)),
                'hit_transform_error': abs(observed['hit']-np.exp(-risk.kappa*max(margin, 0.))),
                'true_renewal_denominator': observed['true_renewal_denominator'],
                'quadrature_absolute_error_estimates': observed['quadrature_absolute_error_estimates']})
        record = {'index': index, 'contract': asdict(c), 'kappa': risk.kappa,
                  'amplitude': risk.amplitude,
                  'shape_normalization_denominator': risk.denominator,
                  'true_hit_renewal_denominator': risk.true_renewal_denominator,
                  'scaled_value_matching_error': abs(matching)/(1+risk.amplitude),
                  'max_scaled_active_pde_error': float(np.max(abs(residual[active])/
                      (1+abs(out['running_risk_source'][active])))),
                  'minimum_probed_source': float(out['running_risk_source'].min()),
                  'minimum_value_minus_pure_event_count': float(np.min(
                      out['risk_plus_events']-out['pure_discounted_events'])),
                  'unscaled_source_boundary_slope': risk.unscaled_source_boundary_derivative(),
                  'unscaled_source_value_gap_at_boundary':
                      risk.amplitude-float(risk.evaluate(c.boundary)['unscaled_source_reset_value']),
                  'integral_oracles': integrals}
        if c.delay > 0:
            bounds = risk.conservative_derivative_bounds()
            record['max_gradient_to_conservative_bound_ratio'] = max(
                float(np.max(abs(out['derivatives'][key])))/bounds[key]
                for key in ('state', 'boundary', 'shape'))
        records.append(record)

        for x in c.boundary+np.array([-.2, .2, 1.]):
            derivatives = risk.evaluate(x)['derivatives']
            for name in ('state', 'boundary', 'shape'):
                if name == 'boundary' and c.reset_level == c.boundary:
                    continue
                for step in (1e-4, 1e-5, 1e-6):
                    expected = float(derivatives[name])
                    observed = fd(c, float(x), name, step)
                    gradients.append({'contract': index, 'state': float(x), 'parameter': name,
                        'step': step, 'analytic': expected, 'finite_difference': observed,
                        'scaled_error': abs(observed-expected)/(1+abs(expected))})
        for x in c.boundary+np.array([.05, .4]):
            derivatives = risk.evaluate(x)['source_derivatives']
            for name in ('state', 'boundary', 'shape'):
                if name == 'boundary' and c.reset_level == c.boundary:
                    continue
                for step in (1e-4, 1e-5, 1e-6):
                    expected = float(derivatives[name])
                    observed = fd(c, float(x), name, step, source=True)
                    source_gradients.append({'contract': index, 'state': float(x), 'parameter': name,
                        'step': step, 'analytic': expected, 'finite_difference': observed,
                        'scaled_error': abs(observed-expected)/(1+abs(expected))})
        if c.shape == 2:
            previous = P2.SmoothRisk(P2.Contract(c.drift, c.volatility, c.discount,
                                               c.boundary, c.reset_level, c.delay))
            prior = previous.evaluate(xs)
            errors = {name: float(np.max(abs(out[name]-prior[name])/(1+abs(prior[name]))))
                      for name in ('risk_plus_events', 'running_risk_source', 'state_derivative')}
            errors['boundary_gradient'] = float(np.max(abs(out['derivatives']['boundary']
                -prior['derivatives']['boundary'])/(1+abs(prior['derivatives']['boundary']))))
            p2_checks.append({'contract': index, 'scaled_errors': errors})

    qvi_records = []
    for base, solution, template in zip(bases, solutions, fixtures):
        for shape in shapes:
            c = replace(template, shape=shape)
            risk = SmoothRiskFamily(c)
            xs = solution.boundary+np.linspace(-.6, 1.4, 41)
            u, rr = solution.evaluate(xs), risk.evaluate(xs)
            stop = xs <= solution.boundary
            ua = float(solution.evaluate(base.reset_level)['value'])
            ra = value(c, base.reset_level)
            # Use classical derivatives separately on each open region.
            # At the wall use the stopping-side residual; smooth fit is
            # established independently, so no classical C2 claim is made.
            rxx = np.where(stop, 0., rr['active_second_derivative'])
            curvature_at_one = -2. if shape == 2 else 0.
            for penalty in (0., .25, 1.5):
                w = u['value']-penalty*rr['risk_plus_events']
                wx = u['value_state_derivative']-penalty*rr['state_derivative']
                wxx = u['value_state_second_derivative']-penalty*rxx
                continuation = (base.drift*wx+.5*base.volatility**2*wxx-base.discount*w
                    +base.reward_slope*xs-penalty*rr['running_risk_source'])
                intervention = -(base.reset_cost+penalty)+solution.wait_discount*(ua-penalty*ra)-w
                stop_formula = (base.reward_slope*xs[stop]-base.discount*solution.intervention_value
                    +penalty*risk.amplitude*.5*base.volatility**2*risk.kappa**2*curvature_at_one)
                x = solution.boundary+.3
                expected = float(solution.evaluate(x)['value'])-penalty*value(c, x)
                actual = global_objective_value(x, *oracle_args(c, risk),
                    base.reward_slope, base.reset_cost, penalty)['value']
                delta_lambda = 1e-4
                plus = global_objective_value(x, *oracle_args(c, risk),
                    base.reward_slope, base.reset_cost, penalty+delta_lambda)['value']
                lambda_fd = (plus-actual)/delta_lambda
                qvi_records.append({'base_contract': asdict(base), 'regime': solution.regime,
                    'boundary': solution.boundary, 'shape': shape, 'penalty': penalty,
                    'max_positive_qvi_violation': float(max(0., continuation.max(), intervention.max())),
                    'max_complementarity_error': float(np.max(abs(np.maximum(continuation, intervention)))),
                    'max_stopping_formula_error': float(np.max(abs(continuation[stop]-stop_formula))),
                    'max_stopping_continuation_residual': float(np.max(continuation[stop])),
                    'objective_candidate': expected, 'objective_integral_value': actual,
                    'objective_integral_scaled_error': abs(actual-expected)/(1+abs(expected)),
                    'lambda_sensitivity_scaled_error': abs(lambda_fd+value(c, x))/(1+abs(value(c, x)))})

    contacts = []
    for shape in shapes:
        c = replace(fixtures[4], shape=shape)
        risk = SmoothRiskFamily(c)
        for eps in (1e-2, 1e-3, 1e-4, 1e-5, 1e-6):
            near = risk.evaluate(c.boundary+eps)
            b_fd = (value(replace(c, boundary=c.boundary+eps), c.boundary+.3)
                    -value(replace(c, boundary=c.boundary-eps), c.boundary+.3))/(2*eps)
            contacts.append({'shape': shape, 'distance': eps,
                'right_state_derivative_magnitude': abs(float(near['state_derivative'])),
                'centered_boundary_gradient_at_reset_contact_error': abs(b_fd-
                    float(risk.evaluate(c.boundary+.3)['derivatives']['boundary']))})
    discontinuity = []
    c2 = fixtures[0]
    risk2 = SmoothRiskFamily(c2)
    reference_source = float(risk2.evaluate(c2.boundary)['running_risk_source'])
    predicted_jump = risk2.amplitude*c2.volatility**2*risk2.kappa**2
    for eps in (1e-2, 1e-4, 1e-6):
        changed = replace(c2, shape=2+eps)
        rp = SmoothRiskFamily(changed)
        actual_jump = reference_source-float(rp.evaluate(changed.boundary)['running_risk_source'])
        discontinuity.append({'shape_distance': eps, 'source_jump': actual_jump,
                              'limiting_jump': predicted_jump,
                              'distance_from_limit': abs(actual_jump-predicted_jump)})
    rejections = {}
    bad_contracts = {
        'shape_below_two': {'shape': 1.9},
        'zero_delay_boundary_reset': {'boundary': .2, 'reset_level': .2, 'delay': 0.},
        'zero_delay_stopped_reset': {'boundary': .3, 'reset_level': .2, 'delay': 0.},
        'nonfinite_shape': {'shape': float('nan')},
    }
    for key, kwargs in bad_contracts.items():
        try:
            SmoothRiskFamily(Contract(**kwargs))
            rejections[key] = False
        except ValueError:
            rejections[key] = True
    try:
        SmoothRiskFamily(Contract(boundary=0., reset_level=1e-5, delay=0., shape=5.),
                         minimum_denominator=1e-6)
        rejections['declared_denominator_floor'] = False
    except ArithmeticError:
        rejections['declared_denominator_floor'] = True
    try:
        risk2.evaluate(float('inf'))
        rejections['nonfinite_state'] = False
    except ValueError:
        rejections['nonfinite_state'] = True

    summary = {
        'risk_contracts': len(records), 'shapes': list(shapes),
        'independent_risk_integral_points': sum(len(r['integral_oracles']) for r in records),
        'max_scaled_risk_integral_error': max(z['scaled_error'] for r in records for z in r['integral_oracles']),
        'max_hit_transform_integral_error': max(z['hit_transform_error'] for r in records for z in r['integral_oracles']),
        'max_scaled_active_pde_error': max(r['max_scaled_active_pde_error'] for r in records),
        'max_scaled_value_matching_error': max(r['scaled_value_matching_error'] for r in records),
        'minimum_probed_source': min(r['minimum_probed_source'] for r in records),
        'max_gradient_to_conservative_bound_ratio': max(r.get('max_gradient_to_conservative_bound_ratio', 0.) for r in records),
        'value_gradient_comparisons': len(gradients), 'source_gradient_comparisons': len(source_gradients),
        'value_gradient_max_scaled_error_by_step': {str(h): max(r['scaled_error'] for r in gradients if r['step'] == h)
                                                   for h in (1e-4, 1e-5, 1e-6)},
        'source_gradient_max_scaled_error_by_step': {str(h): max(r['scaled_error'] for r in source_gradients if r['step'] == h)
                                                    for h in (1e-4, 1e-5, 1e-6)},
        'max_p2_reduction_scaled_error': max(v for r in p2_checks for v in r['scaled_errors'].values()),
        'shared_qvi_cases': len(qvi_records),
        'max_positive_qvi_violation': max(r['max_positive_qvi_violation'] for r in qvi_records),
        'max_complementarity_error': max(r['max_complementarity_error'] for r in qvi_records),
        'max_stopping_formula_error': max(r['max_stopping_formula_error'] for r in qvi_records),
        'max_scaled_objective_integral_error': max(r['objective_integral_scaled_error'] for r in qvi_records),
        'max_lambda_sensitivity_scaled_error': max(r['lambda_sensitivity_scaled_error'] for r in qvi_records),
        'negative_control_max_unscaled_boundary_slope': max(abs(r['unscaled_source_boundary_slope']) for r in records),
        'p2_source_parameter_discontinuity_limit': predicted_jump,
        'all_contract_rejections_passed': all(rejections.values())}
    gates = {
        'risk_integral': summary['max_scaled_risk_integral_error'] < 1e-8,
        'objective_integral': summary['max_scaled_objective_integral_error'] < 1e-8,
        'pde': summary['max_scaled_active_pde_error'] < 1e-10,
        'matching': summary['max_scaled_value_matching_error'] < 1e-10,
        'qvi': max(summary['max_positive_qvi_violation'], summary['max_complementarity_error']) < 1e-9,
        'value_gradients': summary['value_gradient_max_scaled_error_by_step']['1e-05'] < 2e-5,
        'source_gradients': summary['source_gradient_max_scaled_error_by_step']['1e-05'] < 2e-5,
        'p2_reduction': summary['max_p2_reduction_scaled_error'] < 1e-12,
        'nonnegative_source': summary['minimum_probed_source'] >= 0,
        'value_derivative_bounds': summary['max_gradient_to_conservative_bound_ratio'] <= 1+1e-12,
        'invalid_contracts': summary['all_contract_rejections_passed']}
    passed = all(gates.values())
    paths = [HERE/'model.py', HERE/'integral_oracle.py', Path(__file__), HERE/'PROTOCOL.md', BASE_PATH, P2_PATH]
    result = {'status': 'passed' if passed else 'failed', 'summary': summary, 'gates': gates,
              'contracts': records, 'value_gradient_checks': gradients,
              'source_gradient_checks': source_gradients, 'p2_reduction_checks': p2_checks,
              'shared_qvi_checks': qvi_records, 'contact_c1_checks': contacts,
              'source_parameter_discontinuity': discontinuity, 'rejections': rejections,
              'elapsed_seconds_context_only': time.perf_counter()-started,
              'source_sha256': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
              'limits': ['Exact fixed-contract analytic family, not a full-network training result.',
                         'Source is not jointly continuous at p=2 in the stopping region.',
                         'State/boundary source derivatives at contact need p>3 for C1.',
                         'Shared QVI uses inverse-designed source and nonnegative penalty.',
                         'True-hit renewal remains delta*H(a), never delta*f_p(H(a)).']}
    destination = HERE/('RESULTS.json' if passed else 'RESULTS_INITIAL.json')
    if not passed and destination.exists():
        destination = HERE/f'RESULTS_FAILED_{time.time_ns()}.json'
    destination.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({'status': result['status'], 'summary': summary, 'gates': gates,
                      'result': str(destination)}, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
