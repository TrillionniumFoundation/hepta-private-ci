"""Coordinate finite differences for the complete temporal graph."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time
import numpy as np
from closed_loop import ClosedLoop, State

ROOT = Path(__file__).resolve().parents[3]


def sources():
    names = ["fixed_upper_cost_20261222/fixed_upper.py", "fixed_upper_cost_20261222/coupled.py",
             "fixed_upper_temporal_20261222/temporal.py", "fixed_upper_closed_loop_20261222/closed_loop.py",
             "fixed_upper_closed_loop_20261222/qualify.py"]
    return {"tools/hcsn/"+p: hashlib.sha256((ROOT/"tools/hcsn"/p).read_bytes()).hexdigest() for p in names}


def run():
    identity, started = sources(), time.perf_counter()
    net = ClosedLoop(bins=16, delay_bins=4, input_size=5)
    params = net.default_parameters()
    inputs = 0.6*np.sin(0.4+np.arange(45).reshape(9, 5)*0.37)
    initial = tuple(cell.state(base.boundary,
                              0.75*(1+0.2*np.sin(np.arange(cell.bins)))/
                              (1+0.2*np.sin(np.arange(cell.bins))).sum(),
                              np.full(cell.ages, 0.25/cell.ages))
                    for cell, base in zip(net.cells, net.initial))
    obs_seed = np.cos(0.13+np.arange(9*net.n*2).reshape(9, net.n, 2))/7
    event_seed = np.sin(0.2+np.arange(9*net.n).reshape(9, net.n))/5
    terminal = tuple(State(0.1*np.sin(i+0.5), np.cos(0.3+np.arange(c.bins))/11,
                           np.sin(0.7+np.arange(c.ages))/9) for i, c in enumerate(net.cells))
    counters = dict(forwards=0, scalar_inverse_calls=0, population_linear_solves=0)
    extrema = dict(mass_error=0.0, population_residual=0.0, controller_residual=0.0)

    def objective(p=params, u=inputs, state=initial):
        seq = net.run(u, p, initial=state)
        counters["forwards"] += 1
        for name in ("scalar_inverse_calls", "population_linear_solves"):
            counters[name] += seq.work[name]
        for key, name in [("mass_error", "maximum_mass_error"),
                          ("population_residual", "maximum_population_residual"),
                          ("controller_residual", "maximum_controller_residual")]:
            extrema[key] = max(extrema[key], seq.work[name])
        value = float(np.sum(seq.features*obs_seed)+np.sum(seq.events*event_seed))
        for step, seed in zip(seq.steps[-1], terminal):
            value += (step.after.boundary*seed.boundary+step.after.active@seed.active
                      +step.after.refractory@seed.refractory)
        return value, seq

    value, seq = objective()
    reverse = net.vjp(seq, observations=obs_seed, events=event_seed, terminal=terminal)
    checks = []

    def compare(name, location, actual, positive, negative, h):
        difference = (positive-negative)/(2*h)
        error = abs(actual-difference)/(1+abs(actual)+abs(difference))
        checks.append(dict(group=name, index=list(location), analytic=float(actual),
                           finite_difference=float(difference), step=h, scaled_error=float(error)))
        if error > 2e-7:
            raise AssertionError(f"{name}{location}: gradient discrepancy {error}")

    for name, values in params.items():
        for index in np.ndindex(values.shape):
            h = 1e-5*(1+abs(values[index]))
            plus, minus = dict(params), dict(params)
            plus[name], minus[name] = values.copy(), values.copy()
            plus[name][index] += h
            minus[name][index] -= h
            compare("parameter."+name, index, reverse["parameters"][name][index],
                    objective(p=plus)[0], objective(p=minus)[0], h)
    for index in np.ndindex(inputs.shape):
        h = 1e-5*(1+abs(inputs[index]))
        plus, minus = inputs.copy(), inputs.copy()
        plus[index] += h
        minus[index] -= h
        compare("input", index, reverse["inputs"][index], objective(u=plus)[0], objective(u=minus)[0], h)
    for cell_index, (state, seed) in enumerate(zip(initial, reverse["initial"])):
        for name in ("boundary", "active", "refractory"):
            values, actual = np.asarray(getattr(state, name)), np.asarray(getattr(seed, name))
            for index in np.ndindex(values.shape):
                h = 1e-5*(1+abs(values[index]))
                plus, minus = values.copy(), values.copy()
                plus[index] += h
                minus[index] -= h
                states = []
                for candidate in (plus, minus):
                    fields = dict(boundary=state.boundary, active=state.active, refractory=state.refractory)
                    fields[name] = float(candidate) if name == "boundary" else candidate
                    altered = list(initial)
                    altered[cell_index] = State(**fields)
                    states.append(tuple(altered))
                compare("initial."+name, (cell_index, *index), actual[index],
                        objective(state=states[0])[0], objective(state=states[1])[0], h)
    groups = {name: max(c["scaled_error"] for c in checks if c["group"] == name)
              for name in sorted({c["group"] for c in checks})}
    assert sources() == identity, "source changed during qualification"
    return dict(schema="hepta.hcsn.fixed-H.closed-loop.qualification.v1", passed=True,
                scope="discrete temporal graph with mathematical controller implicit VJP",
                source_sha256=identity, python=platform.python_version(), numpy=np.__version__,
                wall_seconds=time.perf_counter()-started, fixture=dict(cells=net.n, bins=16,
                delay_bins=4, timestep=net.dt, steps=9, parameters=sum(x.size for x in params.values()),
                mass=1.0, input_shape=list(inputs.shape)), objective=value, counts=counters,
                baseline_forward=seq.work, baseline_reverse=reverse["work"], extrema=extrema,
                coordinate_checks=len(checks), maximum_scaled_error=max(c["scaled_error"] for c in checks),
                groups=groups, checks=checks, exclusions=["not a training run",
                "not a continuous-PDE convergence proof", "physical constants and clock/grid parameters are fixed"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: result[k] for k in
                      ("passed", "coordinate_checks", "maximum_scaled_error", "wall_seconds", "counts")}))
