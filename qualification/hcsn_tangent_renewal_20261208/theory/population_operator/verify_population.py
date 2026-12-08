"""Independent invariants, PDE references, and derivative checks.

This runs mathematical validation, not a downstream machine-learning benchmark.
The moving-boundary manufactured PDE has an explicitly declared smooth bulk
forcing used only for verification; it is not the network's normal source law.
"""
import argparse
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from scipy.sparse import diags
from scipy.sparse.linalg import expm_multiply

from finite_volume import (
    Grid, Parameters, ParameterTangent, State, boundary_from_coordinate,
    coordinate_from_boundary, density_cell_averages, instantaneous_flux,
    mass_weighted_readout, mass_weighted_readout_jvp, physical_cell_centers,
    rollout, rollout_jvp, rollout_vjp, stationary_state, step, step_jvp,
    step_vjp, dot_state, dot_parameters, _generator_action, _solve,
)


def parameter_shift(p, direction, amount):
    return Parameters(p.diffusion+amount*direction.diffusion,
                      p.controller_time+amount*direction.controller_time,
                      p.baseline+amount*direction.baseline,
                      p.weights+amount*direction.weights,
                      p.boundary_weights+amount*direction.boundary_weights)


def state_shift(state, direction, amount):
    return State(state.active+amount*direction.active,
                 state.refractory+amount*direction.refractory,
                 state.coordinate+amount*direction.coordinate)


def state_difference(a, b, denominator):
    return State((a.active-b.active)/denominator,
                 (a.refractory-b.refractory)/denominator,
                 (a.coordinate-b.coordinate)/denominator)


def state_max_error(a, b):
    return max(float(np.max(abs(a.active-b.active))),
               float(np.max(abs(a.refractory-b.refractory))),
               float(np.max(abs(a.coordinate-b.coordinate))))


def smooth_initial(grid, boundaries, active_mass=.65):
    edges = np.linspace(0, 1, grid.cells+1)
    cell_mass = np.cos(np.pi*edges[:-1]/2)-np.cos(np.pi*edges[1:]/2)
    activity = np.repeat((active_mass*cell_mass)[None, :], len(boundaries), axis=0)
    refractory = np.full((len(boundaries), grid.delay_steps),
                         (1-active_mass)/grid.delay_steps)
    return State(activity, refractory, coordinate_from_boundary(boundaries, grid))


def invariant_check():
    grid = Grid(cells=32, delay_steps=37, dt=.01,
                lower_guard=-.5, upper_guard=.3, reset=.6)
    p = Parameters([.2, .7, 1.3], [.7, .9, 1.2], [-.25, -.12, -.08],
                   [[.04, .01, 0], [0, .03, .01], [.005, 0, .02]],
                   [[0, 0, 0], [.1, 0, 0], [-.05, .08, 0]])
    current = smooth_initial(grid, [-.2, 0., .2])
    initial_mass = current.mass()
    extrema = {"maximum_step_mass_error": 0., "maximum_total_mass_error": 0.,
               "minimum_activity_mass": float(current.active.min()),
               "minimum_refractory_mass": float(current.refractory.min()),
               "minimum_reset_gap": 1e10, "minimum_guard_gap": 1e10,
               "minimum_boundary_velocity": 1e10, "maximum_boundary_velocity": -1e10,
               "jacobian_integral_error": 0.}
    for n in range(300):
        forcing = .25*np.sin(.07*n+np.arange(3))
        following, emitted, cache = step(current, p, grid, forcing)
        mass_error = following.mass()-current.mass()
        extrema["maximum_step_mass_error"] = max(
            extrema["maximum_step_mass_error"], float(abs(mass_error).max()))
        extrema["maximum_total_mass_error"] = max(
            extrema["maximum_total_mass_error"], float(abs(following.mass()-initial_mass).max()))
        extrema["minimum_activity_mass"] = min(
            extrema["minimum_activity_mass"], float(following.active.min()))
        extrema["minimum_refractory_mass"] = min(
            extrema["minimum_refractory_mass"], float(following.refractory.min()))
        b, _ = boundary_from_coordinate(following.coordinate, grid)
        extrema["minimum_reset_gap"] = min(extrema["minimum_reset_gap"],
                                            float((grid.reset-b).min()))
        extrema["minimum_guard_gap"] = min(extrema["minimum_guard_gap"],
            float(np.minimum(b-grid.lower_guard, grid.upper_guard-b).min()))
        extrema["minimum_boundary_velocity"] = min(
            extrema["minimum_boundary_velocity"], float(cache.boundary_velocity.min()))
        extrema["maximum_boundary_velocity"] = max(
            extrema["maximum_boundary_velocity"], float(cache.boundary_velocity.max()))
        physical = density_cell_averages(following, grid)
        integral = physical.sum(axis=1)*(grid.upper-b)*grid.h
        extrema["jacobian_integral_error"] = max(
            extrema["jacobian_integral_error"],
            float(abs(integral-following.active.sum(axis=1)).max()))
        current = following
    assert extrema["maximum_total_mass_error"] < 2e-11
    assert min(extrema["minimum_activity_mass"], extrema["minimum_refractory_mass"]) >= 0
    assert extrema["minimum_reset_gap"] > grid.reset-grid.upper_guard
    assert extrema["minimum_boundary_velocity"] < 0 < extrema["maximum_boundary_velocity"]
    return {"units": 3, "steps": 300, "grid": asdict(grid), **extrema,
            "mass_renormalization": False, "negative_mass_clipping": False}


