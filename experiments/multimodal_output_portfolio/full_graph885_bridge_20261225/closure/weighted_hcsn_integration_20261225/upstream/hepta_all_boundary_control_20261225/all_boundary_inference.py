"""Visible-only lazy execution for the distinct all8 current-state profile."""
import time
import numpy as np

import all_boundary_core as core
from base_dependencies import model, q, runtime


def infer_controlled(parameters, observed_mean, observed_images, *, mode,
                     token_uniforms, policy_uniforms=None):
    started = time.perf_counter()
    if mode not in ("sampled", "greedy"):
        raise ValueError("unknown all-boundary control mode")
    prepared = core.prepare(parameters, observed_images, observed_mean)
    p, observed, encoded, offsets = (prepared.parameters, prepared.observed,
                                     prepared.encoded, prepared.offsets)
    n = len(observed)
    draws = runtime.uniforms(token_uniforms, (n,), "token uniforms")
    if mode == "sampled":
        controls = runtime.uniforms(policy_uniforms, (n, 2), "policy uniforms")
    elif policy_uniforms is not None:
        raise ValueError("greedy mode does not consume policy uniforms")
    state = q.initial_state(p["body"], encoded, p["adapter"])
    indices = np.arange(n)
    outputs, terminal = np.empty((n, 42)), np.empty((n, 400))
    routes = np.zeros((n, 2), dtype=np.int64)
    generations = np.full(n, -1, dtype=np.int64)
    calls, charged = np.zeros(n, dtype=np.int64), np.ones(n, dtype=np.int64)
    tick_examples, step_calls, expected_events = 0, 0, 0.
    mass_error, records = state.validate(), []
    for generation in range(3):
        if not len(indices):
            break
        features = core.readout(state)
        remaining = core.CAP-charged[indices]
        if np.any(remaining < 3):
            raise AssertionError("no reserve for controller and paired decoder")
        logits, probabilities = runtime.actor(p, features, encoded[indices], generation, remaining)
        if generation == 2:
            choices = np.zeros(len(indices), dtype=np.int64)
        elif mode == "sampled":
            choices = runtime.categorical(probabilities, controls[indices, generation])
        else:
            choices = np.argmax(logits, axis=1)
        calls[indices] += 1
        charged[indices] += 1
        stopping = choices == 0
        emitted = indices[stopping]
        if len(emitted):
            outputs[emitted] = runtime.decode(p, features[stopping])
            terminal[emitted] = state.flat()[stopping]
            generations[emitted] = generation
            charged[emitted] += 2
        records.append({"generation": generation, "sample_indices": indices.copy(),
                        "actions": choices.copy(), "policy": probabilities.copy(),
                        "budget_before_controller": remaining.copy()})
        continuing = ~stopping
        if not np.any(continuing):
            indices = indices[:0]
            break
        if generation == 2:
            raise AssertionError("terminal controller refined")
        indices = indices[continuing]
        if np.any(core.CAP-charged[indices] < core.TICKS+3):
            raise AssertionError("refinement cannot preserve the next Emit reserve")
        routes[indices, generation] = choices[continuing]
        driver = encoded[indices]+offsets[choices[continuing]-1]
        state = q.State(*(a[continuing].copy() for a in state.arrays()))
        for _ in range(core.TICKS):
            tick = q.step(p["body"], state, driver)
            state = tick.state
            tick_examples += len(indices)
            step_calls += 1
            expected_events += float(tick.events.sum())
            mass_error = max(mass_error, state.validate())
        charged[indices] += core.TICKS
    if len(indices) or np.any(generations < 0) or np.any(charged > core.CAP):
        raise AssertionError("unemitted row or all8 budget violation")
    if (not np.array_equal(charged, 3+core.TICKS*generations+calls)
            or not np.array_equal(calls, generations+1)
            or tick_examples != int(core.TICKS*generations.sum())):
        raise AssertionError("all8 physical execution and abstract tariff disagree")
    result = {"profile": core.PROFILE, "mode": mode, "outputs": outputs,
              "terminal_state": terminal, "routes": routes, "generations": generations,
              "charged_work": charged, "controller_calls": calls,
              "controller_evaluations": int(calls.sum()), "qvi_tick_examples": tick_examples,
              "qvi_step_calls": step_calls, "initialization_calls": 1,
              "decoder_examples": n, "decisions": records,
              "expected_first_passage_events": expected_events, "maximum_mass_error": mass_error}
    result.update(runtime.terminal_artifacts(outputs, observed, draws))
    result["wall_seconds"] = time.perf_counter()-started
    return result


def infer_static(parameters, observed_mean, observed_images, *, route, token_uniforms):
    started = time.perf_counter()
    route = tuple(route)
    if (len(route) > 2 or any(not isinstance(a, (int, np.integer))
                            or isinstance(a, (bool, np.bool_)) or a not in (1, 2) for a in route)):
        raise ValueError("static route must be zero to two declared A/B actions")
    prepared = core.prepare(parameters, observed_images, observed_mean)
    p, observed, encoded, offsets = (prepared.parameters, prepared.observed,
                                     prepared.encoded, prepared.offsets)
    n = len(observed)
    draws = runtime.uniforms(token_uniforms, (n,), "token uniforms")
    state = q.initial_state(p["body"], encoded, p["adapter"])
    mass_error, expected_events = state.validate(), 0.
    for action in route:
        driver = encoded+offsets[action-1]
        for _ in range(core.TICKS):
            tick = q.step(p["body"], state, driver)
            state = tick.state
            expected_events += float(tick.events.sum())
            mass_error = max(mass_error, state.validate())
    outputs = runtime.decode(p, core.readout(state))
    routes = np.zeros((n, 2), dtype=np.int64)
    if route:
        routes[:, :len(route)] = route
    result = {"profile": core.PROFILE, "mode": "static", "outputs": outputs,
              "terminal_state": state.flat(), "routes": routes,
              "generations": np.full(n, len(route), dtype=np.int64),
              "charged_work": np.full(n, model.work(len(route), dynamic=False), dtype=np.int64),
              "controller_calls": np.zeros(n, dtype=np.int64), "controller_evaluations": 0,
              "qvi_tick_examples": n*core.TICKS*len(route),
              "qvi_step_calls": core.TICKS*len(route), "initialization_calls": 1,
              "decoder_examples": n, "decisions": [],
              "expected_first_passage_events": expected_events, "maximum_mass_error": mass_error}
    result.update(runtime.terminal_artifacts(outputs, observed, draws))
    result["wall_seconds"] = time.perf_counter()-started
    return result
