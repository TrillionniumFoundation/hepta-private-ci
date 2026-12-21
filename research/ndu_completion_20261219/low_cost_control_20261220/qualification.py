"""Training-only algebra checks plus retained validation F32 trace qualification."""
import argparse
import json
from pathlib import Path

import numpy as np

from frozen_generator import FrozenGenerator, terminal_layout, terminal_rewards, FEE, SLICES
from linear_actor import visible_features, value_and_gradient, action_probabilities, terminal_mass, route_macs
from run_train import SEEDS, checkpoint, sources, sha, read_npz, write_json


def algebra(bundle):
    data = read_npz(bundle / "data/train.npz")
    generator = FrozenGenerator(checkpoint(bundle, 1103))
    tree = generator.tree(data["x"][:2])
    layout = terminal_layout(tree)
    rewards = terminal_rewards(tree, data["target"][:2], data["label"][:2])
    w = generator.weights
    def linear(name, x):
        return np.dot(w[name + ".weight"], x) + w[name + ".bias"]
    def mlp(name, x):
        return linear(name + ".2", np.tanh(linear(name + ".0", x)))
    def probability(x):
        z = np.exp(x - max(x))
        return z / sum(z)
    def image(x):
        return 1 / (1 + np.exp(-x))
    image_error = probability_error = 0.
    for case, x in enumerate(data["x"][:2].astype(np.float64)):
        h = np.tanh(mlp("encoder", x))
        tl, il = linear("text_head", h), linear("image_head", h)
        p = probability(tl)
        rows = {route: [] for route in ("", "T", "TI", "I", "IT")}
        for first in range(10):
            context = np.concatenate([h, np.eye(10)[first], image(il)])
            pt = probability(tl + mlp("text_refiner", context))
            improved = il + mlp("image_refiner", context)
            pit = probability(tl + mlp("text_refiner", np.concatenate([h, np.eye(10)[first], image(improved)])))
            rows[""].append((first, image(il), p[first]))
            rows["I"].append((first, image(improved), p[first]))
            for second in range(10):
                ti = il + mlp("image_refiner", np.concatenate([h, np.eye(10)[second], image(il)]))
                rows["T"].append((second, image(il), p[first] * pt[second]))
                rows["TI"].append((second, image(ti), p[first] * pt[second]))
                rows["IT"].append((second, image(improved), p[first] * pit[second]))
        for leaf, (token, pixels, mass) in enumerate(item for values in rows.values() for item in values):
            assert token == layout["token"][case, leaf]
            image_error = max(image_error, float(np.max(np.abs(pixels - layout["image"][case, leaf]))))
            probability_error = max(probability_error, abs(mass - layout["base_mass"][case, leaf]))
    assert image_error < 1e-12 and probability_error < 1e-12
    rng = np.random.default_rng(204120)
    parameters = [rng.normal(0, .12, (96, 3)), rng.normal(0, .1, 3)]
    features = visible_features(tree, "confidence")
    values, gradient = value_and_gradient(tree, rewards, features, parameters)
    flat = np.concatenate([rewards[k].reshape(2, -1) for k in ("g0", "gt", "gti", "gi", "git")], 1)
    mass = terminal_mass(tree, action_probabilities(features, parameters))
    value_error = float(np.max(np.abs(values - (mass * (flat - FEE * route_macs(288))).sum(1))))
    assert value_error < 1e-12
    errors = []
    for group, array in enumerate(parameters):
        for index in np.ndindex(array.shape):
            old = array[index]
            array[index] = old + 1e-6
            upper = value_and_gradient(tree, rewards, features, parameters)[0].mean()
            array[index] = old - 1e-6
            lower = value_and_gradient(tree, rewards, features, parameters)[0].mean()
            array[index] = old
            errors.append(abs((upper - lower) / 2e-6 - gradient[group][index]))
    assert len(errors) == 291 and max(errors) < 1e-8
    blind = terminal_mass(tree, action_probabilities(visible_features(tree, "blind"), parameters))
    mixture = np.zeros(2)
    mixture_error = 0.
    for indices in SLICES:
        route_weight = blind[:, indices].sum(1)
        assert np.max(np.abs(route_weight - route_weight[0])) < 1e-14
        mixture_error = max(mixture_error, float(np.max(np.abs(
            blind[:, indices] - route_weight[:, None] * layout["base_mass"][:, indices]))))
        mixture += route_weight * (layout["base_mass"][:, indices]
                                   * (flat[:, indices] - FEE * route_macs(0)[indices])).sum(1)
    direct = (blind * (flat - FEE * route_macs(288))).sum(1)
    identity_error = float(np.max(np.abs(direct - mixture + FEE * (blind * (route_macs(288) - route_macs(0))).sum(1))))
    assert mixture_error < 1e-14 and identity_error < 1e-12
    return dict(terminal_paths=640, gradient_coordinates=291, gradient_max_abs_error=float(max(errors)),
                image_max_abs_error=image_error, base_probability_max_abs_error=probability_error,
                direct_value_abs_error=value_error, blind_mass_error=mixture_error,
                blind_fee_identity_error=identity_error)


