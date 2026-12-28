"""Independent scalar-node, full-law and gradient checks for the F64 profile."""

import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

import numpy as np


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def scalar_tree(parameters, x, target, label, margin, model):
    """Independent one-state operations; never call the differentiated graph."""
    weights = {key[2:]: value for key, value in parameters.items() if key.startswith("g/")}
    h, tl, il = (value[0] for value in model._draft(weights, x[None, :]))
    p0, image0 = model._softmax(tl), model._sigmoid(il)
    pixel_weight = 1 + 3 * target.astype(np.float64)

    def quality(image, token):
        error = math.fsum(float(w) * float(a - b) ** 2 for w, a, b in zip(pixel_weight, image, target))
        return float(token == label) * (1 - error / math.fsum(pixel_weight))

    def scores(name, context, probabilities, token):
        f = np.concatenate((context, probabilities))
        w, b = parameters["p/" + name + ".weight"][token], parameters["p/" + name + ".bias"][token]
        return np.array([math.fsum(float(a) * float(c) for a, c in zip(f, w[:, k])) + float(b[k])
                         for k in range(w.shape[1])])

    costs = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    result = {route: [] for route in costs}
    for i in range(10):
        ctx = model._context(h, i, image0)
        root = model._softmax(np.r_[0.0, (scores("root", ctx, p0, i) - margin) / 0.05])
        result["STOP"].append((p0[i] * root[0], quality(image0, i), image0, i, i))
        pt = model._softmax(tl + model._refine(weights, "text_refiner", ctx))
        for j in range(10):
            ctx_t = model._context(h, j, image0)
            gate_t = float(model._sigmoid((scores("after_t", ctx_t, pt, j)[0] - margin) / 0.05))
            image_ti = model._sigmoid(il + model._refine(weights, "image_refiner", ctx_t))
            prefix = p0[i] * root[1] * pt[j]
            result["T"].append((prefix * (1 - gate_t), quality(image0, j), image0, i, j))
            result["TI"].append((prefix * gate_t, quality(image_ti, j), image_ti, i, j))
        image_i = model._sigmoid(il + model._refine(weights, "image_refiner", ctx))
        ctx_i = model._context(h, i, image_i)
        gate_i = float(model._sigmoid((scores("after_i", ctx_i, p0, i)[0] - margin) / 0.05))
        result["I"].append((p0[i] * root[2] * (1 - gate_i), quality(image_i, i), image_i, i, i))
        pit = model._softmax(tl + model._refine(weights, "text_refiner", ctx_i))
        for j in range(10):
            result["IT"].append((p0[i] * root[2] * gate_i * pit[j], quality(image_i, j), image_i, i, j))
    totals = {"mass": [], "moment": [], "net": []}
    for route, leaves in result.items():
        for probability, q, _, _, _ in leaves:
            net = q - 5e-6 * costs[route]
            totals["mass"].append(float(probability))
            totals["moment"].append(float(probability) * math.exp(-2 * net))
            totals["net"].append(float(probability) * net)
    return result, {key: math.fsum(values) for key, values in totals.items()}