def delay_check():
    grid = Grid(cells=24, delay_steps=7, dt=.02,
                lower_guard=-.2, upper_guard=.4, reset=.6)
    p = Parameters([.5], [1.], [0.], [[0.]])
    current = smooth_initial(grid, [0.], active_mass=1.)
    emitted, released = [], []
    for n in range(30):
        released.append(current.refractory[0, -1])
        current, event, _ = step(current, p, grid)
        emitted.append(event[0])
    emitted = np.array(emitted)
    released = np.array(released)
    expected = np.concatenate([np.zeros(grid.delay_steps),
                               emitted[:-grid.delay_steps]])
    assert np.array_equal(released, expected)
    return {"delay": grid.delay, "time_step": grid.dt,
            "delay_steps": grid.delay_steps, "steps_observed": len(emitted),
            "maximum_shifted_history_error": float(abs(released-expected).max()),
            "refractory_initial_history": "zero",
            "semantics": "Integrated event mass from step n is reinjected in step n+M; within-step timing is first-order."}


def analytic_stationary_cells(grid, boundary, diffusion):
    Z = grid.upper-boundary
    A = grid.upper-grid.reset
    mean = (Z*Z-A*A)/(2*diffusion)
    rate = 1/(grid.delay+mean)
    edges = boundary+Z*np.linspace(0, 1, grid.cells+1)
    stop = np.minimum(edges, grid.reset)-boundary
    primitive = .5*stop*stop + (grid.reset-boundary)*np.maximum(edges-grid.reset, 0)
    return rate/diffusion*np.diff(primitive), mean, rate


def orders(errors):
    return [float(np.log(errors[i-1]/errors[i])/np.log(2))
            for i in range(1, len(errors))]


def stationary_check():
    rows = []
    for cells in [16, 32, 64, 128, 256]:
        grid = Grid(cells=cells, delay_steps=80, dt=.005,
                    lower_guard=-.2, upper_guard=.4, reset=.6)
        p = Parameters([.7], [1.], [0.], [[0.]])
        fixed, info = stationary_state([0.], p, grid)
        reference, mean, rate = analytic_stationary_cells(grid, 0., .7)
        following, _, _ = step(fixed, p, grid)
        rows.append({"cells": cells, "rate": float(info["rate"][0]),
                     "exact_rate": rate,
                     "rate_error": abs(float(info["rate"][0])-rate),
                     "mean_error": abs(float(info["mean_active"][0])-mean),
                     "active_density_L1_error": float(abs(fixed.active[0]-reference).sum()),
                     "fixed_step_state_error": state_max_error(following, fixed),
                     "mass_error": float(abs(fixed.mass()-1).max())})
    rate_orders = orders([r["rate_error"] for r in rows])
    density_orders = orders([r["active_density_L1_error"] for r in rows])
    assert min(rate_orders[-3:]) > 1.8 and min(density_orders[-3:]) > 1.7
    assert max(r["fixed_step_state_error"] for r in rows) < 2e-11
    return {"reference": "Independent exact reflected/absorbed diffusion mean and piecewise-linear density",
            "source_regularization": "Gaussian width=1.5 reference cells, vanishing under refinement",
            "rows": rows, "rate_orders": rate_orders, "density_L1_orders": density_orders}


