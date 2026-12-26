"""All8 lazy branch, ledger and error-before-physical-work qualification."""
from contextlib import contextmanager
import numpy as np

import all_boundary_core as core
import all_boundary_inference as inference
import all_boundary_static as static
from all_boundary_validation import sampled_execution_check
from base_dependencies import q, runtime


@contextmanager
def work_spy():
    counts = {"initial": 0, "step_calls": 0, "tick_examples": 0, "actor_examples": 0, "decoder_examples": 0}
    original = q.initial_state, q.step, runtime.actor, runtime.decode
    def initial(*args, **kwargs):
        counts["initial"] += 1
        return original[0](*args, **kwargs)
    def step(body, state, driver):
        counts["step_calls"] += 1
        counts["tick_examples"] += len(driver)
        return original[1](body, state, driver)
    def actor(parameters, features, encoded, generation, remaining):
        counts["actor_examples"] += len(encoded)
        return original[2](parameters, features, encoded, generation, remaining)
    def decoder(parameters, features):
        counts["decoder_examples"] += len(features)
        return original[3](parameters, features)
    q.initial_state, q.step, runtime.actor, runtime.decode = initial, step, actor, decoder
    try:
        yield counts
    finally:
        q.initial_state, q.step, runtime.actor, runtime.decode = original


def forced_uniforms(tree, paths):
    draws = np.zeros((len(paths), 2))
    for i, path in enumerate(paths):
        prefix = ()
        for generation in range(2):
            action = path[generation] if generation < len(path) else 0
            p = tree.nodes[prefix].policy[i]
            draws[i, generation] = p[:action].sum()+p[action]/2
            if action == 0:
                break
            prefix += (action,)
    return draws


def check_case(tree, result, counts, name, output):
    parity = sampled_execution_check(tree, result)
    n = len(tree.observed)
    expected = {"initial": 1, "step_calls": result["qvi_step_calls"],
                "tick_examples": result["qvi_tick_examples"],
                "actor_examples": result["controller_evaluations"], "decoder_examples": n}
    if counts != expected:
        raise AssertionError("actual all8 calls differ from reported work: "+name)
    g = result["generations"]
    dynamic = result["mode"] != "static"
    work = 3+16*g+(g+1 if dynamic else 0)
    if (not np.array_equal(result["charged_work"], work) or np.max(work) > core.CAP
            or result["qvi_tick_examples"] != int(16*g.sum())):
        raise AssertionError("all8 tariff and selected route disagree")
    np.savez_compressed(output/(name+".npz"), outputs=result["outputs"], terminal_state=result["terminal_state"],
                        routes=result["routes"], generations=g, charged_work=result["charged_work"],
                        controller_calls=result["controller_calls"], image_u8=result["image_u8"],
                        sampled_tokens=result["sampled_tokens"], token_probabilities=result["token_probabilities"])
    return {"name": name, "counts": counts, "work": work.tolist(), "parity": parity}


def execute_cases(parameters, observed, mean, output):
    tree, n = core.forward(parameters, observed, mean), len(observed)
    token = np.linspace(.11, .79, n)
    cases = []
    for name, path in static.ROUTES.items():
        controls = forced_uniforms(tree, [path]*n)
        with work_spy() as counts:
            result = inference.infer_controlled(parameters, mean, observed, mode="sampled",
                                                token_uniforms=token, policy_uniforms=controls)
        cases.append(check_case(tree, result, counts, "sampled_"+name, output))
        if any(tuple(result["routes"][i, :len(path)]) != path or result["generations"][i] != len(path) for i in range(n)):
            raise AssertionError("forced sampled route differed")
        with work_spy() as counts:
            result = inference.infer_static(parameters, mean, observed, route=path, token_uniforms=token)
        cases.append(check_case(tree, result, counts, "bypass_"+name, output))
    paths = list(static.ROUTES.values())
    mixed_observed = observed[np.arange(7) % n]
    mixed_tree = core.forward(parameters, mixed_observed, mean)
    with work_spy() as counts:
        result = inference.infer_controlled(parameters, mean, mixed_observed, mode="sampled",
                                            token_uniforms=np.linspace(.1, .7, 7),
                                            policy_uniforms=forced_uniforms(mixed_tree, paths))
    cases.append(check_case(mixed_tree, result, counts, "mixed_all_seven_paths", output))
    if result["qvi_tick_examples"] != 160 or result["controller_evaluations"] != 17:
        raise AssertionError("mixed cohort did not prune physical work")
    for action in range(3):
        p = {k: v.copy() for k, v in parameters.items()}
        p["actor_w"].fill(0.)
        p["actor_b"].fill(-10.)
        p["actor_b"][action] = 10.
        forced_tree = core.forward(p, observed, mean)
        with work_spy() as counts:
            result = inference.infer_controlled(p, mean, observed, mode="greedy", token_uniforms=token)
        cases.append(check_case(forced_tree, result, counts, f"greedy_force_{action}", output))
    for mode in ("greedy", "sampled"):
        kwargs = {} if mode == "greedy" else {"policy_uniforms": np.random.default_rng(202612276).random((n, 2))}
        with work_spy() as counts:
            result = inference.infer_controlled(parameters, mean, observed, mode=mode, token_uniforms=token, **kwargs)
        cases.append(check_case(tree, result, counts, "natural_"+mode, output))
    bad_observed = observed.copy()
    bad_observed[0, np.flatnonzero(core.MISSING)[0]] = .1
    dynamic = dict(mode="sampled", token_uniforms=token, policy_uniforms=np.zeros((n, 2)))
    invalid = [
        ("mode", lambda: inference.infer_controlled(parameters, mean, observed, **{**dynamic, "mode": "oracle"})),
        ("nan_policy", lambda: inference.infer_controlled(parameters, mean, observed, **{**dynamic, "policy_uniforms": np.full((n, 2), np.nan)})),
        ("policy_shape", lambda: inference.infer_controlled(parameters, mean, observed, **{**dynamic, "policy_uniforms": np.zeros(n)})),
        ("token_range", lambda: inference.infer_controlled(parameters, mean, observed, **{**dynamic, "token_uniforms": np.ones(n)})),
        ("unused_greedy_rng", lambda: inference.infer_controlled(parameters, mean, observed, **{**dynamic, "mode": "greedy"})),
        ("hidden_pixel", lambda: inference.infer_controlled(parameters, mean, bad_observed, **dynamic)),
        ("boolean_route", lambda: inference.infer_static(parameters, mean, observed, route=(True,), token_uniforms=token)),
        ("over_depth", lambda: inference.infer_static(parameters, mean, observed, route=(1, 1, 1), token_uniforms=token))]
    rejections = []
    for name, call in invalid:
        with work_spy() as counts:
            try:
                call()
            except ValueError as error:
                message = str(error)
            else:
                raise AssertionError("invalid all8 request accepted: "+name)
        if any(counts.values()):
            raise AssertionError("invalid request performed initial/physical/actor/decoder work")
        rejections.append({"name": name, "message": message, "counts": counts})
    if len(cases) != 20 or len(rejections) != 8:
        raise AssertionError("incomplete lazy qualification matrix")
    return {"cases": cases, "rejections": rejections,
            "error_scope": "before initial_state, step, actor, decoder; prepare may have computed pure encoder"}
