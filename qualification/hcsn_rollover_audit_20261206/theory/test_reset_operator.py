"""Independent equation, finite-difference, shape, and optional torch checks."""
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import time

import numpy as np

if __package__:
    from .reset_operator import ContinuousResetOperator, DomainError, INPUTS, OUTPUTS
    from .reset_operator import discounted_first_hit, program_drift_diffusion
    from .study import policy_value
else:
    from reset_operator import ContinuousResetOperator, DomainError, INPUTS, OUTPUTS
    from reset_operator import discounted_first_hit, program_drift_diffusion
    from study import policy_value


HERE = Path(__file__).resolve().parent


def inputs(batch=True):
    data = dict(y=1.4, mu=-.2, sigma=.7, r=.4, kappa=1.1, c=.4,
                cost=.12, delay=.1, reset=1.)
    if batch:
        data.update(y=[[1.4, 1.6, 1.8], [1.5, 1.7, 2.]], mu=[[-.2], [.1]],
                    sigma=[.5, .7, .9], kappa=[.9, 1.1, 1.3], reset=[[.9], [1.1]])
    return {name: np.asarray(value, dtype=np.float64) for name, value in data.items()}


def fraction(error, reference, atol=2e-7, rtol=2e-5):
    return float(np.max(abs(error)/(atol+rtol*abs(reference))))


def derivative_checks():
    p, operator = inputs(), ContinuousResetOperator()
    tape = operator.evaluate(**p)
    rng = np.random.default_rng(20261206)
    tangents = {name: np.asarray(rng.normal(size=value.shape))*.2 for name, value in p.items()}
    weights = {name: rng.normal(size=tape.shape) for name in OUTPUTS}
    jvp, vjp = tape.jvp(tangents).as_dict(), tape.vjp(weights)
    eps = 1e-6
    plus = operator.evaluate(**{name: v+eps*tangents[name] for name, v in p.items()}).channels.as_dict()
    minus = operator.evaluate(**{name: v-eps*tangents[name] for name, v in p.items()}).channels.as_dict()
    jvp_error = max(fraction(jvp[name]-(plus[name]-minus[name])/(2*eps), jvp[name]) for name in OUTPUTS)
    def loss(values):
        result = operator.evaluate(**values).channels.as_dict()
        return sum(float(np.sum(weights[name]*result[name])) for name in OUTPUTS)
    per_input = {}
    for name, parameter in p.items():
        fd = np.empty(parameter.shape)
        for index in np.ndindex(parameter.shape):
            left, right = {n: v.copy() for n, v in p.items()}, {n: v.copy() for n, v in p.items()}
            left[name][index] += eps
            right[name][index] -= eps
            fd[index] = (loss(left)-loss(right))/(2*eps)
        per_input[name] = dict(max_abs=float(np.max(abs(fd-vjp[name]))),
                               tolerance_fraction=fraction(fd-vjp[name], vjp[name]),
                               input_shape=list(parameter.shape), gradient_shape=list(vjp[name].shape))
    pairing_left = sum(float(np.sum(weights[name]*jvp[name])) for name in OUTPUTS)
    pairing_right = sum(float(np.sum(tangents[name]*vjp[name])) for name in INPUTS)
    p['mu'][0, 0] += .03
    retained = tape.vjp(weights)
    frozen = max(float(np.max(abs(retained[name]-vjp[name]))) for name in INPUTS)
    return dict(jvp_tolerance_fraction=jvp_error, vjp_by_input=per_input,
                adjoint_identity_relative=abs(pairing_left-pairing_right)/(1+abs(pairing_left)),
                frozen_tape_change=frozen)


def equation_checks():
    p, operator = inputs(), ContinuousResetOperator()
    tape = operator.evaluate(**p)
    out = tape.channels
    eps = 2e-4
    plus = operator.evaluate(**{**p, 'y': p['y']+eps}).channels.value
    minus = operator.evaluate(**{**p, 'y': p['y']-eps}).channels.value
    dy, dyy = (plus-minus)/(2*eps), (plus-2*out.value+minus)/eps**2
    residual = p['mu']*dy+p['sigma']**2/2*dyy-p['r']*out.value+p['kappa']*p['y']-p['c']
    near = operator.evaluate(**{**p, 'y': out.boundary+1e-7}).channels.value
    reset = operator.evaluate(**{**p, 'y': p['reset']}).channels.value
    matching = near+p['cost']-np.exp(-p['r']*p['delay'])*reset
    broadcast = dict(zip(INPUTS, np.broadcast_arrays(*(p[name] for name in INPUTS))))
    independent = np.empty(out.value.shape)
    for idx in np.ndindex(out.value.shape):
        independent[idx] = policy_value(float(broadcast['y'][idx]), float(out.boundary[idx]),
                                         *(float(broadcast[name][idx]) for name in INPUTS[1:]))
    return dict(root=tape.diagnostics['maximum_normalized_root_residual'],
                ode_finite_difference_max_abs=float(np.max(abs(residual))),
                matching_limit_max_abs=float(np.max(abs(matching))),
                independent_renewal_max_abs=float(np.max(abs(independent-out.value))),
                risk_min=float(out.risk.min()), risk_max=float(out.risk.max()),
                count_minus_risk_min=float(np.min(out.repeat_count-out.risk)),
                diagnostics=tape.diagnostics)