def sparse_activity_generator(cache):
    rr = cache.rate_right[0]
    rl = cache.rate_left[0]
    diagonal = np.zeros(len(rr)+1)
    diagonal[:-1] -= rr
    diagonal[1:] -= rl
    diagonal[0] -= cache.exit_rate[0]
    return diags([rr, diagonal, rl], [-1, 0, 1], format="csr")


def heat_convergence():
    duration = .2
    diffusion = .4
    exact_decay = np.exp(-diffusion*(np.pi/2)**2*duration)
    space = []
    for cells in [16, 32, 64, 128]:
        grid = Grid(cells=cells, delay_steps=200, dt=.01,
                    lower_guard=-.2, upper_guard=.4, reset=.6)
        p = Parameters([diffusion], [1.], [0.], [[0.]])
        initial = smooth_initial(grid, [0.], active_mass=1.)
        _, _, cache = step(initial, p, grid)
        operator = sparse_activity_generator(cache)
        semidiscrete = expm_multiply(duration*operator, initial.active[0])
        exact = exact_decay*initial.active[0]
        space.append({"cells": cells, "activity_L1_error": float(abs(semidiscrete-exact).sum())})
    temporal = []
    for dt in [.02, .01, .005, .0025]:
        grid = Grid(cells=256, delay_steps=round(2/dt), dt=dt,
                    lower_guard=-.2, upper_guard=.4, reset=.6)
        p = Parameters([diffusion], [1.], [0.], [[0.]])
        initial = smooth_initial(grid, [0.], active_mass=1.)
        _, _, cache = step(initial, p, grid)
        semi = expm_multiply(duration*sparse_activity_generator(cache), initial.active[0])
        final, _, _ = rollout(initial, p, grid, round(duration/dt))
        exact = exact_decay*initial.active[0]
        temporal.append({"dt": dt, "activity_L1_error_to_PDE": float(abs(final.active[0]-exact).sum()),
                         "time_error_to_exact_semidiscrete": float(abs(final.active[0]-semi).sum()),
                         "total_mass_error": float(abs(final.mass()-1).max())})
    spatial_order = orders([r["activity_L1_error"] for r in space])
    temporal_order = orders([r["time_error_to_exact_semidiscrete"] for r in temporal])
    assert min(spatial_order) > 1.95 and min(temporal_order) > .95
    return {"reference": "Exact killed heat eigenmode sin(pi*x/2), before the first deterministic reinjection",
            "duration": duration, "diffusion": diffusion, "spatial": space,
            "spatial_orders": spatial_order, "temporal": temporal,
            "temporal_orders": temporal_order,
            "scope": "Space error isolated using independent sparse exponential; time error uses actual full activity+age forward steps."}


