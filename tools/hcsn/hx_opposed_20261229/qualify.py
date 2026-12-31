"""Independent linear-flow, polarity and actual-HX gradient checks."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.linalg import expm, expm_frechet

import model


def scaled(actual, reference):
    return float(np.max(np.abs(np.asarray(actual)-reference)/(1+np.abs(reference))))


def reference(state, channels, dt):
    c, p, h = channels
    generator = np.array([[-.75, .75*.25*h, 0, .75*(3-3*c+9*p)/16],
                          [0, -(.5+h), 0, .5], [0, h, 0, 0], [0, 0, 0, 0]])
    initial = np.r_[state, 0., 1.]
    transition = expm(generator*dt)
    jacobian = []
    for column in range(3):
        perturbation = np.zeros((4, 4))
        if column == 0:
            perturbation[0, 3] = -.75*3/16
        elif column == 1:
            perturbation[0, 3] = .75*9/16
        else:
            perturbation[0, 1] = .75*.25
            perturbation[1, 1] = -1
            perturbation[2, 1] = 1
        jacobian.append((expm_frechet(generator*dt, perturbation*dt,
                                     compute_expm=False) @ initial)[:3])
    return ((transition @ initial)[:3], transition[:3, :2],
            np.stack(jacobian, axis=1), (generator @ transition @ initial)[:3])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default=str(Path(__file__).with_name('RESULTS.local.json')))
    args = parser.parse_args()
    destination = Path(args.output)
    if destination.exists():
        raise FileExistsError('qualification output must be new')
    started = time.perf_counter()
    durations = [0., 1e-12, 1e-7, .001, .1, 1., 10., 100., 1e4]
    states = [(0., 0.), (0., 1.), (1., 0.), (1., 1.), (.5, .5)]
    channels = [(0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (1., 1., 1.),
                (.2, .7, .25), (.6, .4, .2500000001),
                (.5, .5, .2499999999), (.1, .9, .75)]
    maxima = dict(value=0., state_jacobian=0., channel_jacobian=0., duration_jacobian=0.)
    invariance_violation = contraction_violation = polarity_error = 0.
    case_results = []
    for state, channel, dt in itertools.product(states, channels, durations):
        actual = model.frozen_step(state, channel, dt)
        oracle = reference(state, channel, dt)
        errors = {key: scaled(actual[key], value) for key, value in zip(maxima, oracle)}
        for key in maxima:
            maxima[key] = max(maxima[key], errors[key])
        b, a, events = actual['value']
        invariance_violation = max(invariance_violation, -b, b-1, -a, a-1, -events, events-dt)
        norm = float(np.max(np.sum(np.abs(actual['state_jacobian'][:2]), axis=1)))
        contraction_violation = max(contraction_violation, norm-math.exp(-.5*dt))
        expected = np.array([-3/16, 9/16])*(-math.expm1(-.75*dt))
        polarity_error = max(polarity_error, scaled(actual['channel_jacobian'][0, :2], expected))
        if dt > 0:
            assert actual['channel_jacobian'][0, 0] < 0
            assert actual['channel_jacobian'][0, 1] > 0
        case_results.append(dict(state=state, channels=channel, dt=dt,
                                 value=actual['value'].tolist(), scaled_errors=errors))
    assert max(maxima.values()) < 2e-10, maxima
    assert invariance_violation < 1e-10
    assert contraction_violation < 2e-14
    assert polarity_error < 1e-15
    # The frozen old model has the opposite Call derivative. This control
    # makes a missing chain-rule sign a detected error, not a silent variant.
    old = model.base.frozen_step((.5, .5), (.3, .6, .25), 1.)
    assert old['channel_jacobian'][0, 0] > 0
    new = model.frozen_step((.5, .5), (.3, .6, .25), 1.)
    wrong = new['channel_jacobian'].copy()
    wrong[:, 0] *= -1
    wrong_error = scaled(wrong, reference((.5, .5), (.3, .6, .25), 1.)[2])
    assert wrong_error > .1
    # These are derivatives of the composed recurrence using actual HX
    # features; they include state propagation and accumulated event count.
    theta = model.base.kernel.BASE.copy()
    xs, dts = np.geomspace(.01, 2.9, 20), np.geomspace(1e-4, 4., 20)
    seq = model.sequence(theta, xs, dts)
    direction_checks = []
    for column in range(10):
        step = 1e-5*max(1., abs(theta[column])) if column < 9 else 1e-6
        plus, minus, xp, xm = theta.copy(), theta.copy(), xs.copy(), xs.copy()
        if column < 9:
            plus[column] += step
            minus[column] -= step
        else:
            xp += step
            xm -= step
        fd = (model.sequence(plus, xp, dts)['value']
              - model.sequence(minus, xm, dts)['value'])/(2*step)
        error = scaled(seq['jacobian'][:, column], fd)
        direction_checks.append(dict(column=model.base.COLUMNS[column], scaled_error=error,
                                     analytic=seq['jacobian'][:, column].tolist(),
                                     finite_difference=fd.tolist()))
    assert max(item['scaled_error'] for item in direction_checks) < 2e-6
    invalids = [((.5, .5), (-.1, .5, .5), 1.), ((.5, .5), (1.1, .5, .5), 1.),
                ((.5, .5), (.5, float('nan'), .5), 1.),
                ((-.1, .5), (.5, .5, .5), 1.), ((.5, .5), (.5, .5), 1.),
                ((.5, .5), (.5, .5, .5), -1.),
                ((.5, .5), (.5, .5, .5), 10001.)]
    rejected = 0
    for state, channel, dt in invalids:
        try:
            model.frozen_step(state, channel, dt)
        except ValueError:
            rejected += 1
    assert rejected == len(invalids)
    source_paths = [Path(__file__), Path(model.__file__), model.BASE_PATH, model.base.KERNEL_PATH]
    sources = {str(path.relative_to(Path(__file__).resolve().parents[3])):
               hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths}
    report = dict(schema='hepta.hcsn.opposed-polarity.qualification.v1',
                  all_checks_passed=True,
                  environment=dict(python=platform.python_version(), numpy=np.__version__,
                                   scipy=scipy.__version__, platform=platform.platform()),
                  profile=dict(log_distance=[model.base.X_MIN, model.base.X_MAX],
                               neural_duration=[0, model.base.DT_MAX]),
                  source_sha256=sources, base_model_sha256=model.BASE_SHA256,
                  independent_flow=dict(cases=len(case_results), maxima=maxima,
                                        invariance_violation=invariance_violation,
                                        contraction_violation=contraction_violation,
                                        exact_polarity_maximum_error=polarity_error),
                  negative_control=dict(old_call_derivative=float(old['channel_jacobian'][0, 0]),
                                        wrong_chain_sign_scaled_error=wrong_error, rejected=True),
                  sequence=dict(tokens=len(xs), final_value=seq['value'].tolist(),
                                directions=direction_checks,
                                maximum_scaled_error=max(item['scaled_error'] for item in direction_checks)),
                  invalid_inputs_rejected=rejected, cases=case_results,
                  elapsed_seconds=time.perf_counter()-started,
                  scope='Independent opposed-polarity neural variant. Static financial HX features, '
                        'external channels and fixed-time sensitivities; no moving financial free boundary, '
                        'hard-event reset, biological validation or training superiority claim.')
    destination.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({key: report[key] for key in ['all_checks_passed', 'independent_flow',
                                                 'negative_control', 'invalid_inputs_rejected',
                                                 'elapsed_seconds']}, indent=2))
    print('sequence_maximum_scaled_error', report['sequence']['maximum_scaled_error'])


if __name__ == '__main__':
    main()
