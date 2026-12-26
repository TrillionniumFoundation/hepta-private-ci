"""Independent numerical qualification of the persistent first-passage filter."""
import hashlib
import json
import math
import platform
from pathlib import Path
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.linalg import expm_frechet
from scipy.special import ndtr

from persistent import Grid, Observation, PersistentWrite, bernoulli_rate


def reference_rates(grid, drift):
    """High precision scalar evaluation; does not call production rate code."""
    mp.mp.dps = 90
    h, sigma, mu = map(mp.mpf, map(str, (grid.spacing, grid.sigma, drift)))
    diffusion = sigma*sigma/2
    z = mu*h/diffusion
    def b(t):
        return t/mp.expm1(t) if t else mp.mpf(1)
    return tuple(map(float, (diffusion/h**2*b(-z), diffusion/h**2*b(z),
                            -mp.diff(b, -z)/h, mp.diff(b, z)/h)))


def dense_generator(grid, drift, mark):
    """Explicit independent transition list, including reflected/reset self jumps."""
    up, down, dup, ddown = reference_rates(grid, drift)
    matrices = []
    for u, d in ((up, down), (dup, ddown)):
        q = np.zeros((2*grid.cells, 2*grid.cells))
        for c in range(2):
            for i in range(grid.cells):
                source = c*grid.cells+i
                upper = c*grid.cells+min(i+1, grid.cells-1)
                lower = c*grid.cells+i-1 if i else mark*grid.cells+grid.reset_index
                q[source, source] -= u+d
                q[source, upper] += u
                q[source, lower] += d
        matrices.append(q)
    return matrices


def matrix_reference(model, weights):
    values = np.zeros((model.n, 2*model.grid.cells))
    tangents = np.zeros(values.shape+(model.dim,))
    for sample in range(model.n):
        v = values[sample]
        v[model.match[sample, 0]*model.grid.cells+model.grid.reset_index] = 1
        dv = tangents[sample]
        for j in range(model.steps):
            if model.memory == "restart" and j:
                mass = v.reshape(2, model.grid.cells).sum(axis=1)
                dmass = dv.reshape(2, model.grid.cells, model.dim).sum(axis=1)
                v.fill(0)
                dv.fill(0)
                for c in range(2):
                    v[c*model.grid.cells+model.grid.reset_index] = mass[c]
                    dv[c*model.grid.cells+model.grid.reset_index] = dmass[c]
            mu = model.X[sample, j] @ weights
            q, dq = dense_generator(model.grid, mu, model.match[sample, j+1])
            dt = model.durations[sample, j]
            transition, derivative = expm_frechet(dt*q, dt*dq)
            dv = transition.T @ dv+(v @ derivative)[:, None]*model.X[sample, j]
            v = v @ transition
        values[sample], tangents[sample] = v, dv
    return values.reshape(model.n, 2, model.grid.cells), tangents.reshape(model.n, 2, model.grid.cells, model.dim)


def one_window(grid, drift, duration, *, windows=1, memory="persistent"):
    features = np.ones((1, windows, 1))
    symbols = np.ones((1, windows+1))
    symbols[:, 0] = -1
    return PersistentWrite(Observation(features, duration/windows, symbols, np.ones(1)), grid, memory=memory)


def gillespie(grid, drifts, durations, candidates, *, paths=20000, seed=63451):
    """Direct independent jump simulation on the same declared finite CTMC."""
    rng = np.random.default_rng(seed)
    positions = np.full(paths, grid.reset_index, dtype=np.int64)
    symbols = np.full(paths, -1)
    hits = np.zeros((paths, len(drifts)), dtype=np.int64)
    for j, (mu, horizon, candidate) in enumerate(zip(drifts, durations, candidates)):
        up, down, _, _ = reference_rates(grid, mu)
        current_time = np.zeros(paths)
        active = np.arange(paths)
        while active.size:
            current_time[active] += rng.exponential(1/(up+down), active.size)
            active = active[current_time[active] <= horizon]
            increasing = rng.random(active.size) < up/(up+down)
            a = active[increasing]
            positions[a] = np.minimum(positions[a]+1, grid.cells-1)
            a = active[~increasing]
            crossed = a[positions[a] == 0]
            positions[a] -= 1
            positions[crossed] = grid.reset_index
            symbols[crossed] = candidate
            hits[crossed, j] += 1
    return float(np.mean(symbols == 1)), hits