def moving_manufactured_convergence():
    """Use p(y,t)=(L-b(t))^2-(L-y)^2 with known smooth bulk source."""
    rows = []
    duration = .2
    D = .4
    b_initial = .05
    for speed in [-.15, .15]:
        current_rows = []
        for cells in [16, 32, 64, 128]:
            steps = 2*cells
            dt = duration/steps
            grid = Grid(cells=cells, delay_steps=10*steps, dt=dt,
                        lower_guard=-.2, upper_guard=.4, reset=.6)
            p = Parameters([D], [1.], [0.], [[0.]])
            x = np.linspace(0, 1, cells+1)
            profile_integrals = np.diff(x*x-x**3/3)
            Z0 = grid.upper-b_initial
            current = State((Z0**3*profile_integrals)[None, :],
                            np.zeros((1, grid.delay_steps)),
                            coordinate_from_boundary([b_initial], grid))
            original_mass = current.mass()[0]
            injected = 0.
            maximum_balance_error = 0.
            minimum_mass = float(current.active.min())
            for n in range(steps):
                old_b = b_initial+speed*n*dt
                next_b = b_initial+speed*(n+1)*dt
                q_target = coordinate_from_boundary([next_b], grid)[0]
                forcing = np.array([(q_target-current.coordinate[0])/dt+old_b])
                _, _, cache = step(current, p, grid, forcing)
                Zmid = grid.upper-(old_b+next_b)/2
                # Physical PDE source: p_t-D p_yy = -2*speed*Z+2*D.
                physical_source = -2*speed*Zmid+2*D
                supplied = dt*grid.h*Zmid*physical_source
                assert supplied > 0
                active = _solve(cache.lower, cache.diagonal, cache.upper,
                                current.active+supplied)
                event = dt*cache.exit_rate*active[:, 0]
                refractory = np.empty_like(current.refractory)
                refractory[:, 1:] = current.refractory[:, :-1]
                refractory[:, 0] = event
                current = State(active, refractory, cache.new.coordinate)
                injected += cells*supplied
                maximum_balance_error = max(maximum_balance_error,
                    abs(current.mass()[0]-original_mass-injected))
                minimum_mass = min(minimum_mass, float(active.min()))
            Zfinal = grid.upper-(b_initial+speed*duration)
            exact = Zfinal**3*profile_integrals
            error = float(abs(current.active[0]-exact).sum())
            current_rows.append({"cells": cells, "dt": dt, "L1_activity_error": error,
                                 "maximum_mass_source_balance_error": maximum_balance_error,
                                 "minimum_activity_mass": minimum_mass})
        convergence = orders([r["L1_activity_error"] for r in current_rows])
        assert min(convergence[-2:]) > .8
        assert max(r["maximum_mass_source_balance_error"] for r in current_rows) < 2e-10
        rows.append({"boundary_speed": speed, "rows": current_rows, "orders": convergence})
    return {"reference": "Manufactured physical PDE p=(L-b(t))^2-(L-y)^2, b=b_initial+speed*t",
            "bulk_source": "2*D-2*speed*(L-b); included only in this independent verification problem",
            "ALE_jacobian": "r=(L-b)*p and cell masses integrate r dx",
            "rows": rows}