def precision_checks():
    represented = {name: value.astype(np.float32) for name, value in inputs().items()}
    single = ContinuousResetOperator(dtype=np.float32).evaluate(**represented)
    double = ContinuousResetOperator(dtype=np.float64).evaluate(**represented)
    weights = {name: np.full(single.shape, (i+1)*.2) for i, name in enumerate(OUTPUTS)}
    sg, dg = single.vjp(weights), double.vjp(weights)
    forward = max(fraction(single.channels.as_dict()[name]-double.channels.as_dict()[name],
                           double.channels.as_dict()[name], 2e-6, 3e-5) for name in OUTPUTS)
    backward = max(fraction(sg[name]-dg[name], dg[name], 2e-6, 8e-5) for name in INPUTS)
    return dict(forward_tolerance_fraction=forward, backward_tolerance_fraction=backward,
                output_dtype=str(single.channels.value.dtype), gradient_dtype=str(sg['mu'].dtype))


def rejection_checks():
    p, rejected = inputs(False), []
    checks = {'sigma_zero': dict(sigma=0.), 'r_zero': dict(r=0.), 'kappa_negative': dict(kappa=-1.),
              'cost_zero': dict(cost=0.), 'delay_negative': dict(delay=-.01),
              'nonfinite': dict(mu=np.nan), 'absent_root': dict(reset=-100.),
              'outside_active': dict(y=-100.), 'empty': dict(y=np.array([]))}
    for name, change in checks.items():
        try:
            ContinuousResetOperator().evaluate(**{**p, **change})
        except DomainError:
            rejected.append(name)
    for name, settings in {'gap_floor': dict(min_gap=10.), 'denominator_floor': dict(min_denominator=1.)}.items():
        try:
            ContinuousResetOperator(**settings).evaluate(**p)
        except DomainError:
            rejected.append(name)
    inverse_checks = {'risk_order': (.8, .2, .9, .7, .8),
                      'risk_ratio': (.8, .2, .9, .7, .7**5),
                      'zero_risk': (.8, .2, .9, 0., .1),
                      'discount_order': (.8, .9, .2, .7, .5)}
    for name, arguments in inverse_checks.items():
        try:
            program_drift_diffusion(*arguments)
        except DomainError:
            rejected.append(name)
    return dict(expected=len(checks)+2+len(inverse_checks), rejected=rejected)


def identification_smoke():
    started = time.perf_counter()
    operator, p = ContinuousResetOperator(), inputs(False)
    p.update(y=np.array([1.4, 1.7, 2.2, 3.]), mu=np.asarray(-.25), sigma=np.asarray(.65))
    target = operator.evaluate(**p).channels.as_dict()
    weights = dict(value=.1, risk=1., repeat_count=.2)
    theta = np.array([.15, np.log(1.05)])
    def evaluate(candidate):
        run = operator.evaluate(**{**p, 'mu': candidate[0], 'sigma': np.exp(candidate[1])})
        residual = {name: run.channels.as_dict()[name]-target[name] for name in weights}
        objective = .5*sum(weights[name]*float(np.sum(value*value)) for name, value in residual.items())
        return run, residual, objective
    history = []
    for step in range(12):
        tape, residual, objective = evaluate(theta)
        history.append(dict(step=step, loss=objective, mu=float(theta[0]), sigma=float(np.exp(theta[1]))))
        if objective < 1e-22:
            break
        vjp = tape.vjp({name: weights[name]*value for name, value in residual.items()})
        gradient = np.array([vjp['mu'], vjp['sigma']*np.exp(theta[1])])
        columns = [tape.jvp({'mu': 1.}).as_dict(), tape.jvp({'sigma': np.exp(theta[1])}).as_dict()]
        jacobian = np.column_stack([np.concatenate([np.sqrt(weights[name])*col[name] for name in weights]) for col in columns])
        direction = np.linalg.solve(jacobian.T@jacobian+1e-8*np.eye(2), -gradient)
        accepted = False
        for cut in range(12):
            candidate = theta+2.**(-cut)*direction
            try:
                candidate_loss = evaluate(candidate)[2]
            except DomainError:
                continue
            if candidate_loss < objective:
                theta, accepted = candidate, True
                break
        if not accepted:
            break
    final_loss = evaluate(theta)[2]
    derivative_seconds = time.perf_counter()-started
    first = discounted_first_hit(.8, -.25, .65, .2)
    second = discounted_first_hit(.8, -.25, .65, .9)
    started = time.perf_counter()
    programmed = program_drift_diffusion(.8, .2, .9, first, second)
    inverse_seconds = time.perf_counter()-started
    return dict(observation_model='value/risk/repeat at four states; analytic VJP and JVP',
                final_mu=float(theta[0]), final_sigma=float(np.exp(theta[1])),
                final_loss=final_loss, history=history, gradient_seconds=derivative_seconds,
                parameter_max_abs_error=max(abs(theta[0]+.25), abs(np.exp(theta[1])-.65)),
                direct_inverse_mu=float(programmed['mu']), direct_inverse_sigma=float(programmed['sigma']),
                direct_inverse_seconds=inverse_seconds,
                direct_inverse_parameter_max_abs_error=max(abs(float(programmed['mu'])+.25), abs(float(programmed['sigma'])-.65)),
                comparison='different observation models; these timings are not a training speed comparison')


