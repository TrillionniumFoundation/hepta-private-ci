"""Pure synthetic assembly/causality qualification; no real input or learned endpoint is read."""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
import json
import time
from pathlib import Path
import numpy as np
import assembly as a
import importlib.util
_runner_spec = importlib.util.spec_from_file_location('hcsn_moving_feature_candidate_runner', a.HERE/'run_seed.py')
run = importlib.util.module_from_spec(_runner_spec)
_runner_spec.loader.exec_module(run)
from prepare import ensure, sha
from readout import Head


def qualify():
    start = time.perf_counter()
    spec, protocol_sha = run.protocol()
    source_ids = run.sources(spec)
    checks, counts = [], dict(synthetic_neural_forward_calls=0, synthetic_neural_vjp_calls=0,
                             synthetic_optimizer_calls=0, real_data_archives_read=0,
                             real_baseline_archives_read=0, real_neural_forward_calls=0,
                             real_neural_vjp_calls=0, real_fits=0, parameter_updates=0)
    def check(name, condition, **details):
        checks.append(dict(name=name, passed=bool(condition), **details))
        ensure(condition, name)
    result = dict(schema='hepta.hcsn.fixed-H.moving-feature-synthetic-qualification.v1',
                  protocol_sha256=protocol_sha, source_sha256=source_ids, checks=checks, counts=counts)
    inverse_calls = [0]
    original_inverse = a.FixedUpperModel.solve_cost
    def tracked_inverse(self, *args, **kwargs):
        inverse_calls[0] += 1
        return original_inverse(self, *args, **kwargs)
    a.FixedUpperModel.solve_cost = tracked_inverse
    try:
        network = a.make_network(spec)
        check('constructor has four fixed endpoint inverses', inverse_calls[0] == 4,
              observed=inverse_calls[0])
        seeded, initial, identity = a.initialize(network, 202612226, spec['initialization'])
        repeated, _, again = a.initialize(network, 202612226, spec['initialization'])
        check('body and state counts', identity['body_parameters'] == 78 and identity['state_coordinates'] == 18,
              initialization=identity)
        check('synthetic initializer deterministic', network.parameter_signature(seeded) ==
              network.parameter_signature(repeated) and identity == again)
        body = {key: [np.zeros_like(value) for value in seeded[key]] for key in a.KEYS}
        body['U'][0][0, 0] = .2
        body['U'][1][0, 0] = .3
        for layer in range(2):
            reference = np.asarray(identity['reference_messages'][layer])
            body['bias'][layer][:] = spec['initialization']['reference_drive']-body['U'][layer]@reference
            body['offset'][layer][:] = identity['reference_logit']
        body = network.parameters(body)
        values = np.zeros((8, 5))
        sequence = network.run(initial, a.flush_inputs(values), body)
        counts['synthetic_neural_forward_calls'] += 1
        state, observation, jacobian = a.sequence_arrays(sequence)
        check('flush input and nine actual steps', np.array_equal(sequence.inputs[:8], values) and
              np.array_equal(sequence.inputs[8], np.zeros(5)) and len(sequence.steps) == 9)
        seeds = np.zeros_like(sequence.outputs)
        seeds[7, 0, 0] = 1.
        before_flush = network.vjp(sequence, outputs=seeds)
        counts['synthetic_neural_vjp_calls'] += 1
        seeds[7, 0, 0], seeds[8, 0, 0] = 0., 1.
        after_flush = network.vjp(sequence, outputs=seeds)
        counts['synthetic_neural_vjp_calls'] += 1
        exact = float(after_flush['inputs'][7, 0])
        check('top step8 cannot see input8', np.count_nonzero(before_flush['inputs'][7]) == 0,
              input8_cotangent=before_flush['inputs'][7].tolist())
        check('top step9 sees input8 but not flush input9', abs(exact) > 1e-6 and
              np.count_nonzero(after_flush['inputs'][8]) == 0, input8_derivative=exact)
        step = 1e-5
        high, low = values.copy(), values.copy()
        high[7, 0] += step
        low[7, 0] -= step
        upper = network.run(initial, a.flush_inputs(high), body)
        lower = network.run(initial, a.flush_inputs(low), body)
        counts['synthetic_neural_forward_calls'] += 2
        finite = float((upper.outputs[8, 0, 0]-lower.outputs[8, 0, 0])/(2*step))
        error = abs(finite-exact)/(1+abs(finite)+abs(exact))
        check('causality also holds in actual forward and input derivative FD',
              np.array_equal(upper.outputs[:8], lower.outputs[:8]) and error < 5e-8,
              derivative=exact, finite_difference=finite, scaled_error=error)
        check('no runtime cost inverse during synthetic network forward/reverse',
              inverse_calls[0] == 4, observed_total=inverse_calls[0])
        geometry_error = 0.
        for time_index in (0, 9):
            for layer in range(2):
                x, _, b = state[time_index, layer, 0]
                point = network._geometry.encode(float(x), float(b))
                independent = np.array([[1., -1.], [point.risk_margin_derivative,
                    point.risk_boundary_at_margin_derivative-point.risk_margin_derivative]])
                geometry_error = max(geometry_error, float(np.max(np.abs(
                    independent-jacobian[time_index, layer, 0]))))
        check('saved MR Jacobian matches independent coordinate formula', geometry_error < 2e-12,
              maximum_absolute_error=geometry_error)
        rng = np.random.Generator(np.random.PCG64(202612227))
        fixture = rng.normal(size=(128, 10, 2, 3, 4))
        fixture[:, 2, -1, 0, 0], fixture[:, 2, -1, 0, 2] = .37, .2
        raw = a.representations(fixture)
        for prefix, channels in (('mr', (2, 1)), ('cr', (0, 1))):
            expected = np.column_stack([fixture[:, t, -1, cell, channel]
                for t in range(2, 10) for cell in range(3) for channel in channels])
            check(prefix+' exact steps2..9 channel ordering',
                  np.array_equal(raw['moving_'+prefix+'_history48'], expected) and
                  np.array_equal(raw['moving_'+prefix+'_last6'], expected[:, -6:]))
        parameters = {}
        designs = a.standardize(raw, parameters)
        for prefix in ('mr', 'cr'):
            last, full = 'moving_'+prefix+'_last6', 'moving_'+prefix+'_history48'
            nested = np.column_stack((designs[full][:, -7:-1], designs[full][:, -1]))
            discrepancy = float(np.max(np.abs(designs[last]-nested)))
            check(prefix+' standardized nested design', discrepancy < 2e-14,
                  maximum_absolute_error=discrepancy)
        check('constant feature scale floor', parameters['scale_moving_cr_history48'][0] == 1e-4 and
              parameters['scale_moving_mr_history48'][0] == 1e-4)
        labels, matrices = rng.integers(0, 10, 128), {}
        for name in a.ARMS:
            prior = parameters['prior_'+name]
            expected_size = next(arm['head_parameters'] for arm in spec['arms'] if arm['name'] == name)
            check(name+' zero prior and intercept', not np.count_nonzero(prior) and
                  prior.size == expected_size and np.array_equal(designs[name][:, -1], np.ones(128)))
            head = Head(designs[name][:12], labels[:12], prior, spec['frozen_ce']['lambda'])
            weights = .05*rng.normal(size=prior.shape)
            value, p = head.value(weights)
            gradient, hessian = head.gradient(weights, p), head.hessian(p)
            direction = rng.normal(size=prior.shape)
            direction /= np.linalg.norm(direction)
            high_value, hp = head.value(weights+step*direction)
            low_value, lp = head.value(weights-step*direction)
            fd = (high_value['objective']-low_value['objective'])/(2*step)
            actual = float(np.sum(gradient*direction))
            hv_fd = (head.gradient(weights+step*direction, hp)-head.gradient(weights-step*direction, lp))/(2*step)
            hv = (hessian@direction.ravel()).reshape(weights.shape)
            ge = abs(fd-actual)/(1+abs(fd)+abs(actual))
            he = float(np.max(np.abs(hv_fd-hv)/(1+np.abs(hv_fd)+np.abs(hv))))
            check(name+' CE gradient and Hessian direction', max(ge, he) < 2e-7,
                  gradient_scaled_error=ge, hessian_scaled_error=he)
            matrices[name] = dict(states=[dict(weights=weights.tolist(), gradient=gradient.tolist())],
                                  solves=[dict(direction=direction.tolist())])
        arrays = {}
        packed = a.pack_trace(matrices, arrays)
        def unpack(value):
            if isinstance(value, dict) and value.get('npz') == 'PARAMETERS.npz':
                matrix = arrays[value['key']]
                ensure(list(matrix.shape) == value['shape'] and str(matrix.dtype) == value['dtype'], 'trace metadata')
                return matrix.tolist()
            if isinstance(value, dict):
                return {key: unpack(child) for key, child in value.items()}
            if isinstance(value, list):
                return [unpack(child) for child in value]
            return value
        check('lossless dense trace references', unpack(packed) == matrices)
        old, accepted = np.zeros((2, 3)), np.ones((2, 3))
        check('retain accepted trial on exception before next state', np.array_equal(
            a.last_retained_head(dict(states=[dict(weights=old.tolist())],
                trials=[dict(accepted=True, weights=accepted.tolist())])), accepted))
        check('empty or unaccepted trace fallback', a.last_retained_head({}) is None and np.array_equal(
            a.last_retained_head(dict(states=[dict(weights=old.tolist())],
                trials=[dict(accepted=False, weights=accepted.tolist())])), old))
        constant = np.full((128, 6), .37)
        check('ptp finds nonzero constant diagnostic columns',
              a.feature_diagnostics(constant, np.ones((128, 7)))['constant_columns_ptp'] == list(range(6)))
        check('scientific source unchanged', run.sources(spec) == source_ids)
        result.update(status='passed', network_configuration=network.configuration(),
                      maximum_dense_trace_matrix_payload_bytes=8*(70+70+490+490)*(2*31+30+30*21))
    except Exception as error:
        result.update(status='failed', error=dict(type=type(error).__name__, message=str(error)))
    finally:
        a.FixedUpperModel.solve_cost = original_inverse
        result['wall_seconds'] = time.perf_counter()-start
        result['qualifier_sha256'] = sha(Path(__file__).read_bytes())
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = qualify()
    with args.output.open('x') as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(status=report['status'], checks=len(report['checks']),
                         failed=[c for c in report['checks'] if not c['passed']],
                         error=report.get('error'), counts=report['counts'],
                         report_sha256=sha(args.output.read_bytes()))))
    raise SystemExit(0 if report['status'] == 'passed' else 1)