def old_validation(bundle):
    data = read_npz(bundle / "data/validation_inputs.npz")
    positions = {int(sample): i for i, sample in enumerate(data["id"])}
    results = {}
    for seed in SEEDS:
        old = bundle / f"run/exports/validation/{seed}/joint"
        manifest = json.loads((old / "manifest.json").read_text())
        for name in ("traces.jsonl", "sampled_outputs.npz"):
            assert sha(old / name) == manifest["files"][name]["sha256"]
        assert sha(checkpoint(bundle, seed)) == manifest["checkpoint_sha256"]
        assert sha(bundle / "data/validation_inputs.npz") == manifest["inputs_sha256"]
        saved = read_npz(old / "sampled_outputs.npz")
        assert np.array_equal(saved["id"], data["id"])
        generator = FrozenGenerator(checkpoint(bundle, seed))
        tree = generator.tree(data["x"], actor_macs=1536)
        policies = generator.original_probabilities(tree)
        probability_error = image_error = 0.
        uint8_differences, seen = 0, set()
        for line in (old / "traces.jsonl").read_text().splitlines():
            record = json.loads(line)
            mode, trace = record["mode"], record["trace"]
            key = (record["id"], mode)
            assert mode in ("stochastic", "greedy_actor") and key not in seen
            seen.add(key)
            i, first = positions[record["id"]], trace[0]["token"]
            assert 1 <= len(trace) <= 2 and 0 <= first < 10
            route = "".join({0: "", 1: "T", 2: "I"}[step["action"]] for step in trace)
            assert route == saved[mode + "_route"][i]
            for depth, step in enumerate(trace):
                p = (policies[0][i, first] if depth == 0 else policies[1][i, first, step["token"]]
                     if trace[0]["action"] == 1 else policies[2][i, first])
                probability_error = max(probability_error, float(np.max(np.abs(p - step["probabilities"]))))
            pixels = (tree["image_i"][i, first] if route.startswith("I") else
                      tree["image_ti"][i, first, trace[1]["token"]] if route == "TI" else tree["image0"][i, first])
            old_pixels = saved[mode + "_image_uint8"][i]
            image_error = max(image_error, float(np.max(np.abs(pixels - old_pixels / 255.))))
            uint8_differences += int(np.count_nonzero(np.rint(pixels * 255).astype(np.uint8) != old_pixels))
            assert saved[mode + "_macs"][i] == 5792 + 1536 * len(trace) + 3200 * ("T" in route) + 4928 * ("I" in route)
        assert len(seen) == 2 * len(data["id"]) and probability_error < 1e-5 and image_error <= .5 / 255 + 5e-6
        results[str(seed)] = dict(trace_count=len(seen), actor_probability_max_abs_error=probability_error,
            quantized_image_max_abs_error=image_error, uint8_pixel_differences=uint8_differences,
            traces_sha256=sha(old / "traces.jsonl"), samples_sha256=sha(old / "sampled_outputs.npz"))
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    bundle, fixed = Path(args.bundle), sources()
    result = dict(schema="hepta.low-cost.qualification.v1", status="passed", source_sha256=fixed,
        train_sha256=sha(bundle / "data/train.npz"), validation_inputs_sha256=sha(bundle / "data/validation_inputs.npz"),
        checkpoint_sha256={str(s): sha(checkpoint(bundle, s)) for s in SEEDS},
        algebra=algebra(bundle), old_validation=old_validation(bundle), training_updates=0,
        evaluation_targets_read=False, test_read=False, original_float_image_law_available=False)
    assert sources() == fixed
    write_json(args.output, result)