class ForcedChoices:
    def __init__(self, sequence):
        self.sequence = list(sequence)

    def choice(self, count, p):
        if not self.sequence:
            raise AssertionError("Unexpected extra sampling step")
        value = self.sequence.pop(0)
        assert 0 <= value < count and np.asarray(p).shape == (count,)
        assert np.isfinite(p).all() and (np.asarray(p) >= 0).all() and abs(sum(p) - 1) < 2e-12
        return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--joint-dir", required=True, type=Path)
    parser.add_argument("--input-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    source_hashes = {name: hashlib.sha256((args.joint_dir / name).read_bytes()).hexdigest()
                     for name in ("reverse_array.py", "joint_model.py", "execution.py")}
    sys.path.insert(0, str(args.joint_dir))
    import joint_model as joint
    import execution
    model_path = args.input_root / "source/numpy_model.py"
    model = load_module("pinned_review_numpy_model", model_path)
    assert hashlib.sha256(model_path.read_bytes()).hexdigest() == "fa688d20e359122d236275f44f74b67e4ad4d9846a65c66287c9fcda5ce4c921"
    original = json.loads((args.input_root / "v2_selection/policies.json").read_text())["1103"]["policies"]["100"]
    weights = model.load_weights(args.input_root / "old_bundle/run/training/seed_1103/joint.npz")
    parameters = joint.initial_parameters(weights, original)
    rng = np.random.default_rng(2026122703)
    for key in sorted(parameters):
        if key.startswith("p/"):
            parameters[key] = rng.normal(0.0, 0.005, size=parameters[key].shape)
    with np.load(args.input_root / "old_bundle/data/train.npz", allow_pickle=False) as z:
        x32, target32, label32 = (z[key][:32] for key in ("x", "target", "label"))
        ids = z["id"][:4]
    x, target, label = x32[:4], target32[:4], label32[:4]
    margin, start = original["margin"], time.monotonic()
    graph = joint.forward_graph(joint.parameter_nodes(parameters, False), x, margin)
    graph_law, graph_quality = joint.terminal_law(graph), joint.offline_quality(graph, target, label)
    errors = {key: 0.0 for key in ("law", "quality", "moment", "mass", "actual_probability", "actual_pixels")}
    routes = {"STOP": 5992, "T": 9292, "TI": 14220, "I": 11020, "IT": 14220}
    for row in range(len(x)):
        tree, totals = scalar_tree(parameters, x[row], target[row], label[row], margin, model)
        errors["mass"] = max(errors["mass"], abs(totals["mass"] - 1))
        for route, leaves in tree.items():
            assert len(leaves) == (10 if route in ("STOP", "I") else 100)
            errors["law"] = max(errors["law"], float(np.max(np.abs(
                graph_law[route].value[row].ravel() - np.array([v[0] for v in leaves])))))
            errors["quality"] = max(errors["quality"], float(np.max(np.abs(
                graph_quality[route].value[row].ravel() - np.array([v[1] for v in leaves])))))
            for probability, _, image, i, j in leaves:
                choices = {"STOP": [i, 0], "T": [i, 1, j, 0], "TI": [i, 1, j, 1],
                           "I": [i, 2, 0], "IT": [i, 2, 1, j]}[route]
                rng_path = ForcedChoices(choices)
                actual = execution.rollout(parameters, x[row], margin, rng_path, model)
                assert not rng_path.sequence and actual["route"] == route and actual["token"] == j
                assert actual["macs"] == routes[route] <= 18000
                errors["actual_probability"] = max(errors["actual_probability"], abs(actual["path_probability"] - probability))
                errors["actual_pixels"] = max(errors["actual_pixels"], float(np.max(abs(actual["image"] - image))))
        objective = joint.batch_objective(parameters, x[row:row+1], target[row:row+1], label[row:row+1],
                                          margin, derivatives=False)[0]
        errors["moment"] = max(errors["moment"], abs(objective - totals["moment"]))
    assert max(errors.values()) < 2e-12, errors

    def independent_loss(candidate, objective):
        totals = [scalar_tree(candidate, x[r], target[r], label[r], margin, model)[1] for r in range(len(x))]
        return math.fsum(t["moment"] if objective == "moment" else -t["net"] for t in totals) / len(x)

    derivative_records = []
    rng = np.random.default_rng(2026122704)
    for objective in ("moment", "negative_net"):
        _, gradients, _ = joint.batch_objective(parameters, x, target, label, margin, objective)
        for key in sorted(parameters):
            direction = rng.choice([-1.0, 1.0], size=parameters[key].shape) / np.sqrt(parameters[key].size)
            coordinate = np.unravel_index(np.argmax(abs(gradients[key])), gradients[key].shape)
            coordinate_direction = np.zeros_like(direction)
            coordinate_direction[coordinate] = 1.0
            for kind, delta in (("rademacher", direction), ("largest_gradient_coordinate", coordinate_direction)):
                step = 1e-5
                plus, minus = parameters.copy(), parameters.copy()
                plus[key], minus[key] = parameters[key] + step * delta, parameters[key] - step * delta
                numeric = (independent_loss(plus, objective) - independent_loss(minus, objective)) / (2 * step)
                analytic = float(np.sum(gradients[key] * delta))
                error = abs(numeric - analytic)
                assert error < 3e-7 + 3e-5 * max(abs(numeric), abs(analytic)), (key, objective, kind, numeric, analytic)
                derivative_records.append({"objective": objective, "parameter": key, "kind": kind,
                                           "numeric": numeric, "analytic": analytic, "abs_error": error})
    _, full_grad, _ = joint.batch_objective(parameters, x, target, label, margin)
    _, detached_grad, _ = joint.batch_objective(parameters, x, target, label, margin, detach_law=True)
    difference = math.sqrt(sum(float(np.sum((full_grad[key] - detached_grad[key]) ** 2)) for key in parameters))
    assert difference > 1e-6
    assert all(np.count_nonzero(detached_grad[key]) == 0 for key in parameters if key.startswith("p/"))
    performance_start = time.monotonic()
    performance_loss, _, _ = joint.batch_objective(parameters, x32, target32, label32, margin)
    performance_wall = time.monotonic() - performance_start
    assert source_hashes == {name: hashlib.sha256((args.joint_dir / name).read_bytes()).hexdigest() for name in source_hashes}
    receipt = {"schema": "hepta.f64-joint-independent-review.v1", "passed": True,
               "source_sha256": source_hashes,
               "qualification_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "training_positions": list(range(4)), "training_ids": ids.tolist(), "checkpoint_seed": 1103,
               "data_scope": "Original train first4 for qualification; first32 for one performance call; no evaluation arrays",
               "controller_fixture": "Qualification only: sorted p/ keys replaced by RNG2026122703 normal(0,.005); not training",
               "leaf_count_per_input": 320, "forced_actual_paths": 1280, "maximum_abs_errors": errors,
               "parameter_blocks": len(parameters), "parameter_scalar_count": sum(v.size for v in parameters.values()),
               "directional_derivative_checks": len(derivative_records),
               "derivative_max_abs_error": max(item["abs_error"] for item in derivative_records),
               "derivative_details": derivative_records, "detached_law_gradient_l2_difference": difference,
               "batch32_forward_reverse_seconds": performance_wall, "batch32_moment": performance_loss,
               "wall_seconds": time.monotonic() - start, "numpy_version": np.__version__,
               "python_version": sys.version, "numeric_scope": "Finite tolerance checks; not bitwise equivalence or a global proof"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in receipt.items() if key != "derivative_details"}, indent=2))


if __name__ == "__main__":
    main()
