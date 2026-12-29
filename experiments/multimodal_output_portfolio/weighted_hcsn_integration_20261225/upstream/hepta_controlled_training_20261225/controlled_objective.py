"""Exact global CE of seven paths and ten realized token outcomes per path."""
from dataclasses import dataclass
import numpy as np
from controlled_qvi import ETA, PRICE, VISIBLE, MISSING, log_softmax, work, q


@dataclass
class Objective:
    loss: float
    leaves: dict
    weights: dict
    metrics: dict
    labels: np.ndarray
    visible_difference: np.ndarray


def evaluate(tree, labels, targets):
    """Targets enter only after the visible forward graph is constructed."""
    labels = np.asarray(labels)
    targets = np.asarray(targets, dtype=np.float64)
    n = len(tree.observed)
    if (labels.shape != (n,) or labels.dtype.kind not in "iu"
            or np.any(labels < 0) or np.any(labels >= 10)
            or targets.shape != (n, 64) or not np.isfinite(targets).all()
            or np.any(targets < 0) or np.any(targets > 1)):
        raise ValueError("invalid offline target contract")
    labels = labels.astype(np.int64, copy=True)
    visible_difference = tree.observed[:, VISIBLE]-targets[:, VISIBLE]
    visible_error = np.sum(visible_difference**2, axis=1)
    leaves, scores = {}, []
    order = list(tree.nodes)
    for path in order:
        node = tree.nodes[path]
        _, probabilities = log_softmax(node.outputs[:, :10])
        image = q.sigmoid(node.outputs[:, 10:])
        difference = image-targets[:, MISSING]
        mse = (visible_error+np.sum(difference**2, axis=1))/64
        py = probabilities[np.arange(n), labels]
        baseline = .5*(1-mse)-PRICE*work(len(path))
        conditional = (1-py)+np.exp(-ETA*.5)*py
        log_moment = -ETA*baseline+np.log(conditional)
        path_log = node.log_reach+node.log_policy[:, 0]
        scores.append(path_log+log_moment)
        leaves[path] = {"probabilities": probabilities, "image": image,
                        "difference": difference, "mse": mse, "py": py,
                        "conditional": conditional, "log_moment": log_moment,
                        "path_probability": np.exp(path_log)}
    scores = np.stack(scores, axis=1)
    maximum = np.max(scores)
    unnormalized = np.exp(scores-maximum)
    posterior = unnormalized/unnormalized.sum()
    if (not np.isfinite(scores).all() or not np.isfinite(posterior).all()
            or np.any(posterior == 0)):
        raise FloatingPointError("unrepresentable exact tree risk weights")
    log_z = maximum+np.log(unnormalized.sum())-np.log(n)
    row_maximum = scores.max(axis=1)
    conditional_log_z = row_maximum+np.log(np.exp(scores-row_maximum[:, None]).sum(axis=1))
    weights = {path: posterior[:, j] for j, path in enumerate(order)}
    context_mass = sum(leaf["path_probability"] for leaf in leaves.values())
    if (not np.allclose(context_mass, 1., rtol=0, atol=2e-14)
            or any(np.any(leaf["path_probability"] == 0) for leaf in leaves.values())):
        raise FloatingPointError("unrepresentable finite policy path mass")
    metrics = {"root_ce": float(-log_z/ETA),
               "mean_conditional_ce": float(-np.mean(conditional_log_z)/ETA),
               "mean_work": float(np.mean(sum(leaf["path_probability"]*work(len(path))
                                                for path, leaf in leaves.items()))),
               "mean_correct_probability": float(np.mean(sum(leaf["path_probability"]*leaf["py"]
                                                               for leaf in leaves.values()))),
               "mean_image_mse": float(np.mean(sum(leaf["path_probability"]*leaf["mse"]
                                                    for leaf in leaves.values()))),
               "contexts": n, "leaves_per_context": 7, "joint_atoms_per_context": 70,
               "tariff": "abstract units, not measured MAC/FLOPs/latency"}
    return Objective(float(log_z/ETA), leaves, weights, metrics, labels, visible_difference)


def static_bypass_candidates(objective):
    """Seven complete fixed routes; never choose a route from a row's label.

    Counterfactual evaluation only. Actual deployed bypass must skip actor
    calls; the cost below removes exactly those calls, not physical QVI ticks.
    """
    result = []
    for path in sorted(objective.leaves, key=lambda p: (len(p), p)):
        leaf = objective.leaves[path]
        fee_saved = PRICE*(len(path)+1)
        log_moment = leaf["log_moment"]-ETA*fee_saved
        maximum = np.max(log_moment)
        value = -(maximum+np.log(np.mean(np.exp(log_moment-maximum))))/ETA
        result.append({"candidate_id": "static_Emit" if not path else
                       "static_"+"".join("AB"[action-1] for action in path),
                       "route": list(path), "root_ce": float(value),
                       "work": work(len(path), dynamic=False),
                       "image_profile": "continuous differentiable output",
                       "controller_calls": 0, "fee_saved_vs_same_dynamic_route": fee_saved})
    return result
