"""Reconstruct saved finite laws, then accumulate each route and token separately."""
import numpy as np

from audit_common import COSTS, METRICS, STATE, need


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def close(a, b, name, tolerance=2e-12):
    a, b = np.asarray(a), np.asarray(b)
    need(a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all(), name + " shape/finite")
    error = float(np.max(np.abs(a - b), initial=0))
    STATE["maximum_errors"][name] = max(STATE["maximum_errors"].get(name, 0.0), error)
    need(error <= tolerance, f"{name} error {error} > {tolerance}")


def weighted_error(image, target):
    # Sum the 64 coordinates explicitly, unlike the scorer's broadcasted reduction.
    numerator, denominator = np.zeros(len(target)), np.zeros(len(target))
    for pixel in range(64):
        weight = 1.0 + 3.0 * target[:, pixel]
        numerator += weight * (image[:, pixel] - target[:, pixel]) ** 2
        denominator += weight
    return numerator / denominator


def new_values(n):
    return dict(**{name: np.zeros(n, dtype=np.float64) for name in METRICS},
                route_probability=np.zeros((n, 5), dtype=np.float64))


def compare_values(actual, saved):
    need(set(actual) == set(saved) == set(METRICS) | {"route_probability"}, "Metric fields")
    for name in actual:
        need(saved[name].dtype == np.float64, "Saved metric must be F64")
        close(actual[name], saved[name], name, 2e-8 if name == "macs" else 2e-12)


def check_law(packed, target, labels, ids, static):
    n = len(ids)
    expected = {"id", "image0", "p0", "pt", "route_macs"}
    expected |= {"mass_fixed"} if static else {"mass_stochastic", "mass_greedy", "image_i", "image_ti", "pit", "a0", "at", "ai"}
    need(set(packed) == expected and packed["id"].dtype == np.int64 and np.array_equal(packed["id"], ids), "Law inventory/IDs")
    shapes = {"image0": (n, 64), "p0": (n, 10), "pt": (n, 10, 10)}
    if not static:
        shapes.update(image_i=(n, 10, 64), image_ti=(n, 10, 64), pit=(n, 10, 10),
                      a0=(n, 10, 3), at=(n, 10, 10, 3), ai=(n, 10, 3))
    for name, shape in shapes.items():
        value = packed[name]
        need(value.dtype == np.float64 and value.shape == shape and np.isfinite(value).all()
             and ((value >= 0) & (value <= 1)).all(), "Law F64 shape/range " + name)
        if name in ("p0", "pt", "pit", "a0", "at", "ai"):
            close(value.sum(-1), np.ones(shape[:-1]), "conditional_mass", 2e-13)
    if not static:
        need((packed["at"][..., 1] == 0).all() and (packed["ai"][..., 2] == 0).all(), "Used-action mask")
    costs = np.full(100, 8992, dtype=np.int64) if static else np.repeat(COSTS, (10, 100, 100, 10, 100))
    need(packed["route_macs"].dtype == np.int64 and np.array_equal(packed["route_macs"], costs), "Route cost inventory")
    error0 = weighted_error(packed["image0"], target)
    error_i = [] if static else [weighted_error(packed["image_i"][:, i], target) for i in range(10)]
    error_ti = [] if static else [weighted_error(packed["image_ti"][:, j], target) for j in range(10)]
    output = {}
    for mode in (("fixed",) if static else ("stochastic", "greedy")):
        law = packed["mass_" + mode]
        need(law.dtype == np.float64 and law.shape == (n, len(costs)) and np.isfinite(law).all()
             and (law >= 0).all(), "Saved leaf law")
        close(law.sum(-1), np.ones(n), "terminal_mass", 2e-13)
        actor = {} if static else {name: packed[name] for name in ("a0", "at", "ai")}
        if mode == "greedy":
            actor = {name: np.eye(3)[np.argmax(value, axis=-1)] for name, value in actor.items()}
        value, reconstructed = new_values(n), np.zeros_like(law)

        def add(column, route, token, error, probability):
            reconstructed[:, column] = probability
            correct = (labels == token).astype(np.float64)
            value["quality"][:] += probability * (correct * (1.0 - error))
            value["text_accuracy"][:] += probability * correct
            value["foreground_mse"][:] += probability * error
            value["route_probability"][:, route] += probability
            value["macs"][:] += probability * costs[column]

        for i in range(10):
            p0 = packed["p0"][:, i]
            if not static:
                add(i, 0, i, error0, p0 * actor["a0"][:, i, 0])
                add(210 + i, 3, i, error_i[i], p0 * actor["a0"][:, i, 2] * actor["ai"][:, i, 0])
            for j in range(10):
                text = p0 * packed["pt"][:, i, j]
                if static:
                    add(10 * i + j, 1, j, error0, text)
                else:
                    branch = text * actor["a0"][:, i, 1]
                    add(10 + 10 * i + j, 1, j, error0, branch * actor["at"][:, i, j, 0])
                    add(110 + 10 * i + j, 2, j, error_ti[j], branch * actor["at"][:, i, j, 2])
                    add(220 + 10 * i + j, 4, j, error_i[i],
                        p0 * actor["a0"][:, i, 2] * packed["pit"][:, i, j] * actor["ai"][:, i, 1])
        close(reconstructed, law, "leaf_factorization", 2e-13)
        if static:
            value["macs"][:] = 8992.0
        value["utility"] = value["quality"] - 5e-6 * value["macs"]
        output[mode] = value
    return output


def actual_values(samples, target, labels, ids, static):
    need(set(samples) == {"id", "token", "image", "macs", "route"}, "Sample fields")
    for key in ("id", "token", "macs", "route"):
        need(samples[key].shape == ids.shape and samples[key].dtype == np.int64, "Sample integer layout")
    need(np.array_equal(samples["id"], ids) and ((samples["token"] >= 0) & (samples["token"] < 10)).all()
         and ((samples["route"] >= 0) & (samples["route"] < 5)).all(), "Sample identity/domain")
    image = samples["image"]
    need(image.dtype == np.float64 and image.shape == (len(ids), 64) and np.isfinite(image).all()
         and ((image >= 0) & (image <= 1)).all(), "Sample image")
    costs = np.full(len(ids), 8992) if static else np.asarray(COSTS)[samples["route"]]
    need(np.array_equal(samples["macs"], costs) and (not static or (samples["route"] == 1).all()), "Sample cost ledger")
    value = new_values(len(ids))
    value["foreground_mse"] = weighted_error(image, target)
    value["text_accuracy"] = (samples["token"] == labels).astype(np.float64)
    value["quality"] = value["text_accuracy"] * (1.0 - value["foreground_mse"])
    value["macs"] = samples["macs"].astype(np.float64)
    value["utility"] = value["quality"] - 5e-6 * value["macs"]
    for row, route in enumerate(samples["route"]):
        value["route_probability"][row, route] = 1.0
    return value
