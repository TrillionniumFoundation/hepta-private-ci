"""Constant-coefficient first-passage process with tick-end reset to zero.

The renewal law is exact only for piecewise observations of a *fixed* diffusion
restarting at zero. It does not replace the learnt time-varying network.
"""
import json
import math
from pathlib import Path

import numpy as np


def kernel(v, t, mu, sig, b):
    """Finite test domain only. Use experiment.passage for neural inference."""
    d = b-v
    if d <= 0:
        return 1., 0., 0.
    width, m = sig*math.sqrt(t), v+mu*t
    z, r = (mu*t-d)/width, (-mu*t-d)/width
    normal = .5*math.erfc(-z/math.sqrt(2))
    reflection = math.exp(2*mu*d/(sig*sig))*.5*math.erfc(-r/math.sqrt(2))
    hit = normal+reflection
    mean = m*(1-hit)-2*d*reflection
    # Difference of the two upper-truncated Gaussian second moments.
    phi = math.exp(-.5*z*z)/math.sqrt(2*math.pi)
    second = ((m*m+width**2)*(1-normal)
              - ((m+2*d)**2+width**2)*reflection + 2*d*width*phi)
    return hit, mean, second


def solve(n, dt, mu, sig, b):
    """Returns renewal events, first and second state moments, and mean closure."""
    unbroken = np.array([kernel(0., dt*i, mu, sig, b) for i in range(1, n+1)])
    first = np.diff(unbroken[:, 0], prepend=0.)
    exact, approx = unbroken.copy(), []
    exact[:, 0] = first
    v = 0.
    for k in range(n):
        if k:
            exact[k] += first[:k] @ exact[k-1::-1]
        p, v, _ = kernel(v, dt, mu, sig, b)
        approx.append([p, v])
    return exact, np.array(approx)


def bridge_simulation(n, dt, mu, sig, b, count=100000, seed=41681):
    """Analytically sample between-tick crossings conditional on the endpoint."""
    rng = np.random.default_rng(seed)
    v, rows = np.zeros(count), []
    for _ in range(n):
        x = v + mu*dt + sig*math.sqrt(dt)*rng.normal(size=count)
        # For x >= b crossing is certain. Otherwise use a Brownian bridge.
        chance = np.exp(-2*(b-v)*np.maximum(0., b-x)/(sig*sig*dt))
        event = rng.random(count) < chance
        v = np.where(event, 0., x)
        rows.append([event.mean(), v.mean(), (v*v).mean()])
    return np.array(rows)


def evaluate(n=24, dt=.5, mu=.35, sig=.7, b=1.):
    exact, approx = solve(n, dt, mu, sig, b)
    empirical = bridge_simulation(n, dt, mu, sig, b)
    sd, kappa = sig*math.sqrt(dt), 2*mu/(sig*sig)
    curvature = (2/(sd**2*math.sqrt(2*math.pi*math.e)) + kappa*kappa
                 + abs(kappa)/(sd*math.sqrt(2*math.pi)))
    # Isolate the single-transition error at the true mean.
    prior = np.insert(exact[:-1, 1], 0, 0.)
    variance = np.insert(exact[:-1, 2], 0, 0.) - prior**2
    local = np.array([kernel(v, dt, mu, sig, b)[0] for v in prior]) - exact[:, 0]
    limit = np.minimum(1., .5*curvature*variance)
    assert np.all(np.abs(local) <= limit+1e-12)
    deviation = np.max(abs(empirical[:, 0]-exact[:, 0]))
    bound = math.sqrt(math.log(2*n/.001)/(2*100000))
    assert deviation < bound
    return dict(settings=dict(ticks=n, dt=dt, drift=mu, sigma=sig, boundary=b,
                              simulations=100000, seed=41681),
                expected_events=float(exact[:, 0].sum()),
                collapsed_expected_events=float(approx[:, 0].sum()),
                maximum_MC_event_error=float(deviation), hoeffding_bound=bound,
                probability_curvature_bound=curvature,
                exact=exact.tolist(), collapsed=approx.tolist(), bridge=empirical.tolist(),
                local_delta=local.tolist(), local_bound=limit.tolist())


if __name__ == '__main__':
    result = evaluate()
    Path(__file__).with_name('renewal.json').write_text(json.dumps(result, indent=2)+'\n')
    print('Expected count, mean closure, Monte Carlo max error')
    print(result['expected_events'], result['collapsed_expected_events'],
          result['maximum_MC_event_error'])
    for i in [0, 1, 5, 23]:
        print(i+1, result['exact'][i], result['collapsed'][i], result['bridge'][i],
              result['local_delta'][i], result['local_bound'][i])
