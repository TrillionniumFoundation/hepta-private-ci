"""Deterministic qualification of implicit phase law and known-target edits."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import time
from unittest.mock import patch
import numpy as np
import scipy
from implicit import BASE, ImplicitLayer, PhaseCell
from edit import target_drives, realize, verify_realization

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def scaled(a, b):
    return float(np.max(np.abs(a-b)/(1+np.abs(a)+np.abs(b)), initial=0.))


def qualify():
    begin, cpu = time.perf_counter(), time.process_time()
    names = ['fixed_upper_cost_20261222/fixed_upper.py', 'fixed_upper_phase_20261222/phase.py',
             'fixed_upper_phase_edit_20261222/implicit.py', 'fixed_upper_phase_edit_20261222/edit.py',
             'fixed_upper_phase_edit_20261222/qualify.py']
    sources = {name: sha((BASE/name).read_bytes()) for name in names}
    layer = ImplicitLayer(cells=(PhaseCell(), PhaseCell(boundary=-.45, restoring=.8,
        damping=.12, epsilon=.08, gamma=1.1), PhaseCell(boundary=-.6, restoring=1.2,
        damping=.09, epsilon=.12, gamma=.9)), risk_weights=(6., 6.2594850859985565, 7.), h=.1)
    work = dict(scalar_root_solves=0, root_function_evaluations=0,
                successful_verification_vjp_calls=0, neural_vjp_calls_during_edit=0, least_squares_edits=0)
    tensors = {}
    def forward(operator, old, drive):
        step = operator.step(old, drive)
        work['scalar_root_solves'] += operator.width
        work['root_function_evaluations'] += step.function_evaluations
        return step
    def backward(operator, step, seed):
        work['successful_verification_vjp_calls'] += 1
        return operator.pullback(step, seed)
    def verify(edit):
        result = verify_realization(layer, edit)
        work['scalar_root_solves'] += len(edit.inputs)*layer.width
        work['root_function_evaluations'] += result['function_evaluations']
        assert np.max(result['errors']-result['bounds']) <= 2e-12
        return result

    old = np.array([[-.12, .03], [.15, -.17], [.45, .21]])
    boundaries = np.array([c.boundary for c in layer.cells])
    uppers = np.array([c.model.upper for c in layer.cells])
    cases = [('interior', np.array([.9, 1.1, 1.3]))]
    for name, desired_x in (('below_extension', boundaries-.4), ('above_extension', uppers+.4),
                             ('lower_join', boundaries), ('upper_join', uppers)):
        inverse = target_drives(layer, old[None, :, :], (desired_x-boundaries)[None, :])
        cases.append((name, inverse.drive[0]))
    finite = []
    fd_step = 2e-6
    for name, drive in cases:
        step = forward(layer, old, drive)
        analytic = []
        for k in range(2*layer.width):
            seed = np.zeros((layer.width, 2))
            seed.flat[k] = 1.
            bar = backward(layer, step, seed)
            analytic.append(np.r_[bar['state'].ravel(), bar['drive']])
        analytic = np.array(analytic)
        packed = np.r_[old.ravel(), drive]
        numerical = np.empty_like(analytic)
        for k in range(len(packed)):
            delta = np.zeros_like(packed)
            delta[k] = fd_step
            plus, minus = packed+delta, packed-delta
            hi = forward(layer, plus[:6].reshape(3, 2), plus[6:]).after
            lo = forward(layer, minus[:6].reshape(3, 2), minus[6:]).after
            numerical[:, k] = ((hi-lo)/(2*fd_step)).ravel()
        error = scaled(analytic, numerical)
        tolerance = 3e-6 if name.endswith('join') else 2e-7
        assert error < tolerance
        finite.append(dict(case=name, maximum_scaled_error=error, fd_step=fd_step,
            tolerance=tolerance, maximum_root_residual=float(np.max(np.abs(step.root_residual)))))
        tensors[name+'_analytic_jacobian'], tensors[name+'_fd_jacobian'] = analytic, numerical

    rng = np.random.default_rng(20261222)
    energy_excess, residual_max, energy_slack = -math.inf, 0., 0.
    for _ in range(32):
        state = rng.uniform(-3., 3., size=(3, 2))
        drive = rng.uniform(-5., 5., size=3)
        step = forward(layer, state, drive)
        excess = float(np.max(step.energy_after-step.energy_upper))
        energy_excess = max(energy_excess, excess)
        residual_max = max(residual_max, float(np.max(np.abs(step.dynamic_residual))))
        slack = 2e-12*(1+float(np.max(step.energy_before+step.energy_after+step.energy_upper)))
        energy_slack = max(energy_slack, slack)
        assert excess <= slack

    cell, center, h = PhaseCell(), -.2, .1
    info, jet = cell.hopf(center), cell.jet(center)
    a = cell.epsilon*cell.gamma
    slope_discrete = (a+h*cell.epsilon)/(1+h*a)
    critical_discrete = (slope_discrete+cell.damping+cell.restoring*jet[1, 0])/(-jet[1, 1])
    linear = []
    for name, weight in (('continuous_hopf', info['critical_risk_weight']),
        ('below_discrete', critical_discrete-.02), ('discrete_unit_circle', critical_discrete),
        ('above_discrete', critical_discrete+.02)):
        operator = ImplicitLayer((cell,), (float(weight),), h)
        state = np.array([[center, center/cell.gamma]])
        drive = np.array([cell.equilibrium_drive(center, weight)])
        step = forward(operator, state, drive)
        jacobian = np.vstack([backward(operator, step, np.eye(2)[i].reshape(1, 2))['state'].ravel()
                              for i in range(2)])
        slope = -cell.damping-cell.restoring*jet[1, 0]-weight*jet[1, 1]
        continuous = np.array([[slope, -1.], [cell.epsilon, -a]])
        reference = np.linalg.inv(np.eye(2)-h*continuous)
        trace, determinant = float(np.trace(continuous)), float(np.linalg.det(continuous))
        assert trace*trace < 4*determinant
        radius = float(np.max(np.abs(np.linalg.eigvals(jacobian))))
        formula = 1/math.sqrt(1-h*trace+h*h*determinant)
        assert scaled(jacobian, reference) < 3e-13 and abs(radius-formula) < 3e-13
        assert np.max(np.abs(step.after-state)) < 2e-13
        linear.append(dict(case=name, risk_weight=float(weight), continuous_trace=trace,
            continuous_determinant=determinant, discrete_spectral_radius=radius,
            radius_formula=formula, jacobian_error=scaled(jacobian, reference),
            fixed_point_residual=float(np.max(np.abs(step.after-state)))))
    assert linear[0]['discrete_spectral_radius'] < 1
    assert linear[1]['discrete_spectral_radius'] < 1 < linear[3]['discrete_spectral_radius']
    assert abs(linear[2]['discrete_spectral_radius']-1) < 3e-13

    count, dimension = 24, 3
    index = np.arange(1, count+1, dtype=float)
    inputs = np.column_stack((np.sin(.7*index), np.cos(.41*index+.2), .5*np.sin(.23*index+.1)))
    before = np.empty((count, 3, 2))
    for j in range(3):
        before[:, j, 0] = -.2+.22*np.sin(.17*index+j)
        before[:, j, 1] = -.1+.19*np.cos(.19*index-j)
    prior_U = .08*np.sin(.6*np.arange(9).reshape(3, 3))
    prior_bias = np.array([.82, .91, 1.02])
    teacher_U = prior_U+.07*np.cos(.4*np.arange(9).reshape(3, 3)+.3)
    teacher_bias = prior_bias+np.array([.04, -.025, .035])
    teacher_drive = inputs@teacher_U.T+teacher_bias
    teacher_state = np.array([forward(layer, before[i], teacher_drive[i]).after for i in range(count)])
    margins = teacher_state[:, :, 0]-boundaries
    inverse = target_drives(layer, before, margins)
    inverse_error = float(np.max(np.abs(inverse.drive-teacher_drive)))
    assert inverse_error < 2e-12
    with patch.object(ImplicitLayer, 'pullback', side_effect=AssertionError('neural VJP forbidden during edit')):
        fitted = realize(layer, inputs, before, margins, prior_U, prior_bias, penalty=1e-4)
        work['least_squares_edits'] += 1
        fit_result = verify(fitted)
        assert fitted.feature_rank == dimension+1
        assert np.max(np.abs(fitted.normal_equation_residual)) < 2e-12
        assert np.max(fit_result['errors']) < 1e-5
        teacher_theta = np.vstack((teacher_U.T, teacher_bias))
        normal_reference = fitted.prior_theta+np.linalg.solve(
            fitted.features.T@fitted.features+fitted.penalty*np.eye(dimension+1),
            fitted.features.T@(fitted.targets.drive-fitted.features@fitted.prior_theta))
        assert scaled(normal_reference, fitted.theta) < 2e-13

        rankone = realize(layer, inputs[:1], before[:1], margins[:1],
                          prior_U, prior_bias, penalty=.07)
        work['least_squares_edits'] += 1
        xrow = rankone.features[0]
        rankone_reference = rankone.prior_theta+np.outer(xrow,
            rankone.targets.drive[0]-xrow@rankone.prior_theta)/(.07+xrow@xrow)
        rankone_error = scaled(rankone_reference, rankone.theta)
        assert rankone_error < 2e-13
        rankone_result = verify(rankone)

        contradictory_margins = np.repeat(margins[:1], 2, axis=0)+np.array([[-.03], [.03]])
        contradiction = realize(layer, np.repeat(inputs[:1], 2, axis=0),
            np.repeat(before[:1], 2, axis=0), contradictory_margins, prior_U, prior_bias, penalty=1e-4)
        work['least_squares_edits'] += 1
        contradiction_result = verify(contradiction)
        unavoidable = np.linalg.norm(contradiction.targets.drive[0]-contradiction.targets.drive[1])/math.sqrt(2)
        assert abs(np.linalg.norm(contradiction.irreducible_residual)-unavoidable) < 2e-12
        assert np.linalg.norm(contradiction.drive_residual)+2e-12 >= unavoidable > .1
        assert np.max(contradiction_result['errors'][:, :, 0]) >= .03-2e-12

        changed = before[0].copy()
        changed[:, 0] += .02
        shifted = forward(layer, changed, fitted.features[0]@fitted.theta)
        conditional_error = float(np.max(np.abs(shifted.after-fitted.targets.desired_state[0])))
        assert conditional_error > 1000*float(np.max(fit_result['bounds'][0]))
    rejected = []
    def reject(name, operation):
        try:
            operation()
        except (ValueError, TypeError):
            rejected.append(name)
        else:
            raise AssertionError('invalid call accepted: '+name)
    sample = forward(layer, before[0], teacher_drive[0])
    reject('cross_timestep_trace', lambda: replace(layer, h=.11).pullback(sample, np.zeros((3, 2))))
    reject('cross_timestep_edit', lambda: verify_realization(replace(layer, h=.11), fitted))
    reject('nonmonotone_global_domain', lambda: replace(layer, risk_weights=(1e6,)*3))
    reject('nonfinite_drive', lambda: layer.step(before[0], [math.nan, 0., 0.]))
    reject('wrong_target_shape', lambda: target_drives(layer, before, np.zeros((count, 4))))
    reject('nonpositive_ridge', lambda: realize(layer, inputs, before, margins, prior_U, prior_bias, penalty=0.))
    reject('snapshot_write_flag', lambda: fitted.theta.setflags(write=True))
    def mutate_mapping():
        fitted.parameters['bias'] = np.zeros(3)
    reject('parameter_mapping_mutation', mutate_mapping)

    smin, smax = fitted.feature_singular_values[-1], fitted.feature_singular_values[0]
    parameter_error = float(np.linalg.norm(fitted.theta-teacher_theta))
    parameter_bound = float((fitted.penalty*np.linalg.norm(teacher_theta-fitted.prior_theta)+
        smax*np.linalg.norm(fitted.targets.drive-teacher_drive))/(smin*smin+fitted.penalty))
    assert parameter_error <= parameter_bound+2e-12
    tensors.update(inputs=inputs, old_states=before, desired_margins=margins,
        target_drives=fitted.targets.drive, teacher_theta=teacher_theta,
        prior_theta=fitted.prior_theta, edited_theta=fitted.theta,
        drive_residual=fitted.drive_residual, actual_states=fit_result['actual'],
        desired_states=fitted.targets.desired_state, state_errors=fit_result['errors'],
        state_bounds=fit_result['bounds'], root_residuals=fit_result['root_residuals'],
        contradiction_drives=contradiction.targets.drive,
        contradiction_drive_residual=contradiction.drive_residual,
        contradiction_errors=contradiction_result['errors'],
        contradiction_bounds=contradiction_result['bounds'])
    assert sources == {name: sha((BASE/name).read_bytes()) for name in names}
    report = dict(schema='hepta.hcsn.fixed-H.phase-implicit-and-target-edit.qualification.v1',
        status='passed', sources_sha256=sources, configuration=layer.configuration(),
        monotonicity=dict(d=layer.d.tolist(), risk_slope_bounds=layer.slope_bound.tolist(),
                          global_lower_bounds=layer.margin.tolist()),
        discrete_jacobians=finite,
        energy=dict(cases=32, maximum_energy_minus_corrected_upper=energy_excess,
            maximum_dynamic_residual=residual_max, maximum_declared_roundoff_slack=energy_slack,
            exact_law='Eplus <= (Eold+h*C)/(1+h*lambda)',
            finite_root_correction='epsilon*abs(z*rx)+abs(vplus*rv) in numerator'),
        discrete_linear_threshold=dict(continuous_critical_weight=info['critical_risk_weight'],
            implicit_critical_weight=float(critical_discrete), timestep=h, cases=linear,
            interpretation='linear unit-circle crossing; not a Neimark-Sacker nonlinear coefficient proof'),
        teacher_edit=dict(anchors=count, input_dimension=dimension, cells=layer.width,
            feature_rank=fitted.feature_rank, singular_values=fitted.feature_singular_values.tolist(),
            ridge=fitted.penalty, inverse_drive_error=inverse_error,
            maximum_normal_equation_residual=float(np.max(np.abs(fitted.normal_equation_residual))),
            parameter_frobenius_error=parameter_error, known_teacher_parameter_bound=parameter_bound,
            maximum_drive_residual=float(np.max(np.abs(fitted.drive_residual))),
            maximum_actual_next_state_error=float(np.max(fit_result['errors'])),
            maximum_next_state_bound=float(np.max(fit_result['bounds'])),
            maximum_error_minus_bound=float(np.max(fit_result['errors']-fit_result['bounds'])),
            numerical_comparison_slack=2e-12, neural_vjp_sentinel=True),
        rank_one=dict(closed_form_parameter_error=rankone_error,
            maximum_error_minus_bound=float(np.max(rankone_result['errors']-rankone_result['bounds']))),
        contradictory_anchors=dict(identical_inputs_and_old_states=True,
            target_margin_separation=.06, irreducible_drive_residual_norm=float(unavoidable),
            actual_drive_residual_norm=float(np.linalg.norm(contradiction.drive_residual)),
            maximum_actual_next_state_error=float(np.max(contradiction_result['errors'])),
            maximum_error_minus_bound=float(np.max(contradiction_result['errors']-contradiction_result['bounds']))),
        changed_old_state=dict(old_x_shift=.02, input_and_parameters_unchanged=True,
            actual_error_against_original_target=conditional_error,
            original_same_old_state_bound=float(np.max(fit_result['bounds'][0]))),
        rejected_calls=rejected, work=work,
        timing=dict(wall_seconds=time.perf_counter()-begin,cpu_seconds=time.process_time()-cpu),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),
            python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
            platform=platform.platform()),
        interpretation=['all targets are explicitly supplied internal next-margin values',
            'only U and bias are edited; no neural VJP during inverse/ridge/realization checks',
            'scalar roots and one least-squares solve per edit still cost computation',
            'single-step same-old-state guarantee; free-running errors require propagation',
            'analytic bounds evaluated in binary64 are not outward interval certificates',
            'no target discovery from labels, real-data training, or task-quality advantage'])
    return report, tensors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    tensor_path = args.output.with_suffix('.npz')
    if args.output.exists() or tensor_path.exists():
        raise FileExistsError('fresh report and tensor paths required')
    report, arrays = qualify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tensor_path, **arrays)
    report['tensor_artifact'] = dict(filename=tensor_path.name,sha256=sha(tensor_path.read_bytes()),
        arrays={name:dict(shape=list(value.shape),dtype=str(value.dtype),sha256=sha(value.tobytes()))
                for name,value in arrays.items()})
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'],
        maximum_fd_error=max(r['maximum_scaled_error'] for r in report['discrete_jacobians']),
        teacher_edit=report['teacher_edit'],contradiction=report['contradictory_anchors'],
        changed_old_state=report['changed_old_state'],timing=report['timing'])))
