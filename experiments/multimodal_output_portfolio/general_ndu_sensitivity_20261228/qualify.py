"""Independent quadrature and finite-difference checks of NDU sensitivity."""
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from .affine_bsde import AffineDriverNdu, PARAMETERS, integrated_exponential


def finite_difference(model, raw_input, step=.001):
    values = []
    for coordinate in range(7):
        shifted = []
        for factor in (-2., -1., 1., 2.):
            theta = list(model.theta)
            theta[coordinate] += factor*step
            shifted.append(AffineDriverNdu(tuple(theta), model.horizon).root_value(raw_input))
        values.append((shifted[0]-8*shifted[1]+8*shifted[2]-shifted[3])/(12*step))
    return np.array(values)


def main():
    started = time.perf_counter()
    rng = np.random.default_rng(281501)
    inputs, probabilities = np.array([-.8, .6]), np.array([.3, .7])
    cases = []
    for _ in range(48):
        theta = (rng.uniform(.2, 1.4), rng.uniform(-.3, .3), rng.uniform(.2, 1.),
                 rng.uniform(-.4, .4), rng.uniform(-.7, .7), rng.uniform(-.2, .3),
                 rng.uniform(.5, 1.2))
        cases.append(AffineDriverNdu(theta, rng.uniform(.2, 1.5)))
    for alpha in (0., 1e-12, -1e-12):
        for beta in (0., .6):
            cases.append(AffineDriverNdu((.8, .15, .7, alpha, beta, .1, .9), 1.3))
    rows = []
    max_quad = np.zeros(7)
    max_fd = np.zeros(7)
    max_mean = 0.
    for index, model in enumerate(cases):
        gradients, adjoints = [], []
        errors, finite_errors = [], []
        for raw_input in inputs:
            analytic = model.closed_gradient(float(raw_input))
            adjoint = model.adjoint_gradient(float(raw_input))
            finite = finite_difference(model, float(raw_input))
            qe, fe = np.abs(adjoint-analytic), np.abs(finite-analytic)
            if not np.isfinite(qe).all() or not np.isfinite(fe).all():
                raise AssertionError('nonfinite qualification error')
            max_quad, max_fd = np.maximum(max_quad, qe), np.maximum(max_fd, fe)
            gradients.append(analytic)
            adjoints.append(adjoint)
            errors.append(float(qe.max()))
            finite_errors.append(float(fe.max()))
        mean_difference = np.abs(probabilities@np.asarray(gradients)-probabilities@np.asarray(adjoints))
        max_mean = max(max_mean, float(mean_difference.max()))
        rows.append({'case': index, 'theta': list(model.theta), 'horizon': model.horizon,
                     'quadrature_errors_by_input': errors, 'finite_difference_errors_by_input': finite_errors})
    if max_quad.max() > 2e-11 or max_fd.max() > 2e-8 or max_mean > 2e-11:
        raise AssertionError('adjoint or finite-difference conformance failed')

    chosen = AffineDriverNdu((.8, .15, .7, .2, .6, .1, .9), 1.3)
    truth = chosen.closed_gradient(.6)
    wrong = chosen.adjoint_gradient(.6, include_driver_z=False)
    ablation_error = float(np.max(np.abs(truth-wrong)))
    if ablation_error < .05:
        raise AssertionError('negative adjoint ablation did not expose the error')
    neutral_z = AffineDriverNdu((.8, .15, .7, .2, 0., .1, .9), 1.3)
    neutral_difference = float(np.max(np.abs(neutral_z.adjoint_gradient(.6)
        -neutral_z.adjoint_gradient(.6, include_driver_z=False))))
    if neutral_difference != 0.:
        raise AssertionError('zero driver-Z derivative should remove that adjoint factor')

    durations = np.array([0., .01, .7, 2.])
    phi, derivative = integrated_exponential(0., durations)
    if not np.array_equal(phi, durations) or not np.array_equal(derivative, durations**2/2):
        raise AssertionError('alpha=0 continuous extension failed')
    for bad in (float('nan'), float('inf'), -1., 3.):
        try:
            chosen.value_and_z(bad, 0.)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid evaluation time admitted')

    folder = Path(__file__).resolve().parent
    result = {'schema': 'hepta.general-ndu-affine-sensitivity.qualification.v1',
        'scope': 'Analytic continuous scalar BSDE sensitivity; quadrature of known U,Z, not a learned BSDE solver',
        'source_sha256': {name: hashlib.sha256((folder/name).read_bytes()).hexdigest()
                          for name in ('affine_bsde.py', 'qualify.py')},
        'runtime': {'python': platform.python_version(), 'numpy': np.__version__, 'device': 'cpu'},
        'input_law': {'raw_inputs': inputs.tolist(), 'probabilities': probabilities.tolist(),
                      'outer_aggregator': 'Fixed linear expectation of conditional U0; not entropic root aggregation'},
        'parameter_names': list(PARAMETERS), 'parameter_configurations': len(cases),
        'input_parameter_cases': len(cases)*len(inputs),
        'quadrature': {'normal_order': 48, 'time_order': 32, 'deterministic': True},
        'max_adjoint_error_by_parameter': max_quad.tolist(),
        'max_five_point_difference_error_by_parameter': max_fd.tolist(),
        'linear_input_average_max_error': max_mean,
        'negative_ablation': {'theta': list(chosen.theta), 'horizon': chosen.horizon, 'raw_input': .6,
            'description': 'Omit the stochastic f_Z factor only from the adjoint multiplier',
            'true_gradient': truth.tolist(), 'incorrect_gradient': wrong.tolist(),
            'maximum_error': ablation_error, 'beta_zero_difference': neutral_difference},
        'alpha_zero_extension': 'passed', 'invalid_times_rejected': True, 'cases': rows,
        'limitations': ['No neural BSDE solver convergence or model-estimation error bound',
            'No discrete law, jump, threshold/reset or optimized-policy envelope differentiation',
            'No natural encoder, media decoder, quality or performance comparison',
            'Quadrature residual is empirical, not a uniform machine error bound'],
        'elapsed_seconds': time.perf_counter()-started, 'passed': True}
    (folder/'QUALIFICATION.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ('passed', 'parameter_configurations', 'input_parameter_cases',
        'max_adjoint_error_by_parameter', 'max_five_point_difference_error_by_parameter', 'elapsed_seconds')}))


if __name__ == '__main__':
    main()
