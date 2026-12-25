"""NumPy qualification of the recurrent boundary and time-semantics derivation."""
import hashlib
import itertools
import json
from pathlib import Path
import platform
import time

import numpy as np


HERE = Path(__file__).resolve().parent


def beta(mu, sigma, discount):
    root = np.sqrt(mu * mu + 2 * discount * sigma * sigma)
    return (mu + root) / sigma**2 if mu >= 0 else 2 * discount / (root - mu)


def principal_w_negative(value):
    """Monotone inversion on [-1, 0]; deliberately independent of the QVI root."""
    if not -np.exp(-1) <= value <= 0:
        raise ValueError("principal real branch domain")
    left, right = -1., 0.
    for _ in range(80):
        middle = (left + right) / 2
        if middle * np.exp(middle) < value:
            left = middle
        else:
            right = middle
    return (left + right) / 2


def boundary(mu, sigma, r, kappa, c, cost, delay, reset):
    rate = beta(mu, sigma, r)
    b0 = c / kappa - mu / r - 1 / rate
    survival = np.exp(-r * delay)
    positive = (1 - survival) * (reset - b0) + r * cost / kappa
    if positive <= 0:
        raise ValueError("no positive reset gap in the declared model")
    q = rate * positive + survival
    return reset - (q + principal_w_negative(-survival * np.exp(-q))) / rate


def value(y, b, mu, sigma, r, kappa, c):
    rate = beta(mu, sigma, r)
    z = rate * np.maximum(np.asarray(y) - b, 0.)
    small = z < 1e-3
    shape = np.where(small, z*z*(.5-z/6+z*z/24-z**3/120+z**4/720),
                     z + np.expm1(-z))
    b0 = c / kappa - mu / r - 1 / rate
    return kappa / r * (b - b0 + shape / rate)


def matching(b, mu, sigma, r, kappa, c, cost, delay, reset):
    return float(value(b, b, mu, sigma, r, kappa, c) + cost
                 - np.exp(-r*delay) * value(reset, b, mu, sigma, r, kappa, c))


def policy_value(y, b, mu, sigma, r, kappa, c, cost, delay, reset):
    """Renewal value of an arbitrary fixed threshold, without smooth fitting."""
    rate, s = beta(mu, sigma, r), np.exp(-r * delay)
    p = lambda z: kappa*z/r + kappa*mu/r**2 - c/r
    amplitude = (-cost+s*p(reset)-p(b))/(1-s*np.exp(-rate*(reset-b)))
    return p(y)+amplitude*np.exp(-rate*(y-b))