def derivative_check():
    rng = np.random.default_rng(739)
    grid = Grid(cells=32, delay_steps=10, dt=.01,
                lower_guard=-.5, upper_guard=.3, reset=.6)
    p = Parameters([.3, .5], [.7, 1.1], [-.1, .1],
                   [[.1, .03], [-.02, .08]], [[0, 0], [.12, 0]])
    initial = smooth_initial(grid, [-.1, .1])
    tangent = State(rng.normal(size=initial.active.shape)*.001,
                    rng.normal(size=initial.refractory.shape)*.001,
                    rng.normal(size=2)*.1)
    dp = ParameterTangent(rng.normal(size=2)*.1, rng.normal(size=2)*.1,
                          rng.normal(size=2)*.1, rng.normal(size=(2, 2))*.1,
                          rng.normal(size=(2, 2))*.1)
    forcing = rng.normal(size=2)*.01
    forcing_tangent = rng.normal(size=2)*.1
    following, emitted, dfollowing, demitted, cache = step_jvp(
        initial, tangent, p, dp, grid, forcing, forcing_tangent)
    cotangent = State(rng.normal(size=initial.active.shape),
                      rng.normal(size=initial.refractory.shape), rng.normal(size=2))
    event_cotangent = rng.normal(size=2)
    old_bar, p_bar, forcing_bar = step_vjp(cache, p, grid, cotangent, event_cotangent)
    left = dot_state(cotangent, dfollowing)+event_cotangent@demitted
    right = dot_state(old_bar, tangent)+dot_parameters(p_bar, dp)+forcing_bar@forcing_tangent
    epsilons = [1e-3, 1e-4, 1e-5, 1e-6]
    one_step_fd = []
    for eps in epsilons:
        positive, epositive, _ = step(state_shift(initial, tangent, eps),
            parameter_shift(p, dp, eps), grid, forcing+eps*forcing_tangent)
        negative, enegative, _ = step(state_shift(initial, tangent, -eps),
            parameter_shift(p, dp, -eps), grid, forcing-eps*forcing_tangent)
        fd = state_difference(positive, negative, 2*eps)
        one_step_fd.append({"epsilon": eps, "state_max_error": state_max_error(fd, dfollowing),
                           "event_max_error": float(abs((epositive-enegative)/(2*eps)-demitted).max())})
    steps = 35
    inputs = rng.normal(size=(steps, 2))*.02
    dinputs = rng.normal(size=(steps, 2))*.05
    final, events, dfinal, devents = rollout_jvp(initial, tangent, p, dp, grid,
                                              steps, inputs, dinputs)
    baseline, base_events, tape = rollout(initial, p, grid, steps, inputs, True)
    event_bar = rng.normal(size=events.shape)
    first_bar, params_bar, inputs_bar = rollout_vjp(tape, p, grid, cotangent, event_bar)
    forward_pairing = dot_state(cotangent, dfinal)+float(np.sum(event_bar*devents))
    reverse_pairing = (dot_state(first_bar, tangent)+dot_parameters(params_bar, dp)
                       +float(np.sum(inputs_bar*dinputs)))
    eps = 1e-5
    positive, positive_events, _ = rollout(state_shift(initial, tangent, eps),
        parameter_shift(p, dp, eps), grid, steps, inputs+eps*dinputs)
    negative, negative_events, _ = rollout(state_shift(initial, tangent, -eps),
        parameter_shift(p, dp, -eps), grid, steps, inputs-eps*dinputs)
    fd_final = state_difference(positive, negative, 2*eps)
    finite_pairing = (dot_state(cotangent, fd_final)
                     +float(np.sum(event_bar*(positive_events-negative_events)/(2*eps))))
    assert abs(left-right) < 2e-10
    assert min(r["state_max_error"] for r in one_step_fd) < 2e-7
    assert abs(forward_pairing-reverse_pairing) < 2e-9
    assert abs(finite_pairing-reverse_pairing) < 2e-7
    assert state_max_error(final, baseline) == 0 and np.array_equal(events, base_events)
    # External readout chain, including moving point locations.
    y, b, dy = physical_cell_centers(final, grid)
    dy_direction = dy*dfinal.coordinate[:, None]
    values = np.stack([np.ones_like(y), y, y*y], axis=-1)
    dvalues = np.stack([np.zeros_like(y), dy_direction, 2*y*dy_direction], axis=-1)
    dreadout = mass_weighted_readout_jvp(final, dfinal, values, dvalues)
    def read(st):
        yy, _, _ = physical_cell_centers(st, grid)
        return mass_weighted_readout(st, np.stack([np.ones_like(yy), yy, yy*yy], axis=-1))
    fdread = (read(positive)-read(negative))/(2*eps)
    assert np.max(abs(fdread-dreadout)) < 2e-7
    return {"seed": 739, "grid": asdict(grid), "one_step_duality_error": abs(left-right),
            "one_step_finite_differences": one_step_fd, "trajectory_steps": steps,
            "delay_cycles_crossed": steps/grid.delay_steps,
            "trajectory_duality_error": abs(forward_pairing-reverse_pairing),
            "trajectory_objective_fd_error": abs(finite_pairing-reverse_pairing),
            "trajectory_final_state_fd_max_error": state_max_error(fd_final, dfinal),
            "mass_weighted_readout_fd_error": float(abs(fdread-dreadout).max()),
            "parameters_differentiated": ["diffusion", "controller_time", "baseline",
                "flux_weights", "boundary_weights", "initial_density", "initial_age",
                "initial_boundary_coordinate", "forcing_time_series"],
            "not_differentiated": ["integer_grid_sizes", "time_step", "deterministic_delay_bin_count"],
            "implicit_solver_or_backprop_stop_gradient": False}