def run():
    start = time.perf_counter()
    results = {"schema": "hcsn.persistent_passage.checks.v1", "scope": "finite_grid_ctmc_with_poisson_truncation"}
    mp.mp.dps = 90
    points = [-12., -2., -.051, -.05, -.001, -1e-12, 0., 1e-12, .001, .05, .051, 2., 12.]
    rate_error = derivative_error = 0.
    for z in points:
        v, d = bernoulli_rate(z)
        zz = mp.mpf(str(z))
        def b(t):
            return t/mp.expm1(t) if t else mp.mpf(1)
        target, target_d = float(b(zz)), float(mp.diff(b, zz))
        rate_error = max(rate_error, abs(float(v)-target)/max(1, abs(target)))
        derivative_error = max(derivative_error, abs(float(d)-target_d)/max(1, abs(target_d)))
    assert rate_error < 2e-14 and derivative_error < 3e-13
    grid = Grid(.1, 8, .3, .4, .8)
    mu = np.linspace(-.8, .8, 33)
    up, down, dup, ddown = grid.rates(mu)
    drift_identity_error = float(np.max(np.abs((up-down)*grid.spacing-mu)))
    derivative_identity_error = float(np.max(np.abs((dup-ddown)*grid.spacing-1)))
    assert drift_identity_error < 1e-14 and derivative_identity_error < 2e-13
    results["rates"] = {"mp_digits": 90, "points": len(points), "scaled_value_error": rate_error,
                        "scaled_derivative_error": derivative_error, "drift_identity_error": drift_identity_error,
                        "derivative_identity_error": derivative_identity_error}
    rng = np.random.default_rng(58214)
    x = rng.uniform(-.5, .5, (4, 3, 2))
    durations = rng.uniform(.12, .6, (4, 3))
    symbols = np.array([[-1, 1, -1, 1], [1, -1, 1, -1], [-1, -1, 1, -1], [1, 1, -1, 1]])
    labels = np.array([1, 1, -1, -1])
    observation = Observation(x, durations, symbols, labels)
    weights = np.array([.3, -.2])
    dense_rows = []
    for mode in ("persistent", "restart"):
        model = PersistentWrite(observation, grid, memory=mode)
        value, derivative, mass_error = model.state(weights, gradient=True)
        reference, reference_d = matrix_reference(model, weights)
        probability_error = float(np.max(np.abs(value-reference)))
        gradient_error = float(np.max(np.abs(derivative-reference_d)))
        assert probability_error < 2e-13 and gradient_error < 2e-12
        exact = model.objective_gradient(weights)[1]
        h = 1e-4
        fd = np.empty(2)
        for j in range(2):
            direction = np.eye(2)[j]*h
            fd[j] = (-model.objective(weights+2*direction)+8*model.objective(weights+direction)
                     -8*model.objective(weights-direction)+model.objective(weights-2*direction))/(12*h)
        fd_error = float(np.max(np.abs(fd-exact)))
        assert fd_error < 1e-8
        dense_rows.append({"memory": mode, "probability_error": probability_error, "frechet_gradient_error": gradient_error,
                           "five_point_objective_gradient_error": fd_error, "max_mass_error": float(mass_error.max()),
                           "max_exact_arithmetic_poisson_bound": float(model.tail_bound.max())})
    results["independent_dense_frechet"] = dense_rows
    grid_seg = Grid(.05, 60, .5, .5, .8)
    uncut = one_window(grid_seg, 0, 1)
    split = one_window(grid_seg, 0, 1, windows=4)
    restart = one_window(grid_seg, 0, 1, windows=4, memory="restart")
    p0, p1, pr = [float(model.evidence([0])[0]) for model in (uncut, split, restart)]
    g0, g1 = [model.objective_gradient([0])[1][0] for model in (uncut, split)]
    assert abs(p0-p1) < 5e-13 and abs(g0-g1) < 1e-11 and abs(pr-p0) > .05
    results["window_partition"] = {"one_window": p0, "four_persistent_windows": p1,
                                    "four_forced_restart_windows": pr, "gradient_difference": float(abs(g0-g1))}
    sim_grid = Grid(.05, 40, .2, .4, .8)
    drifts, horizons, marks = [-.2, .15, -.1], [.4, .7, .3], [1, -1, 1]
    sim_observation = Observation(np.array(drifts).reshape(1, 3, 1), np.array(horizons),
                                  np.array([[-1]+marks]), np.ones(1))
    predicted = float(PersistentWrite(sim_observation, sim_grid).evidence([1])[0])
    empirical, hits = gillespie(sim_grid, drifts, horizons, marks)
    hoeffding = math.sqrt(math.log(2/1e-6)/(2*len(hits)))
    assert abs(predicted-empirical) <= hoeffding and np.any(hits >= 2)
    results["independent_jump_simulation"] = {"paths": len(hits), "seed": 63451, "predicted": predicted,
        "empirical": empirical, "hoeffding_failure_probability": 1e-6, "absolute_error_bound": hoeffding,
        "paths_with_multiple_resets_in_a_window": int(np.sum(np.any(hits >= 2, axis=1))),
        "largest_reset_count_in_one_window": int(hits.max())}
    convergence = []
    for drift in [-.2, 0., .2]:
        z, u = .5/.5, drift/.5
        brownian = float(ndtr(-z-u)+math.exp(-2*z*u)*ndtr(u-z))
        rows = []
        for spacing in [.1, .05, .025]:
            spatial = Grid(spacing, round(3/spacing), .5, .5, .8)
            probability = float(one_window(spatial, drift, 1).evidence([drift])[0])
            rows.append({"spacing": spacing, "probability": probability, "absolute_error": abs(probability-brownian)})
        assert rows[-1]["absolute_error"] < rows[0]["absolute_error"] and rows[-1]["absolute_error"] < .001
        convergence.append({"drift": drift, "brownian_first_hit_probability": brownian, "grids": rows})
    results["spatial_convergence_to_brownian_first_hit"] = convergence
    upper_rows = []
    for top in [2., 3., 4.]:
        spatial = Grid(.05, round(top/.05), .5, .5, .8)
        upper_rows.append({"upper_node": top, "probability": float(one_window(spatial, .2, 1).evidence([.2])[0])})
    assert abs(upper_rows[-1]["probability"]-upper_rows[-2]["probability"]) < 1e-9
    results["selected_upper_boundary_sensitivity"] = upper_rows
    rejected = []
    factories = {
        "underflow_diffusion": lambda: Grid(.1, 8, .3, 1e-200, 1),
        "overflow_diffusion": lambda: Grid(.1, 8, .3, 1e308, 1),
        "non_grid_reset": lambda: Grid(.1, 8, .31, .4, 1),
        "outside_drift": lambda: uncut.evidence([2]),
        "huge_duration": lambda: one_window(grid_seg, 0, 1e308),
        "nonfinite_weight": lambda: uncut.evidence([float("nan")]),
        "ridge_overflow": lambda: PersistentWrite(Observation(np.zeros((1, 1, 1)), 1,
                       np.array([[-1, 1]]), np.ones(1)), grid_seg).objective([1e200]),
    }
    for name, factory in factories.items():
        try:
            factory()
        except (ValueError, ArithmeticError, OverflowError):
            rejected.append(name)
        else:
            raise AssertionError("missing fail-closed rejection: "+name)
    results["domain_rejections"] = rejected
    results["runtime_seconds"] = time.perf_counter()-start
    results["environment"] = {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                              "platform": platform.platform(), "threads": "caller pins BLAS to one"}
    results["source_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in [Path(__file__), Path(__file__).with_name("persistent.py")]}
    Path(__file__).with_name("CHECKS_LOCAL.json").write_text(json.dumps(results, indent=2, allow_nan=False)+"\n")
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    run()