def boundary_qualification():
    grid = itertools.product([.2, .9], [-.45, 0., .35], [.2, .6, 1.1],
                             [.8, 1.4], [.03, .4], [0., .15], [.2, 1.])
    maximum = dict(root=0., matching=0., ode=0., smooth_fit=0., value_risk=0.,
                   cost_derivative=0., reset_derivative=0., renewal_value=0.)
    minimum = dict(intervention_gap=float('inf'), stopped_qvi_slack=float('inf'),
                   policy_improvement=float('inf'))
    count = 0
    for r, mu, sigma, kappa, cost, delay, gap_to_b0 in grid:
        c, rate = .4, beta(mu, sigma, r)
        b0 = c/kappa-mu/r-1/rate
        reset = b0+gap_to_b0
        args = (mu, sigma, r, kappa, c, cost, delay, reset)
        b = boundary(*args)
        left, right = reset-1., reset
        while matching(left, *args) >= 0:
            left = reset-2*(reset-left)
        for _ in range(85):
            middle = (left+right)/2
            if matching(middle, *args) > 0:
                right = middle
            else:
                left = middle
        maximum['root'] = max(maximum['root'], abs(b-(left+right)/2)/(1+abs(b)))
        maximum['matching'] = max(maximum['matching'], abs(matching(b, *args))/(1+abs(b)))
        x = np.array([1e-8, .001, .03, .2, 1., 3.]) / max(1., rate)
        y, h = b+x, np.exp(-rate*x)
        u = value(y, b, mu, sigma, r, kappa, c)
        ub = value(b, b, mu, sigma, r, kappa, c)
        first = -kappa/r*np.expm1(-rate*x)
        second = kappa*rate/r*h
        residual = mu*first+sigma**2/2*second-r*u+kappa*y-c
        maximum['ode'] = max(maximum['ode'], float(np.max(abs(residual)/(1+abs(u)+abs(y)))))
        particular = lambda z: kappa*z/r + kappa*mu/r**2-c/r
        amplitude = (-cost+np.exp(-r*delay)*particular(reset)-particular(b))/(1-np.exp(-r*delay-rate*(reset-b)))
        maximum['smooth_fit'] = max(maximum['smooth_fit'], abs(kappa/r-rate*amplitude)/(1+kappa/r))
        maximum['value_risk'] = max(maximum['value_risk'], float(np.max(abs((u-ub)-kappa/r*(x-(1-h)/rate)))/(1+abs(ub))))
        minimum['intervention_gap'] = min(minimum['intervention_gap'], float(np.min(u-ub)))
        minimum['stopped_qvi_slack'] = min(minimum['stopped_qvi_slack'], float(r*ub-kappa*b+c))
        policy = policy_value(y, b, *args)
        maximum['renewal_value'] = max(maximum['renewal_value'], float(np.max(abs(policy-u)/(1+abs(u)))))
        for alternative in b+(reset-b)*np.array([-1., -.5, .25, .5]):
            gap = value(reset+.3, b, mu, sigma, r, kappa, c)-policy_value(reset+.3, alternative, *args)
            minimum['policy_improvement'] = min(minimum['policy_improvement'], float(gap))
        denominator = 1-np.exp(-r*delay-rate*(reset-b))
        for index, key, expected in [(5, 'cost_derivative', -r/(kappa*denominator)),
                                    (7, 'reset_derivative', np.exp(-r*delay)*(-np.expm1(-rate*(reset-b)))/denominator)]:
            eps = 1e-5 * (cost if index == 5 else max(1., abs(reset)))
            plus, minus = list(args), list(args)
            plus[index] += eps
            minus[index] -= eps
            observed = (boundary(*plus)-boundary(*minus))/(2*eps)
            maximum[key] = max(maximum[key], abs(observed-expected)/(1+abs(expected)))
        count += 1
    scales = []
    mu, sigma, r, kappa = -.2, .7, .4, 1.1
    rate = beta(mu, sigma, r)
    for x in [1e-1, 1e-3, 1e-5, 1e-7, 1e-9]:
        scales.append(dict(margin=x, call_gradient=float(-kappa/r*np.expm1(-rate*x)),
                           risk_gradient=float(-rate*np.exp(-rate*x))))
    return dict(parameter_settings=count, normalized_maximum=maximum,
                minimum_inequality_slack=minimum, near_boundary_gradients=scales)


def inverse_and_gauges():
    discounts, margin = [.2, .9], .8
    error = 0.
    for mu, sigma in itertools.product([-.5, 0., .4], [.2, .7, 1.1]):
        rates = np.array([beta(mu, sigma, v) for v in discounts])
        risk = np.exp(-margin*rates)
        measured = -np.log(risk)/margin
        d = np.diff(np.array(discounts)/measured)[0]/np.diff(measured)[0]
        drift = d*measured[0]-discounts[0]/measured[0]
        error = max(error, abs(d-sigma*sigma/2), abs(drift-mu))
    lambdas = np.array([.05, .15, .4, .8, 1.5, 3.])
    theta = np.array([1.2, .1, 1.6, -.25, .7])  # Y0, boundary, reset, drift, sigma
    def observations(t):
        y, b, a, mu, sigma = t
        rates = np.array([beta(mu, sigma, v) for v in lambdas])
        return np.exp(-rates*(y-b))/(-np.expm1(-lambdas*.12-rates*(a-b)))
    translated = theta+np.array([2., 2., 2., 0., 0.])
    scaled = theta*3.4
    baseline = observations(theta)
    jacobian = np.column_stack([(observations(theta+np.eye(5)[i]*1e-5)
                                -observations(theta-np.eye(5)[i]*1e-5))/2e-5 for i in range(5)])
    directions = np.column_stack([np.array([1., 1., 1., 0., 0.]), theta])
    invalid_ratio = np.array([1., 1.5, 5.])
    return dict(known_margin_recovery_max_abs=float(error),
                translation_max_abs=float(np.max(abs(observations(translated)-baseline))),
                scale_max_abs=float(np.max(abs(observations(scaled)-baseline))),
                null_direction_max_abs=float(np.max(abs(jacobian@directions))),
                jacobian_singular_values=np.linalg.svd(jacobian, compute_uv=False).tolist(),
                example_beta_ratios=invalid_ratio.tolist(),
                positive_diffusion_admissible=((invalid_ratio > 1)&(invalid_ratio < discounts[1]/discounts[0])).tolist())