def boundary_message_check():
    grid = Grid(cells=48, delay_steps=30, dt=.01,
                lower_guard=-.5, upper_guard=.3, reset=.6)
    weights = np.diag([.1, .15])
    message = np.array([[0., 0.], [.2, 0.]])
    p = Parameters([.25, .35], [.5, .7], [-.3, -.15], weights, message)
    initial = smooth_initial(grid, [-.1, .05], active_mass=.7)
    steps = 70
    forced = np.zeros((steps, 2))
    forced[:, 0] = .15*np.sin(2*np.pi*np.arange(steps)*grid.dt/.4)
    final, events, tape = rollout(initial, p, grid, steps, forced, True)
    disconnected = Parameters(p.diffusion, p.controller_time, p.baseline, p.weights)
    other, other_events, _ = rollout(initial, disconnected, grid, steps, forced)
    boundaries, _ = boundary_from_coordinate(final.coordinate, grid)
    absent, _ = boundary_from_coordinate(other.coordinate, grid)
    first = tape[0]
    expected_drive = p.baseline+p.weights@first.flux_old+p.boundary_weights@first.boundary_old+forced[0]-first.boundary_old
    assert np.array_equal(expected_drive, first.drive)
    assert abs(boundaries[1]-absent[1]) > 1e-5
    assert boundaries[0] == absent[0]
    return {"topology": "Two populations, diagonal self-flux W, source-0 to receiver-1 boundary DAG B",
            "steps": steps, "final_boundaries": boundaries.tolist(),
            "final_without_boundary_edge": absent.tolist(),
            "receiver_boundary_difference": float(boundaries[1]-absent[1]),
            "source_boundary_difference": float(boundaries[0]-absent[0]),
            "maximum_mass_error": float(max(abs(c.new.mass()-1).max() for c in tape)),
            "minimum_activity_mass": float(min(c.new.active.min() for c in tape)),
            "minimum_refractory_mass": float(min(c.new.refractory.min() for c in tape)),
            "message_is_complete_markov_state": False,
            "full_state": "Activity density masses, refractory age masses, boundary coordinate"}


def run(output):
    started = time.perf_counter()
    report = {
        "scope": "Validation of a first-order positive conservative numerical approximation; not full nonlinear PDE well-posedness, exact transient resolvent, or downstream learning quality.",
        "invariants": invariant_check(),
        "deterministic_delay": delay_check(),
        "stationary_PDE": stationary_check(),
        "killed_heat_PDE": heat_convergence(),
        "moving_boundary_manufactured_PDE": moving_manufactured_convergence(),
        "derivatives": derivative_check(),
        "boundary_DAG": boundary_message_check(),
    }
    report["verification_wall_seconds"] = time.perf_counter()-started
    root = Path(__file__).resolve().parent
    report["source_sha256"] = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                               for name in ["finite_volume.py", "verify_population.py"]}
    output = Path(output)
    output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"output": output.name,
                      "mass_error": report["invariants"]["maximum_total_mass_error"],
                      "stationary_rate_orders": report["stationary_PDE"]["rate_orders"],
                      "heat_spatial_orders": report["killed_heat_PDE"]["spatial_orders"],
                      "heat_temporal_orders": report["killed_heat_PDE"]["temporal_orders"],
                      "moving_ALE_orders": [r["orders"] for r in report["moving_boundary_manufactured_PDE"]["rows"]],
                      "trajectory_fd_error": report["derivatives"]["trajectory_objective_fd_error"],
                      "wall_seconds": report["verification_wall_seconds"]}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("VALIDATION.json"))
    run(parser.parse_args().output)

