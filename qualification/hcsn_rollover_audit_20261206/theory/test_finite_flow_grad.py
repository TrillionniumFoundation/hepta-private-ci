"""Frozen independent finite-difference and identification qualification."""
import hashlib
import json
import platform
import time
import warnings
from pathlib import Path

import numpy as np
import scipy

from finite_flow_grad import (ContinuousResetFlow, FiniteRenewalOperator, FLOW_INPUTS,
                              FLOW_OUTPUTS, RESET_INPUTS, RESET_OUTPUTS, first_passage_partials)
from finite_renewal import first_passage, population_statistics
from reset_operator import DomainError

HERE = Path(__file__).resolve().parent


def error_fraction(analytic, numerical):
    return float(np.max(abs(np.asarray(analytic)-numerical)/(1+abs(np.asarray(analytic)))))


def shifted(values, name, index, amount):
    result = {k: np.array(v, dtype=np.float64, copy=True) for k, v in values.items()}
    result[name][index] += amount
    return result


def primitive_checks():
    op = FiniteRenewalOperator()
    derivative_error, hit_error, time_error, mass_error = 0., 0., 0., 0.
    rows = []
    for mu in [-.45, 0., .35]:
        for i, horizon in enumerate([.07, .19, .43, .91, 1.83]):
            p = dict(time=horizon, margin=.25+.03*i, mu=mu, sigma=.6,
                     reset_margin=.45, delay=.2)
            tape = op.evaluate(**p)
            local = 0.
            for name in FLOW_INPUTS:
                step = 1e-6*(1+abs(p[name]))
                plus, minus = dict(p), dict(p)
                plus[name] += step
                minus[name] -= step
                vp, vm = op.evaluate(**plus).channels.as_dict(), op.evaluate(**minus).channels.as_dict()
                analytic = tape.jvp({name: 1.}).as_dict()
                for out in FLOW_OUTPUTS:
                    local = max(local, error_fraction(analytic[out], (vp[out]-vm[out])/(2*step)))
                mass_error = max(mass_error, float(abs(analytic['active']+analytic['refractory'])))
            dc, df = first_passage_partials(p['time'], p['margin'], p['mu'], p['sigma'])
            h = {k: p[k] for k in ('time', 'margin', 'mu', 'sigma')}
            for name in h:
                step = 1e-6*(1+abs(h[name]))
                hp, hm = dict(h), dict(h)
                hp[name] += step
                hm[name] -= step
                vp, vm = first_passage(**hp), first_passage(**hm)
                hit_error = max(hit_error, error_fraction(dc[name], (vp['cdf']-vm['cdf'])/(2*step)),
                                error_fraction(df[name], (vp['density']-vm['density'])/(2*step)))
            derivative_error = max(derivative_error, local)
            time_error = max(time_error, float(abs(tape.jvp({'time': 1.}).count-tape.channels.rate)))
            rows.append(dict(mu=mu, time=horizon, max_scaled_error=local))
    return dict(rows=rows, max_scaled_error=derivative_error, first_hit_error=hit_error,
                count_time_equals_rate_error=time_error, mass_derivative_error=mass_error)


def parameters(broadcast=False):
    p = dict(time=.8, y=.7, mu=-.25, sigma=.65, r=.7, kappa=1.2, c=.15,
             cost=.35, delay=.16, reset=1.)
    if broadcast:
        p.update(time=np.array([[.12, .5, 1.4]]), y=np.array([[.65], [1.05]]),
                 mu=np.array([[-.3], [.1]]), sigma=np.array([[.6, .7, .8]]),
                 kappa=np.array([[1.1], [1.3]]), cost=np.array([[.3, .35, .4]]),
                 reset=np.array([.95, 1.05, 1.15]))
    return {k: np.asarray(v) for k, v in p.items()}


