"""Visible-only execution of one sampled, greedy or fixed QVI route.

The complete training tree is never constructed here. Caller-supplied random
uniforms must be independent of targets and future outcomes; checking their
range cannot establish that statistical assumption.
"""
import time

import numpy as np

import controlled_qvi as model
from physics import q


def prepare(parameters, observed_images, observed_mean):
    if set(parameters) != set(model.SHAPES):
        raise ValueError("controlled model parameter keys differ")
    p = {k: np.array(v, dtype=np.float64, copy=True) for k, v in parameters.items()}
    if any(v.shape != model.SHAPES[k] or not np.isfinite(v).all() for k, v in p.items()):
        raise ValueError("invalid controlled parameter array")
    observed = np.array(observed_images, dtype=np.float64, copy=True)
    mean = np.asarray(observed_mean, dtype=np.float64)
    if (observed.ndim != 2 or observed.shape[1] != 64 or len(observed) == 0
            or mean.shape != (64,) or not np.isfinite(observed).all()
            or not np.isfinite(mean).all() or np.any(observed < 0)
            or np.any(observed > 1) or np.any(mean < 0) or np.any(mean > 1)
            or np.any(observed[:, model.MISSING] != 0)
            or np.any(mean[model.MISSING] != 0)):
        raise ValueError("only observed masked images may enter inference")
    raw = (observed-mean) @ p["encoder_w"]+p["encoder_b"]
    if not np.isfinite(raw).all():
        raise FloatingPointError("nonfinite encoder computation")
    return p, observed, np.tanh(raw), model.OFFSET*np.tanh(p["driver_raw"])


def uniforms(values, shape, name):
    values = np.array(values, dtype=np.float64, copy=True)
    if (values.shape != shape or not np.isfinite(values).all()
            or np.any(values < 0) or np.any(values >= 1)):
        raise ValueError(name+" must have the declared shape and lie in [0,1)")
    return values


def categorical(probabilities, draws):
    cumulative = np.cumsum(probabilities, axis=1)
    cumulative[:, -1] = 1.
    return np.sum(draws[:, None] >= cumulative, axis=1).astype(np.int64)


def actor(parameters, features, encoded, generation, remaining):
    context = np.column_stack((np.full(len(encoded), generation/2), remaining/model.CAP))
    inputs = np.concatenate((features, encoded, context), axis=1)
    logits = inputs @ parameters["actor_w"]+parameters["actor_b"]
    if not np.isfinite(logits).all():
        raise FloatingPointError("nonfinite actor computation")
    if generation < 2:
        return logits, model.log_softmax(logits)[1]
    probabilities = np.zeros((len(encoded), 3))
    probabilities[:, 0] = 1.
    return logits, probabilities


def decode(parameters, features):
    outputs = features @ parameters["head_w"]+parameters["head_b"]
    if not np.isfinite(outputs).all():
        raise FloatingPointError("nonfinite decoder computation")
    return outputs


def terminal_artifacts(outputs, observed, token_draws):
    probabilities = model.log_softmax(outputs[:, :10])[1]
    images = observed.copy()
    images[:, model.MISSING] = q.sigmoid(outputs[:, 10:])
    return {"token_probabilities": probabilities,
            "sampled_tokens": categorical(probabilities, token_draws),
            "continuous_images": images,
            "image_u8": np.rint(images*255).astype(np.uint8)}


