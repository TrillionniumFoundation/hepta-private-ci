"""Independent finite differences, renewal oracle, and refinement diagnostics."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np
from scipy.linalg import solve_banded
from temporal import TemporalCell, State, band_apply


def scaled(a, b):
    return float(np.max(np.abs(np.asarray(a)-b)/(1+np.abs(a)+np.abs(b))))


def run():
    wall, cpu = time.perf_counter(), time.process_time()
    cells, records = [], {}
    def cell(**kw):
        result = TemporalCell(**kw)
        cells.append(result)
        return result
    c = cell()
    a, q = np.arange(1, 17, dtype=float), np.arange(1, 11, dtype=float)
    a, q = .8*a/a.sum(), .2*q/q.sum()
    s, target, eps = c.state(-.3, a, q), -.5, 1e-6
    def shifted(state, k, amount):
        b, a, q = state.boundary, state.active.copy(), state.refractory.copy()
        if k == 0:
            b += amount
        elif k <= c.bins:
            a[k-1] += amount
        else:
            q[k-c.bins-1] += amount
        return c.state(b, a, q)

    reset_errors = []
    # The third boundary places reset exactly on a cubic spline knot.
    frac = 3.5/c.bins
    knot = (c.model.reset-frac*c.model.upper)/(1-frac)
    for b in (-.15, -.7, knot):
        w, wb = c.reset_deposit(b)
        x = b+(c.model.upper-b)*c.y
        fd = (c.reset_deposit(b+eps)[0]-c.reset_deposit(b-eps)[0])/(2*eps)
        reset_errors.append(dict(boundary=b, weight_sum=float(w.sum()),
            physical_mean=float(x@w), derivative_sum=float(wb.sum()),
            physical_mean_derivative=float((1-c.y)@w+x@wb), fd_error=scaled(fd, wb)))
    assert max(r['fd_error'] for r in reset_errors) < 1e-7
    assert max(abs(r['weight_sum']-1)+abs(r['physical_mean']-c.model.reset)
               +abs(r['derivative_sum'])+abs(r['physical_mean_derivative']) for r in reset_errors) < 1e-12
    records['cubic_reset'] = reset_errors

    generator_errors = []
    for v in (-6.0, -1.0, 0.0, 4.0):
        bands, loss = c.generator(s.boundary, v)
        eb = scaled((c.generator(s.boundary+eps, v)[0][0]
                     -c.generator(s.boundary-eps, v)[0][0])/(2*eps), bands[1])
        ev = scaled((c.generator(s.boundary, v+eps)[0][0]
                     -c.generator(s.boundary, v-eps)[0][0])/(2*eps), bands[2])
        columns = bands[0, 1].copy()
        columns[:-1] += bands[0, 2, :-1]
        columns[1:] += bands[0, 0, 1:]
        columns[0] += loss[0]
        generator_errors.append(dict(velocity=v, b_error=eb, velocity_error=ev,
                                     conservation_residual=float(np.max(np.abs(columns)))))
    assert max(max(r['b_error'], r['velocity_error']) for r in generator_errors) < 1e-7
    records['sg_geometry'] = generator_errors

    ap, aq, bb, ee = np.sin(np.arange(c.bins)), np.cos(np.arange(c.ages)), .4, .3
    def objective(state, dest):
        trace = c.step(state, dest)
        return bb*trace.after.boundary+ap@trace.after.active+aq@trace.after.refractory+ee*trace.events
    trace = c.step(s, target)
    pb = c.pullback(trace, boundary=bb, active=ap, refractory=aq, events=ee)
    grad = np.r_[pb['boundary'], pb['active'], pb['refractory'], pb['target_boundary']]
    fd = [(objective(shifted(s, k, eps), target)-objective(shifted(s, k, -eps), target))/(2*eps)
          for k in range(1+c.bins+c.ages)]
    fd.append((objective(s, target+eps)-objective(s, target-eps))/(2*eps))
    assert scaled(grad, np.array(fd)) < 1e-7
    records['single_step_vjp'] = dict(coordinates=len(fd), scaled_error=scaled(grad, np.array(fd)),
        forward_residual=trace.forward_residual, adjoint_residual=pb['adjoint_residual'])

    observation_errors = []
    obs = c.observations(s)
    for seed in (np.array([1., 0.]), np.array([0., 1.])):
        pb = c.observation_pullback(obs, seed)
        grad = np.r_[pb['boundary'], pb['active'], pb['refractory']]
        fd = [(seed@c.observations(shifted(s, k, eps)).value
               -seed@c.observations(shifted(s, k, -eps)).value)/(2*eps)
              for k in range(len(grad))]
        observation_errors.append(scaled(grad, np.array(fd)))
    f = c.model.fields(s.boundary)
    endpoint_error = max(abs(obs.refractory[0, -1]-f.cost/f.call(c.model.upper)),
                         abs(obs.refractory[1, -1]-f.risk(s.boundary)))
    assert max(observation_errors) < 1e-7 and endpoint_error < 1e-12
    records['observations'] = dict(scaled_errors=observation_errors, delay_endpoint_error=endpoint_error)

    horizon = 24
    costs = .3+.1*np.sin(.4+np.arange(horizon)*.27)
    initial_cost = .28
    feature_seeds = np.stack((np.cos(np.arange(horizon)*.13), -.7*np.sin(.2+np.arange(horizon)*.19)), axis=1)/horizon
    event_seeds = .1*np.cos(np.arange(horizon)*.31)
    def sequence(parameters, reverse=False):
        solutions = [c.model.solve_cost(float(k)) for k in parameters]
        state = c.initial(solutions[0].boundary)
        traces, value = [], 0.0
        for j, sol in enumerate(solutions[1:]):
            st = c.step(state, sol.boundary)
            ob = c.observations(st.after)
            value += feature_seeds[j]@ob.value+event_seeds[j]*st.events
            traces.append((st, ob))
            state = st.after
        value += .2*state.boundary+ap@state.active+aq@state.refractory
        if not reverse:
            return float(value)
        state_bar = dict(boundary=.2, active=ap.copy(), refractory=aq.copy())
        gradient, residual = np.zeros(len(parameters)), 0.0
        for j in range(horizon-1, -1, -1):
            st, ob = traces[j]
            obar = c.observation_pullback(ob, feature_seeds[j])
            for key in state_bar:
                state_bar[key] += obar[key]
            backward = c.pullback(st, **state_bar, events=event_seeds[j])
            gradient[j+1] = backward['target_boundary']*solutions[j+1].db_dcost
            residual = max(residual, backward['adjoint_residual'])
            state_bar = {k: backward[k] for k in state_bar}
        _, wb = c.reset_deposit(solutions[0].boundary)
        gradient[0] = (state_bar['boundary']+state_bar['active']@wb)*solutions[0].db_dcost
        return value, gradient, residual
    parameters = np.r_[initial_cost, costs]
    value, grad, residual = sequence(parameters, True)
    fd = []
    for j in range(len(parameters)):
        direction = np.zeros(len(parameters)); direction[j] = eps
        fd.append((sequence(parameters+direction)-sequence(parameters-direction))/(2*eps))
    assert scaled(grad, np.array(fd)) < 2e-7
    records['temporal_cost_vjp'] = dict(steps=horizon, coordinates=len(parameters), objective=value,
        scaled_error=scaled(grad, np.array(fd)), adjoint_residual=residual,
        analytic=grad.tolist(), central_difference=fd)

    def stationary(law, boundary):
        qband, _ = law.generator(boundary, 0.0)
        deposit, _ = law.reset_deposit(boundary)
        residence = solve_banded((1, 1), -qband[0], deposit)
        mean = float(residence.sum())
        rate = 1/(law.model.delay+law.dt+mean)
        event = law.dt*rate
        state = law.state(boundary, rate*residence+event*deposit, np.full(law.ages, event))
        nxt = law.step(state, boundary)
        return mean, rate, max(np.max(np.abs(nxt.after.active-state.active)),
                               np.max(np.abs(nxt.after.refractory-state.refractory)))
    boundary = -.3
    m = c.model
    gap, length = m.reset-boundary, m.upper-boundary
    mean_exact = (-gap/m.mu+m.diffusion/m.mu**2*(math.exp(m.mu*length/m.diffusion)
                  -math.exp(m.mu*(m.upper-m.reset)/m.diffusion)))
    rate_exact = 1/(m.delay+mean_exact)
    refinement = []
    for n, dt in ((16, .02), (32, .01), (64, .005), (128, .0025)):
        cc = cell(bins=n, dt=dt)
        mean, rate, residual = stationary(cc, boundary)
        refinement.append(dict(bins=n, dt=dt, refractory_bins=cc.ages, discrete_mfpt=mean,
            continuous_mfpt=mean_exact, discrete_rate=rate, continuous_rate=rate_exact,
            absolute_rate_error=abs(rate-rate_exact), stationary_step_residual=float(residual)))
    assert max(r['stationary_step_residual'] for r in refinement) < 2e-12
    assert all(refinement[j+1]['absolute_rate_error'] < refinement[j]['absolute_rate_error'] for j in range(3))
    records['renewal_refinement'] = refinement
    zero_drift = []
    for n in (16, 32, 64):
        cc = cell(model=type(m)(mu=0.0), bins=n)
        for b in (-.3, -.6):
            mean, _, residual = stationary(cc, b)
            dx, gap_zero, length_zero = (m.upper-b)/n, m.reset-b, m.upper-b
            oracle = (length_zero*gap_zero-gap_zero*gap_zero/2)/m.diffusion-dx*dx/(24*m.diffusion)
            zero_drift.append(dict(bins=n, boundary=b, measured_mfpt=mean, polynomial_oracle=oracle,
                                   error=abs(mean-oracle), stationary_residual=float(residual)))
    assert max(r['error'] for r in zero_drift) < 2e-10
    records['zero_drift_polynomial_oracle'] = zero_drift

    state, count, mass_error, minimum = c.initial(boundary), 0., 0., 1.
    for _ in range(2000):
        st = c.step(state, boundary)
        state, count = st.after, count+st.events
        mass_error = max(mass_error, abs(state.active.sum()+state.refractory.sum()-1))
        minimum = min(minimum, state.active.min(), state.refractory.min())
    _, expected_rate, _ = stationary(c, boundary)
    final_rate = c.step(state, boundary).events/c.dt
    assert count > 10 and mass_error < 2e-11 and abs(final_rate-expected_rate) < 2e-5
    records['repeated_renewal'] = dict(steps=2000, physical_time=2000*c.dt,
        cumulative_events=count, final_rate=final_rate, discrete_stationary_rate=expected_rate,
        max_mass_error=mass_error, minimum_mass=float(minimum))

    def moving(dt):
        cc = cell(bins=32, dt=dt)
        state, count = cc.initial(cc.model.solve_cost(.3).boundary), 0.0
        for j in range(round(1/dt)):
            dest = cc.model.solve_cost(.3+.1*math.sin(4*j*dt)).boundary
            st = cc.step(state, dest)
            state, count = st.after, count+st.events
        return np.r_[state.boundary, cc.observations(state).value, state.active.sum(), count]
    reference = moving(.00125)
    moving_records = []
    for dt in (.02, .01, .005, .0025):
        value = moving(dt)
        moving_records.append(dict(dt=dt, refractory_bins=round(m.delay/dt),
            final_observables=value.tolist(), error_to_dt_00125=float(np.linalg.norm(value-reference, 1))))
    assert all(moving_records[j+1]['error_to_dt_00125'] < moving_records[j]['error_to_dt_00125'] for j in range(3))
    records['moving_time_refinement'] = dict(reference=reference.tolist(), rows=moving_records,
        scope="same N=32, same tau, smooth old-time forcing; numerical refinement diagnostic")
    different = cell(relaxation=6.0)
    rejected = []
    for name, attempt in (
            ('foreign_step', lambda: different.pullback(trace)),
            ('foreign_observation', lambda: different.observation_pullback(obs, [1, 0])),
            ('negative_mass', lambda: c.state(s.boundary, -a, q)),
            ('noninteger_delay', lambda: TemporalCell(dt=.03)),
            ('reset_support', lambda: c.reset_deposit(c.model.reset-1e-5)),
            ('nonfinite_target', lambda: c.step(s, float('nan')))):
        try:
            attempt()
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError(f"invalid request accepted: {name}")
    records['rejected_requests'] = rejected
    here = Path(__file__).resolve().parent
    paths = [here/'temporal.py', Path(__file__).resolve(), here.parent/'fixed_upper_cost_20261222'/'fixed_upper.py']
    return dict(status="passed", profile=c.profile, model=vars(m), checks=records,
        source_sha256={str(p.relative_to(here.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        forward_linear_solves=sum(x.forward_solves for x in cells),
        adjoint_linear_solves=sum(x.adjoint_solves for x in cells),
        wall_seconds=time.perf_counter()-wall, process_cpu_seconds=time.process_time()-cpu,
        scope="qualification only; no training, no recurrent coupled-controller experiment")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("qualification output already exists")
    result = run()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: result[k] for k in ('status', 'forward_linear_solves', 'adjoint_linear_solves', 'wall_seconds')}))