def composed_checks(rng):
    rows = []
    for broadcast in [False, True]:
        p = parameters(broadcast)
        op, tape = ContinuousResetFlow(), ContinuousResetFlow().evaluate(**p)
        weights = {name: rng.normal(size=tape.shape) for name in RESET_OUTPUTS}
        directions = {name: rng.normal(size=value.shape) for name, value in p.items()}
        gradients = tape.vjp(weights)
        max_error, by_input = 0., {}
        for name in RESET_INPUTS:
            local = 0.
            for index in np.ndindex(p[name].shape):
                step = 1e-6*(1+abs(float(p[name][index])))
                vp = op.evaluate(**shifted(p, name, index, step)).channels.as_dict()
                vm = op.evaluate(**shifted(p, name, index, -step)).channels.as_dict()
                numerical = sum(np.sum(weights[k]*(vp[k]-vm[k])) for k in RESET_OUTPUTS)/(2*step)
                local = max(local, error_fraction(gradients[name][index], numerical))
            by_input[name] = local
            max_error = max(max_error, local)
        jt = tape.jvp(directions).as_dict()
        left = sum(np.sum(weights[k]*jt[k]) for k in RESET_OUTPUTS)
        right = sum(np.sum(gradients[k]*directions[k]) for k in RESET_INPUTS)
        # Independent directional reevaluation also checks the implemented JVP.
        step = 1e-6
        plus = {k: v+step*directions[k] for k, v in p.items()}
        minus = {k: v-step*directions[k] for k, v in p.items()}
        vp, vm = op.evaluate(**plus).channels.as_dict(), op.evaluate(**minus).channels.as_dict()
        jvp_error = max(error_fraction(jt[k], (vp[k]-vm[k])/(2*step)) for k in RESET_OUTPUTS)
        rows.append(dict(broadcast=broadcast, output_shape=list(tape.shape), by_input=by_input,
                         vjp_scaled_error=max_error, jvp_scaled_error=jvp_error,
                         adjoint_error=float(abs(left-right)/(1+abs(left)))))
    return rows


def transition_checks():
    p = dict(time=.36, margin=.13, mu=0., sigma=.9, reset_margin=.16, delay=.18)
    op, tape = FiniteRenewalOperator(), FiniteRenewalOperator().evaluate(**p)
    rows, derivative_error = [], 0.
    for name in ('time', 'delay'):
        step = 2e-6
        pp, pm = dict(p), dict(p)
        pp[name] += step
        pm[name] -= step
        vp, vm = op.evaluate(**pp).channels.as_dict(), op.evaluate(**pm).channels.as_dict()
        derivative = tape.jvp({name: 1.}).as_dict()
        derivative_error = max(derivative_error, *(error_fraction(derivative[k], (vp[k]-vm[k])/(2*step))
                                                   for k in FLOW_OUTPUTS))
    for epsilon in [.02, .01, .005, .0025]:
        hit = first_passage(epsilon, .45, 0., .9)
        _, df = first_passage_partials(epsilon, .45, 0., .9)
        rows.append(dict(epsilon=epsilon, cdf=float(hit['cdf']), first=float(hit['density']),
                         second=float(df['time'])))
    flat = all(abs(rows[-1][k]) < 1e-12 for k in ('cdf', 'first', 'second'))
    decreasing = all(abs(rows[i+1][k]) < abs(rows[i][k])
                     for i in range(len(rows)-1) for k in ('cdf', 'first', 'second'))
    return dict(at_integer_transition_error=derivative_error, new_term_limits=rows,
                flat_sequence=flat, decreasing_sequence=decreasing)