def infer_controlled(parameters, observed_mean, observed_images, *, mode,
                     token_uniforms, policy_uniforms=None):
    """Execute sampled/argmax controls, then sample a token at the emitted leaf.

    The actor reads only readout8, held input5 and depth/budget2. Greedy control
    is a distinct candidate, with no asserted improvement over sampled control.
    The terminal forced Emit still evaluates and charges its controller.
    """
    started = time.perf_counter()
    if mode not in ("sampled", "greedy"):
        raise ValueError("unknown controlled inference mode")
    p, observed, encoded, offsets = prepare(parameters, observed_images, observed_mean)
    n = len(observed)
    token_draws = uniforms(token_uniforms, (n,), "token uniforms")
    if mode == "sampled":
        controls = uniforms(policy_uniforms, (n, 2), "policy uniforms")
    elif policy_uniforms is not None:
        raise ValueError("greedy inference does not consume policy uniforms")
    state = q.initial_state(p["body"], encoded, p["adapter"])
    indices, total = np.arange(n), np.zeros((n, 4))
    outputs, terminal_state = np.empty((n, 42)), np.empty((n, 400))
    terminal_total, routes = np.empty((n, 4)), np.zeros((n, 2), dtype=np.int64)
    generations = np.full(n, -1, dtype=np.int64)
    calls, charged = np.zeros(n, dtype=np.int64), np.ones(n, dtype=np.int64)
    tick_examples, step_calls, expected_events = 0, 0, 0.
    maximum_mass_error, records = state.validate(), []
    for generation in range(3):
        if not len(indices):
            break
        features = model.readout(state, total, generation)
        remaining = model.CAP-charged[indices]
        if np.any(remaining < 3):
            raise AssertionError("controller has no reserved paired decoder budget")
        logits, probabilities = actor(p, features, encoded[indices], generation, remaining)
        if generation == 2:
            choices = np.zeros(len(indices), dtype=np.int64)
        elif mode == "sampled":
            choices = categorical(probabilities, controls[indices, generation])
        else:
            choices = np.argmax(logits, axis=1)
        calls[indices] += 1
        charged[indices] += 1
        stopping = choices == 0
        emitted = indices[stopping]
        if len(emitted):
            outputs[emitted] = decode(p, features[stopping])
            terminal_state[emitted] = state.flat()[stopping]
            terminal_total[emitted] = total[stopping]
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
            raise AssertionError("terminal controller attempted a refinement")
        indices = indices[continuing]
        if np.any(model.CAP-charged[indices] < model.TICKS+3):
            raise AssertionError("refinement leaves no future controller and decoder reserve")
        routes[indices, generation] = choices[continuing]
        driver = encoded[indices]+offsets[choices[continuing]-1]
        state = q.State(*(a[continuing].copy() for a in state.arrays()))
        total = total[continuing].copy()
        for _ in range(model.TICKS):
            tick = q.step(p["body"], state, driver)
            state = tick.state
            total += 2*(state.boundary[:, 4:]-q.LOW)/q.SPAN-1
            tick_examples += len(indices)
            step_calls += 1
            expected_events += float(tick.events.sum())
            maximum_mass_error = max(maximum_mass_error, state.validate())
        charged[indices] += model.TICKS
    if len(indices) or np.any(generations < 0) or np.any(charged > model.CAP):
        raise AssertionError("unemitted row or budget violation")
    if (not np.array_equal(charged, 3+model.TICKS*generations+calls)
            or not np.array_equal(calls, generations+1)
            or tick_examples != int(model.TICKS*generations.sum())):
        raise AssertionError("physical execution and integer tariff disagree")
    result = {"mode": mode, "outputs": outputs, "terminal_state": terminal_state,
              "terminal_cumulative": terminal_total, "routes": routes,
              "generations": generations, "charged_work": charged,
              "controller_calls": calls, "controller_evaluations": int(calls.sum()),
              "qvi_tick_examples": tick_examples, "qvi_step_calls": step_calls,
              "initialization_calls": 1, "decoder_examples": n, "decisions": records,
              "expected_first_passage_events": expected_events,
              "maximum_mass_error": maximum_mass_error}
    result.update(terminal_artifacts(outputs, observed, token_draws))
    result["wall_seconds"] = time.perf_counter()-started
    return result


def infer_static(parameters, observed_mean, observed_images, *, route, token_uniforms):
    """A globally fixed route. No actor evaluation or actor fee occurs."""
    started = time.perf_counter()
    route = tuple(route)
    if (len(route) > 2 or any(not isinstance(a, (int, np.integer))
                            or isinstance(a, (bool, np.bool_)) or a not in (1, 2)
                            for a in route)):
        raise ValueError("static route must contain zero to two declared A/B actions")
    p, observed, encoded, offsets = prepare(parameters, observed_images, observed_mean)
    n = len(observed)
    token_draws = uniforms(token_uniforms, (n,), "token uniforms")
    state = q.initial_state(p["body"], encoded, p["adapter"])
    total, expected_events = np.zeros((n, 4)), 0.
    maximum_mass_error = state.validate()
    for action in route:
        driver = encoded+offsets[action-1]
        for _ in range(model.TICKS):
            tick = q.step(p["body"], state, driver)
            state = tick.state
            total += 2*(state.boundary[:, 4:]-q.LOW)/q.SPAN-1
            expected_events += float(tick.events.sum())
            maximum_mass_error = max(maximum_mass_error, state.validate())
    outputs = decode(p, model.readout(state, total, len(route)))
    routes = np.zeros((n, 2), dtype=np.int64)
    if route:
        routes[:, :len(route)] = route
    result = {"mode": "static", "outputs": outputs, "terminal_state": state.flat(),
              "terminal_cumulative": total, "routes": routes,
              "generations": np.full(n, len(route), dtype=np.int64),
              "charged_work": np.full(n, model.work(len(route), dynamic=False), dtype=np.int64),
              "controller_calls": np.zeros(n, dtype=np.int64), "controller_evaluations": 0,
              "qvi_tick_examples": n*model.TICKS*len(route),
              "qvi_step_calls": model.TICKS*len(route), "initialization_calls": 1,
              "decoder_examples": n, "decisions": [],
              "expected_first_passage_events": expected_events,
              "maximum_mass_error": maximum_mass_error}
    result.update(terminal_artifacts(outputs, observed, token_draws))
    result["wall_seconds"] = time.perf_counter()-started
    return result