def optional_torch_checks():
    if importlib.util.find_spec('torch') is None:
        return dict(available=False, gradcheck=None, reason='optional torch dependency is absent')
    import torch
    if __package__:
        from .torch_operator import ContinuousResetLayer
    else:
        from torch_operator import ContinuousResetLayer
    layer = ContinuousResetLayer()
    results = []
    for batch in (False, True):
        arguments = tuple(torch.tensor(inputs(batch)[name], dtype=torch.float64, requires_grad=True) for name in INPUTS)
        results.append(bool(torch.autograd.gradcheck(layer, arguments, eps=1e-6, atol=2e-7, rtol=2e-5)))
    arguments = tuple(torch.tensor(inputs()[name], dtype=torch.float32, requires_grad=True) for name in INPUTS)
    output = layer(*arguments)
    sum((i+1)*.2*part.sum() for i, part in enumerate(output)).backward()
    reference = ContinuousResetOperator(dtype=np.float32).evaluate(**inputs())
    gradients = reference.vjp({name: np.full(reference.shape, (i+1)*.2) for i, name in enumerate(OUTPUTS)})
    error = max(fraction(v.grad.numpy()-gradients[name], gradients[name], 2e-6, 8e-5) for name, v in zip(INPUTS, arguments))
    return dict(available=True, version=torch.__version__, gradcheck_scalar=results[0],
                gradcheck_broadcast=results[1], float32_vjp_tolerance_fraction=error)


def main():
    started = time.perf_counter()
    derivative, equations, precision = derivative_checks(), equation_checks(), precision_checks()
    rejections, smoke, torch_result = rejection_checks(), identification_smoke(), optional_torch_checks()
    gates = dict(jvp=derivative['jvp_tolerance_fraction'] <= 1,
                 vjp=all(row['tolerance_fraction'] <= 1 and row['input_shape'] == row['gradient_shape'] for row in derivative['vjp_by_input'].values()),
                 adjoint_identity=derivative['adjoint_identity_relative'] < 2e-11,
                 frozen_tape=derivative['frozen_tape_change'] == 0,
                 equations=equations['root'] < 2e-13 and equations['ode_finite_difference_max_abs'] < 1e-6 and equations['matching_limit_max_abs'] < 1e-10 and equations['independent_renewal_max_abs'] < 1e-10,
                 risk_count=0 <= equations['risk_min'] <= equations['risk_max'] <= 1 and equations['count_minus_risk_min'] >= 0,
                 float32=precision['forward_tolerance_fraction'] <= 1 and precision['backward_tolerance_fraction'] <= 1,
                 domains=len(rejections['rejected']) == rejections['expected'],
                 local_identification=smoke['parameter_max_abs_error'] < 1e-7 and smoke['final_loss'] < 1e-14,
                 direct_inverse=smoke['direct_inverse_parameter_max_abs_error'] < 1e-10)
    if torch_result['available']:
        gates['torch_autograd'] = torch_result['gradcheck_scalar'] and torch_result['gradcheck_broadcast'] and torch_result['float32_vjp_tolerance_fraction'] <= 1
    gates = {name: bool(passed) for name, passed in gates.items()}
    files = ['OPERATOR_PROTOCOL.md', 'reset_operator.py', 'torch_operator.py', 'test_reset_operator.py']
    report = dict(python=platform.python_version(), numpy=np.__version__, internal_dtype='float64',
                  source_sha256={name: hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in files},
                  derivatives=derivative, equations=equations, precision=precision, domain_rejections=rejections,
                  local_identification=smoke, optional_torch=torch_result, gates=gates,
                  all_available_gates_pass=all(gates.values()), seconds=time.perf_counter()-started)
    (HERE/'operator_results.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(gates=gates, torch_available=torch_result['available'], seconds=report['seconds'])))
    if not all(gates.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