def precision_checks(rng):
    p = {k: np.asarray(v, dtype=np.float32) for k, v in parameters(True).items()}
    t32 = ContinuousResetFlow(dtype=np.float32).evaluate(**p)
    t64 = ContinuousResetFlow(dtype=np.float64).evaluate(**p)
    weights = {k: rng.normal(size=t32.shape).astype(np.float32) for k in RESET_OUTPUTS}
    directions = {k: np.asarray(rng.normal(size=v.shape), dtype=np.float32) for k, v in p.items()}
    pairs = [('forward', t32.channels.as_dict(), t64.channels.as_dict()),
             ('jvp', t32.jvp(directions).as_dict(), t64.jvp(directions).as_dict()),
             ('vjp', t32.vjp(weights), t64.vjp(weights))]
    return {label: max(error_fraction(v64[k], v32[k]) for k in v64)
            for label, v32, v64 in pairs}


def domain_checks():
    base = dict(time=.4, margin=.3, mu=-.2, sigma=.7, reset_margin=.5, delay=.1)
    cases = [('time', -1.), ('margin', 0.), ('sigma', 0.), ('reset_margin', 0.),
             ('delay', 0.), ('time', np.inf), ('margin', []), ('mu', 'bad')]
    rejected = []
    for name, value in cases:
        try:
            FiniteRenewalOperator().evaluate(**dict(base, **{name: value}))
        except (DomainError, ValueError, TypeError):
            rejected.append(name+':'+str(value))
    for label, call in [
        ('term_cap', lambda: FiniteRenewalOperator(max_terms=2).evaluate(**base)),
        ('public_overflow', lambda: FiniteRenewalOperator(dtype=np.float32).evaluate(**dict(base, time=1e100))),
        ('cotangent_nan', lambda: FiniteRenewalOperator().evaluate(**base).vjp({'count': np.nan})),
        ('unknown_tangent', lambda: FiniteRenewalOperator().evaluate(**base).jvp({'age': 1.})),
        ('unknown_cotangent', lambda: FiniteRenewalOperator().evaluate(**base).vjp({'age': 1.})),
        ('float16', lambda: ContinuousResetFlow(dtype=np.float16)),
        ('composed_delay_zero', lambda: ContinuousResetFlow().evaluate(**dict(parameters(), delay=0.))),
    ]:
        try:
            call()
        except (DomainError, ValueError, TypeError):
            rejected.append(label)
    p = parameters(True)
    tape = ContinuousResetFlow().evaluate(**p)
    before = tape.jvp({'mu': 1.}).as_dict()
    p['time'][...] += 2
    p['y'][...] += 5
    after = tape.jvp({'mu': 1.}).as_dict()
    change = max(float(np.max(abs(before[k]-after[k]))) for k in RESET_OUTPUTS)
    return dict(rejected=rejected, expected_rejections=len(cases)+7, frozen_tape_change=change)


def identification():
    p = parameters()
    p.update(time=np.array([[.12, .3, .7, 1.4, 2.5]]), y=np.array([[.65], [1.05]]))
    op = ContinuousResetFlow()
    truth = np.array([-.25, np.log(.65)])
    def evaluate(theta):
        tape = op.evaluate(**dict(p, mu=theta[0], sigma=np.exp(theta[1])))
        values = tape.channels.as_dict()
        vector = np.concatenate([values[k].ravel() for k in ('count', 'rate')])
        columns = []
        for direction in ({'mu': 1.}, {'sigma': np.exp(theta[1])}):
            derivative = tape.jvp(direction).as_dict()
            columns.append(np.concatenate([derivative[k].ravel() for k in ('count', 'rate')]))
        return vector, np.stack(columns, axis=1)
    target = evaluate(truth)[0]
    theta = np.array([.05, np.log(.85)])
    history = []
    for iteration in range(30):
        value, jac = evaluate(theta)
        residual = value-target
        loss = float(np.mean(residual**2))
        history.append(dict(iteration=iteration, mu=float(theta[0]), sigma=float(np.exp(theta[1])), mse=loss))
        if loss < 1e-24:
            break
        direction = np.linalg.solve(jac.T@jac+1e-10*np.eye(2), -jac.T@residual)
        accepted = False
        for power in range(20):
            candidate = theta+2.**(-power)*direction
            try:
                newloss = float(np.mean((evaluate(candidate)[0]-target)**2))
            except DomainError:
                continue
            if newloss < loss:
                theta, accepted = candidate, True
                break
        if not accepted:
            break
    value, jac = evaluate(theta)
    error = max(abs(theta[0]-truth[0]), abs(np.exp(theta[1])-.65))
    return dict(method='analytic-Jacobian damped Gauss-Newton; local identification, not strict WSP',
                truth=dict(mu=-.25, sigma=.65), final=dict(mu=float(theta[0]), sigma=float(np.exp(theta[1]))),
                max_parameter_error=float(error), final_mse=float(np.mean((value-target)**2)),
                final_jacobian_singular_values=np.linalg.svd(jac, compute_uv=False).tolist(), history=history)


