"""Retained quality definitions; consume frozen payloads, never choose policies."""
import numpy as np

from contract import require, read_npz, frozen, sha
from frozen_generator import FEE, BUDGET, ROUTES, SLICES


def load_evaluator(directory, exported):
    path = directory / "evaluator.npz"
    require(sha(path) == frozen()["model_bundle_sha256"]["run/external_evaluator.npz"],
            "Classifier changed")
    value = read_npz(path)
    require(str(value["train_sha256"]) == exported["train_sha256"]
            and value["coef"].shape == (10, 64) and value["intercept"].shape == (10,)
            and np.isfinite(value["coef"]).all() and np.isfinite(value["intercept"]).all()
            and np.array_equal(value["classes"], np.arange(10)), "Classifier identity/shape")
    return value


def leaf_metrics(image, token, target, evaluator):
    n = len(target["id"])
    require(image.ndim == 3 and image.shape[0] == n and image.shape[2] == 64
            and token.shape == image.shape[:2] and np.isfinite(image).all()
            and np.all((image >= 0) & (image <= 1))
            and np.isin(token, np.arange(10)).all(), "Invalid terminal payload")
    clean = target["target"][:, None, :].astype(np.float64)
    weight = 1 + 3 * clean
    mse = ((image - clean) ** 2 * weight).sum(-1) / weight.sum(-1)
    correct = token == target["label"][:, None]
    classification = (image @ evaluator["coef"].T + evaluator["intercept"]).argmax(-1)
    image_ok = classification == target["label"][:, None]
    return dict(G=correct * (1 - mse), text_accuracy=correct, weighted_mse=mse,
                image_classifier_accuracy=image_ok, text_image_consistency=token == classification,
                joint_success=correct & image_ok & (mse <= .08))


def law_metrics(law, target, evaluator):
    leaves = leaf_metrics(law["image"], law["token"], target, evaluator)
    result = {}
    for key in sorted(k for k in law if k.startswith("mass::")):
        name, mass = key[6:], law[key]
        row = {metric: (mass * value).sum(1) for metric, value in leaves.items()}
        row["macs"] = (mass * law["macs::" + name]).sum(1)
        row["utility"] = row["G"] - FEE * row["macs"]
        row.update({"route_probability_" + (route or "STOP"): mass[:, section].sum(1)
                    for route, section in zip(ROUTES, SLICES)})
        result.update({name + "::" + metric: value for metric, value in row.items()})
    return result


def sampled_metrics(output, target, evaluator):
    row = {key: value[:, 0] for key, value in leaf_metrics(
        output["image"][:, None, :], output["token"][:, None], target, evaluator).items()}
    macs, route = output["macs"], output["route"]
    require(macs.shape == (len(target["id"]),) and np.isfinite(macs).all()
            and np.all((macs >= 0) & (macs <= BUDGET)) and np.isin(route, ROUTES).all(),
            "Invalid actual path cost/route")
    row.update(macs=macs, utility=row["G"] - FEE * macs)
    row.update({"route_probability_" + (name or "STOP"): route == name for name in ROUTES})
    return row


def reference_metrics(observed, target, evaluator):
    result = {}
    for name, pixels in (("clean", target["target"]), ("corrupted", observed)):
        predicted = (pixels @ evaluator["coef"].T + evaluator["intercept"]).argmax(-1)
        result["reference::" + name + "_classifier_accuracy"] = predicted == target["label"]
    return result