def partition_and_delay():
    up, down = np.array([.9, 1.3, .7, .6, 0.]), np.array([1.8, 1., 1.5, .8, 1.2])
    killed = np.diag(-(up+down))+np.diag(up[:-1], -1)+np.diag(down[1:], 1)
    identity, rows, equality = np.eye(5), [], 0.
    for h in [.1, .05, .025, .0125]:
        full = np.linalg.solve(identity-h*killed, identity)
        half = np.linalg.solve(identity-h/2*killed, identity)
        defect = full-half@half
        derived = h*h/4*half@half@killed@killed@full
        equality = max(equality, float(np.max(abs(defect-derived))))
        rows.append(dict(dt=h, induced_one_norm=float(np.linalg.norm(defect, 1))))
    orders = [float(np.log2(rows[i]['induced_one_norm']/rows[i+1]['induced_one_norm'])) for i in range(3)]
    delays, mass_error, stationary_error, minimum_state = [], 0., 0., 1.
    physical_delay, absorption_rate = .05, 3.
    for dt in [.025, .0125, .00625]:
        slots = int(round(physical_delay/dt))
        p, queue = 0., np.zeros(slots)
        queue[-1] = 1.  # event at physical time zero
        first_event = None
        observed_rates = []
        for step in range(1, 6001):
            v = p/(1+dt*absorption_rate)
            e = dt*absorption_rate*v
            p, queue = v+queue[0], np.r_[queue[1:], e]
            mass_error = max(mass_error, abs(p+queue.sum()-1))
            minimum_state = min(minimum_state, p, float(queue.min()))
            if e > 0 and first_event is None:
                first_event = step*dt
            if step >= 5900:
                observed_rates.append(e/dt)
        expected = 1/(1/absorption_rate+physical_delay+dt)
        stationary_error = max(stationary_error, abs(np.mean(observed_rates)-expected))
        delays.append(dict(dt=dt, slots=slots, measured_first_repeat=first_event,
                           predicted_minimum_repeat=(slots+1)*dt,
                           simulated_stationary_rate=float(np.mean(observed_rates)),
                           discrete_stationary_rate=expected,
                           continuous_stationary_rate=1/(1/absorption_rate+physical_delay)))
    return dict(generator=killed.tolist(), partition_rows=rows, observed_local_orders=orders,
                partition_identity_max_abs=equality, delay_rows=delays,
                queue_mass_error=mass_error, queue_minimum_state=minimum_state,
                stationary_rate_error=float(stationary_error))


def main():
    started = time.perf_counter()
    bound, inverse, partition = boundary_qualification(), inverse_and_gauges(), partition_and_delay()
    maximum, minimum = bound['normalized_maximum'], bound['minimum_inequality_slack']
    gates = dict(
        boundary_and_value=max(maximum[k] for k in ['root', 'matching', 'ode', 'value_risk', 'renewal_value']) < 2e-10,
        smooth_fit=maximum['smooth_fit'] < 2e-12,
        qvi_and_policy_inequalities=min(minimum.values()) >= -2e-10,
        implicit_boundary_derivatives=max(maximum[k] for k in ['cost_derivative', 'reset_derivative']) < 2e-6,
        generator_inverse=inverse['known_margin_recovery_max_abs'] < 1e-10,
        gauge_invariances=max(inverse[k] for k in ['translation_max_abs', 'scale_max_abs']) < 1e-10,
        gauge_null_directions=inverse['null_direction_max_abs'] < 1e-7,
        partition_identity=partition['partition_identity_max_abs'] < 2e-13,
        queue_and_stationarity=partition['queue_mass_error'] < 1e-10 and partition['queue_minimum_state'] >= 0 and partition['stationary_rate_error'] < 1e-10,
        repeat_spacing=all(abs(q['measured_first_repeat']-q['predicted_minimum_repeat']) < 1e-12 for q in partition['delay_rows']))
    gates = {name: bool(passed) for name, passed in gates.items()}
    source = {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
              for name in ['PROTOCOL.md', 'DERIVATION.md', 'study.py']}
    report = dict(source_commit='951e6f06b6b5a0595a3714df7767426f8e71c546',
                  source_sha256=source, python=platform.python_version(), numpy=np.__version__,
                  device='cpu', dtype='float64', training_steps=0,
                  boundary=bound, identifiability=inverse, temporal=partition,
                  gates=gates, all_pass=all(gates.values()), seconds=time.perf_counter()-started)
    (HERE/'results.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(gates=gates, seconds=report['seconds']), allow_nan=False))
    if not all(gates.values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
