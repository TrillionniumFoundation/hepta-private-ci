"""Synthetic qualification of physical laziness and legal visible-only routes."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np

import controlled_inference as runtime
import controlled_qvi as model
from physics import q
from qualification_support import fixture


@contextmanager
def spy():
    counts = {"initial_calls": 0, "step_calls": 0, "tick_examples": 0,
              "actor_examples": 0, "decoder_examples": 0}
    old_initial, old_step, old_actor, old_decode = q.initial_state, q.step, runtime.actor, runtime.decode
    def initial(p, x, adapter):
        counts["initial_calls"] += 1
        return old_initial(p, x, adapter)
    def step(p, state, x):
        counts["step_calls"] += 1
        counts["tick_examples"] += len(x)
        return old_step(p, state, x)
    def actor(p, feature, x, generation, remaining):
        counts["actor_examples"] += len(x)
        return old_actor(p, feature, x, generation, remaining)
    def decode(p, feature):
        counts["decoder_examples"] += len(feature)
        return old_decode(p, feature)
    q.initial_state, q.step, runtime.actor, runtime.decode = initial, step, actor, decode
    try:
        yield counts
    finally:
        q.initial_state, q.step, runtime.actor, runtime.decode = old_initial, old_step, old_actor, old_decode


def controls_for_routes(tree, routes):
    """Coverage fixture from present visible policies, without target/reward use."""
    draws = np.full((len(routes), 2), .5)
    for i, route in enumerate(routes):
        prefix = ()
        for generation in range(min(len(route)+1, 2)):
            action = route[generation] if generation < len(route) else 0
            probabilities = tree.nodes[prefix].policy[i]
            draws[i, generation] = probabilities[:action].sum()+probabilities[action]/2
            if action:
                prefix += (action,)
    return draws


def reference_routes(tree, mode, draws=None):
    routes = []
    for i in range(len(tree.observed)):
        path = ()
        for generation in range(2):
            node = tree.nodes[path]
            action = (int(np.argmax(node.actor_logits[i])) if mode == "greedy" else
                      min(int(np.searchsorted(np.cumsum(node.policy[i]), draws[i, generation], side="right")), 2))
            if action == 0:
                break
            path += (action,)
        routes.append(path)
    return routes


def compare(tree, result, counts):
    error = {"state": 0., "cumulative": 0., "output": 0., "probability": 0., "image": 0.}
    bitwise = True
    for i, generation in enumerate(result["generations"]):
        route = tuple(result["routes"][i, :generation])
        node = tree.nodes[route]
        comparisons = [("state", result["terminal_state"][i], node.state.flat()[i]),
                       ("cumulative", result["terminal_cumulative"][i], node.cumulative[i]),
                       ("output", result["outputs"][i], node.outputs[i])]
        for key, actual, expected in comparisons:
            error[key] = max(error[key], float(np.max(np.abs(actual-expected))))
            bitwise = bitwise and np.array_equal(actual, expected)
        probabilities = model.log_softmax(node.outputs[i:i+1, :10])[1][0]
        image = tree.observed[i].copy()
        image[model.MISSING] = q.sigmoid(node.outputs[i, 10:])
        error["probability"] = max(error["probability"], float(np.max(np.abs(
            result["token_probabilities"][i]-probabilities))))
        error["image"] = max(error["image"], float(np.max(np.abs(result["continuous_images"][i]-image))))
        if not np.array_equal(result["image_u8"][i], np.rint(image*255).astype(np.uint8)):
            raise AssertionError("lazy quantized image differs from selected physical leaf")
    if max(error.values()) > 2e-13:
        raise AssertionError("lazy selected leaf differs from full-tree reference")
    expected = {"initial_calls": 1, "step_calls": result["qvi_step_calls"],
                "tick_examples": result["qvi_tick_examples"],
                "actor_examples": result["controller_evaluations"],
                "decoder_examples": len(tree.observed)}
    if counts != expected:
        raise AssertionError("spy observed a hidden or uncharged physical/actor call")
    return {"maximum_absolute_errors": error, "state_output_cumulative_bitwise": bool(bitwise),
            "observed_calls": dict(counts), "routes": result["routes"].tolist(),
            "generations": result["generations"].tolist(),
            "charged_work": result["charged_work"].tolist(), "wall_seconds": result["wall_seconds"]}


def qualify(teacher, output):
    p, observed, _, _, mean = fixture(teacher)
    tree = model.forward(p, observed, mean)
    paths = sorted(tree.nodes, key=lambda path: (len(path), path))
    token_draws = np.array([0., .5, np.nextafter(1., 0.)])
    reports, artifacts = [], {}
    def run(name, current_tree, function, expected_routes):
        with spy() as counts:
            result = function()
        actual_routes = [tuple(result["routes"][i, :depth])
                         for i, depth in enumerate(result["generations"])]
        if actual_routes != expected_routes:
            raise AssertionError("lazy decisions differ from declared visible control law")
        check = compare(current_tree, result, counts)
        token_u = token_draws if len(current_tree.observed) == 3 else np.linspace(.1, .9, 7)
        expected_tokens = np.array([min(int(np.searchsorted(np.cumsum(prob), u, side="right")), 9)
                                    for prob, u in zip(result["token_probabilities"], token_u)])
        if not np.array_equal(expected_tokens, result["sampled_tokens"]):
            raise AssertionError("categorical token sampling differs from independent inverse CDF")
        reports.append({"case": name, **check})
        for key in ("outputs", "terminal_state", "routes", "generations", "charged_work",
                    "controller_calls", "token_probabilities", "image_u8", "sampled_tokens"):
            artifacts[name+"__"+key] = result[key]

    for index, route in enumerate(paths):
        draws = controls_for_routes(tree, [route]*len(observed))
        run(f"forced_route_{index}", tree, lambda draws=draws: runtime.infer_controlled(
            p, mean, observed, mode="sampled", token_uniforms=token_draws, policy_uniforms=draws), [route]*3)
        run(f"static_route_{index}", tree, lambda route=route: runtime.infer_static(
            p, mean, observed, route=route, token_uniforms=token_draws), [route]*3)
    rng = np.random.default_rng(202612260)
    independent_draws = rng.random((3, 2))
    run("independent_sampled", tree, lambda: runtime.infer_controlled(
        p, mean, observed, mode="sampled", token_uniforms=token_draws,
        policy_uniforms=independent_draws), reference_routes(tree, "sampled", independent_draws))
    run("greedy_original", tree, lambda: runtime.infer_controlled(
        p, mean, observed, mode="greedy", token_uniforms=token_draws), reference_routes(tree, "greedy"))
    for action in range(3):
        forced = {k: v.copy() for k, v in p.items()}
        forced["actor_w"].fill(0.)
        forced["actor_b"][:] = -5.
        forced["actor_b"][action] = 5.
        reference = model.forward(forced, observed, mean)
        run(f"greedy_dominant_{action}", reference, lambda forced=forced: runtime.infer_controlled(
            forced, mean, observed, mode="greedy", token_uniforms=token_draws),
            [() if action == 0 else (action, action)]*3)
    mixed = observed[np.arange(7) % 3]
    mixed_tree = model.forward(p, mixed, mean)
    mixed_draws = controls_for_routes(mixed_tree, paths)
    run("mixed_cohort", mixed_tree, lambda: runtime.infer_controlled(
        p, mean, mixed, mode="sampled", token_uniforms=np.linspace(.1, .9, 7),
        policy_uniforms=mixed_draws), paths)

    corrupt = observed.copy()
    corrupt[0, np.flatnonzero(model.MISSING)[0]] = .1
    rejections = [
        ("unobserved_pixels", lambda: runtime.infer_controlled(p, mean, corrupt, mode="greedy", token_uniforms=token_draws)),
        ("token_uniform_one", lambda: runtime.infer_static(p, mean, observed, route=(), token_uniforms=np.ones(3))),
        ("token_uniform_nan", lambda: runtime.infer_static(p, mean, observed, route=(), token_uniforms=np.full(3, np.nan))),
        ("policy_shape", lambda: runtime.infer_controlled(p, mean, observed, mode="sampled", token_uniforms=token_draws, policy_uniforms=np.zeros((3, 3)))),
        ("policy_uniform_one", lambda: runtime.infer_controlled(p, mean, observed, mode="sampled", token_uniforms=token_draws, policy_uniforms=np.ones((3, 2)))),
        ("greedy_randomness", lambda: runtime.infer_controlled(p, mean, observed, mode="greedy", token_uniforms=token_draws, policy_uniforms=np.zeros((3, 2)))),
        ("undeclared_mode", lambda: runtime.infer_controlled(p, mean, observed, mode="oracle", token_uniforms=token_draws)),
        ("invalid_route", lambda: runtime.infer_static(p, mean, observed, route=(1, 2, 1), token_uniforms=token_draws))]
    rejected = []
    for name, call in rejections:
        with spy() as counts:
            try:
                call()
            except ValueError as error:
                message = str(error)
            else:
                raise AssertionError("invalid input was accepted: "+name)
        if any(counts.values()):
            raise AssertionError("invalid contract entered the physical executor")
        rejected.append({"case": name, "message": message, "before_physics": True})
    np.savez_compressed(output/"lazy_outputs.npz", **artifacts)
    return {"cases": reports, "rejections": rejected, "benchmark_rows_read": 0,
            "coverage_uniforms_are_performance_samples": False,
            "control_modes_are_distinct_candidates": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    receipt = args.output/"qualification.json"
    if receipt.exists():
        raise ValueError("refuse to replace an original qualification receipt")
    names = ("controlled_inference.py", "verify_controlled_inference.py", "LAZY_PROTOCOL.json",
             "physics.py", "controlled_qvi.py", "qualification_support.py")
    base = Path(__file__).parent
    result = {"schema": "hepta.controlled-qvi.lazy-qualification.v1",
              "source_sha256": {name: hashlib.sha256((base/name).read_bytes()).hexdigest() for name in names},
              "teacher_sha256": hashlib.sha256(args.teacher.read_bytes()).hexdigest(),
              "numpy_version": np.__version__}
    started = time.perf_counter()
    failure = None
    try:
        result.update(qualify(args.teacher, args.output))
        result["status"] = "passed"
    except Exception as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        failure = error
    result["wall_seconds"] = time.perf_counter()-started
    result["artifacts"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(args.output.iterdir()) if p.is_file() and p != receipt}
    receipt.write_text(json.dumps(result, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps({"status": result["status"], "receipt": str(receipt),
                      "wall_seconds": result["wall_seconds"]}))
    if failure is not None:
        raise failure


if __name__ == "__main__":
    main()