def initial_atom_counterexample():
    delay, age = .15, .04
    release = delay-age
    args = dict(active_margins=[], active_weights=[], ages=[age], refractory_weights=[1.],
                mu=-.25, sigma=.7, reset_margin=.6, delay=delay)
    values = population_statistics(np.array([release-1e-8, release, release+1e-8]), **args)
    left = population_statistics(release, **dict(args, delay=delay-1e-8))['refractory']
    right = population_statistics(release, **dict(args, delay=delay+1e-8))['refractory']
    return dict(release_time=release, refractory=values['refractory'].tolist(),
                count=values['count'].tolist(), delay_left=float(left), delay_right=float(right),
                classical_delay_gradient_at_release='does not exist; not supplied by this API')


def main():
    start, rng = time.perf_counter(), np.random.default_rng(20261207)
    with warnings.catch_warnings(record=True) as recorded:
        warnings.simplefilter('always')
        primitive, composed = primitive_checks(), composed_checks(rng)
        transition, precision = transition_checks(), precision_checks(rng)
        domains, fit, atom = domain_checks(), identification(), initial_atom_counterexample()
    gates = dict(
        primitive_derivatives=max(primitive['max_scaled_error'], primitive['first_hit_error']) < 3e-5,
        time_and_mass_invariants=max(primitive['count_time_equals_rate_error'], primitive['mass_derivative_error']) < 2e-12,
        composed_derivatives=all(max(row['vjp_scaled_error'], row['jvp_scaled_error']) < 3e-5 for row in composed),
        adjoint=all(row['adjoint_error'] < 5e-12 for row in composed),
        integer_transition=transition['at_integer_transition_error'] < 3e-5 and transition['flat_sequence'] and transition['decreasing_sequence'],
        fp32=max(precision.values()) < 4e-5,
        domain_rejection=len(domains['rejected']) == domains['expected_rejections'],
        frozen_tape=domains['frozen_tape_change'] == 0,
        identification=fit['max_parameter_error'] < 2e-5 and fit['final_mse'] < 1e-12,
        age_atom_exception=atom['refractory'] == [1., 0., 0.] and atom['delay_left'] == 0 and atom['delay_right'] == 1)
    names = ['FINITE_FLOW_GRAD_PROTOCOL.md', 'FINITE_FLOW_GRAD.md', 'finite_flow_grad.py',
             'test_finite_flow_grad.py', 'reset_operator.py', 'finite_renewal.py']
    report = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
                  primitive=primitive, composed=composed, transition=transition, precision=precision,
                  domains=domains, identification=fit, initial_age_atom=atom,
                  source_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in names},
                  warnings=[str(w.message) for w in recorded], seconds=time.perf_counter()-start,
                  gates={k:bool(v) for k,v in gates.items()}, all_pass=bool(all(gates.values())))
    result = json.dumps(report, indent=2, allow_nan=False)+'\n'
    (HERE/'finite_flow_gradient_results.json').write_text(result)
    print(json.dumps(dict(gates=report['gates'], seconds=report['seconds'], warnings=report['warnings'])))
    if not report['all_pass']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
