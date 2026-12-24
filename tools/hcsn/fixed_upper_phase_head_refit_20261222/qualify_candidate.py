"""Synthetic assembly-only checks; no real artifact load or Newton optimization."""
import json
from pathlib import Path
import time
import numpy as np
import run_seed as candidate

HERE = Path(__file__).resolve().parent


def check(label, actual, expected, tolerance=2e-7):
    a, b = np.asarray(actual), np.asarray(expected)
    error = float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)), initial=0))
    return dict(label=label, maximum_scaled_error=error, passed=a.shape == b.shape and error <= tolerance)


def main():
    start = time.perf_counter()
    rng = np.random.Generator(np.random.PCG64(901))
    mean, scale = np.linspace(-.3, .4, 6), np.linspace(.1, 1.3, 6)
    prior = .05*rng.normal(size=(7, 10))
    joint = .3*rng.normal(size=(128, 6))+np.linspace(-1, 1, 6)
    initial = np.full((128, 6), 99.)
    labels = rng.integers(0, 10, size=128)
    parameters = dict(phase_mean=mean, phase_scale=scale, head0=prior,
                      head_phase_joint_adam=np.full((7, 10), 77.))
    outputs = dict(phase_joint_fit_features=joint, phase_initial_fit_features=initial, fit_y=labels)
    problem = candidate.fit_problem(parameters, outputs, {'lambda': 1.})
    expected_design = np.column_stack(((joint-mean)/scale, np.ones(128)))
    checks = [check('joint_features_original_statistics', problem.x, expected_design, 0),
              check('original_W0_prior', problem.prior, prior, 0),
              check('fit_labels', problem.labels, labels, 0)]
    weights = prior+.1*rng.normal(size=(7, 10))
    value, probability = problem.value(weights)
    gradient = problem.gradient(weights, probability)
    hessian = problem.hessian(probability)
    independent_logits = expected_design@weights
    independent_loss = float(np.sum(np.logaddexp.reduce(independent_logits, axis=1)-
                                    independent_logits[np.arange(128), labels])+
                             .5*np.sum((weights-prior)**2))
    checks.append(check('objective_independent_logaddexp', value['objective'], independent_loss, 2e-14))
    for index in range(4):
        direction = rng.normal(size=(7, 10))
        direction /= np.linalg.norm(direction)
        epsilon = 2e-6
        plus, pp = problem.value(weights+epsilon*direction)
        minus, pm = problem.value(weights-epsilon*direction)
        finite_gradient = (plus['objective']-minus['objective'])/(2*epsilon)
        finite_hessian = (problem.gradient(weights+epsilon*direction, pp)-
                          problem.gradient(weights-epsilon*direction, pm))/(2*epsilon)
        checks.append(check('gradient_direction_'+str(index), np.sum(gradient*direction), finite_gradient))
        checks.append(check('hessian_direction_'+str(index), (hessian@direction.ravel()).reshape(7, 10),
                            finite_hessian))
    checks.append(dict(label='strong_convexity', passed=bool(np.linalg.eigvalsh(hessian)[0] >= 1-1e-10)))
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    spec = candidate.common.base.strict_json(protocol_raw)
    denied, guard_output = False, HERE/'SYNTHETIC_FORBIDDEN_REAL_RUN'
    if spec['status'] == 'candidate_before_new_fitting':
        try:
            candidate.execute(11, guard_output, candidate.common.sha(protocol_raw), '0'*40,
                              spec['transport']['environment_id'])
        except ValueError as exc:
            denied = str(exc) == 'candidate cannot fit a real seed'
    checks.append(dict(label='candidate_real_fit_guard', passed=denied and not guard_output.exists()))
    report = dict(schema='hepta.hcsn.fixed-H.phase-head-refit-synthetic-qualification.v1',
        passed=all(row['passed'] for row in checks), checks=checks,
        source_sha256={name: candidate.common.sha((HERE/name).read_bytes())
                      for name in ('PROTOCOL.json','run_seed.py','qualify_candidate.py')},
        helper_sha256=candidate.common.sha(Path(candidate.common.__file__).read_bytes()),
        work=dict(real_data_reads=0, original_artifact_reads=0, neural_forward=0, neural_reverse=0,
                  newton_calls=0, optimizer_updates=0, synthetic_head_value_calls=problem.counts['objective']),
        wall_seconds=time.perf_counter()-start)
    path = HERE/'SYNTHETIC_QUALIFICATION.json'
    with path.open('x') as target:
        json.dump(report, target, indent=2, allow_nan=False)
        target.write('\n')
    print(json.dumps(dict(passed=report['passed'], checks=len(checks),
                         sha256=candidate.common.sha(path.read_bytes()))))
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
