"""One continuous actuator policy and five separately trained fixed schedules."""
import hashlib
from pathlib import Path

import numpy as np

import allocation as a


ARMS = ("feedback", "AA", "AB", "BA", "BB", "half")
SHARES = {"AA": (1., 1.), "AB": (1., 0.), "BA": (0., 1.),
          "BB": (0., 0.), "half": (.5, .5)}
MAPPED_SHA = {17: "bf5636ef2b85ee3509c8dfa8956a94005d4a425cd0a5335a843160466efc01cc",
              71: "a02b79681014b75ea7fdbe8a7a52a150a02c994f7e5eb13ab0ce6e1bccef4ce7"}
INPUT_SHA = "da44c1aef01f0c1461c572e634a1a13dc798b0384eefb03e1511e4ff6773a40f"
SOURCE_FILES = ("projected_search.py", "allocation_study.py", "train_allocation.py",
                "verify_projected_search.py", "evaluate_allocation.py", "SEARCH_PROTOCOL.json")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_identity():
    root = Path(__file__).resolve().parent
    identity = {name: sha(root/name) for name in (*SOURCE_FILES, "allocation.py")}
    for directory, names in (("hepta_readout_20261225", ("readout_model.py",)),
                             ("hepta_initial_state_20261225", ("qvi_batch.py", "joint_model.py"))):
        for name in names:
            identity["../"+directory+"/"+name] = sha(root.parent/directory/name)
    return identity


def initialize(seed, mapped_checkpoint):
    if seed not in MAPPED_SHA or sha(mapped_checkpoint) != MAPPED_SHA[seed]:
        raise ValueError("wrong frozen direct-to-boundary mapped checkpoint")
    with np.load(mapped_checkpoint, allow_pickle=False) as archive:
        parameters = {k: archive[k].copy() for k in a.BASE_KEYS}
    a.model.validate_parameters(parameters, a.model.SHAPES, bound=16.)
    rng = np.random.default_rng(202612280+seed)
    parameters["driver_a"] = rng.normal(0., .2, 5)
    parameters["driver_b"] = rng.normal(0., .2, 5)
    parameters["allocation_w"] = rng.normal(0., .3, 15)
    parameters["allocation_b"] = np.zeros(1)
    a.model.validate_parameters(parameters, a.SHAPES, bound=16.)
    return parameters


def trainable_masks(parameters, arm):
    if arm not in ARMS:
        raise ValueError("unknown allocation training arm")
    masks = {k: np.ones(v.shape, dtype=bool) for k, v in parameters.items()}
    masks["body"][68:76] = False
    if arm != "feedback":
        masks["allocation_w"][:] = False
        masks["allocation_b"][:] = False
    return masks


def fixed_forward(parameters, centered, arm):
    """Actual fixed execution: no actor features, logits or decisions computed."""
    if arm not in SHARES:
        raise ValueError("unknown fixed continuous-actuator schedule")
    a.model.validate_parameters(parameters, a.SHAPES, bound=16.)
    centered = np.asarray(centered, dtype=np.float64)
    if (centered.ndim != 2 or centered.shape[1] != 64 or not len(centered)
            or not np.isfinite(centered).all() or np.any(centered[:, a.model.legacy.MISSING] != 0)):
        raise ValueError("invalid masked centered observations")
    raw = centered @ parameters["encoder_w"]+parameters["encoder_b"]
    encoded = np.tanh(raw)
    da, db = [.25*np.tanh(parameters[k]) for k in ("driver_a", "driver_b")]
    initial = a.q.initial_state(parameters["body"], encoded, parameters["adapter"])
    state, nodes = initial, []
    for share in SHARES[arm]:
        trace = a.q.rollout(parameters["body"], encoded+db+share*(da-db), 16, state=state)
        nodes.append({"features": np.zeros((len(encoded), 15)),
                      "share": np.full(len(encoded), share), "trace": trace})
        state = trace.state(16)
    features = 2*(state.boundary-a.q.LOW)/a.q.SPAN-1
    return {"initial": initial, "nodes": nodes, "features": features,
            "outputs": features @ parameters["head_w"]+parameters["head_b"],
            "encoded": encoded, "preencoder": raw, "driver_a": da, "driver_b": db,
            "forced": True, "charged_work": 35, "qvi_tick_examples": 32*len(centered),
            "allocation_calls": 0}


def forward(parameters, centered, arm):
    if arm == "feedback":
        return a.forward(parameters, centered)
    return fixed_forward(parameters, centered, arm)


def evaluate(parameters, centered, labels, targets, arm, *, derivatives=False):
    cache = forward(parameters, centered, arm)
    loss, output_bar, metrics = a.model.legacy.joint_loss(
        cache["outputs"][:, None], labels, targets, np.array([float(cache["charged_work"])]), 4.)
    gradient = input_bar = None
    if derivatives:
        gradient, input_bar = a.gradients(parameters, centered, cache, output_bar[:, 0])
    return loss, gradient, input_bar, cache, metrics


def load_split(path, split):
    allowed = {"model_fit": (0, 512), "validation": (1024, 1280)}
    if split not in allowed or sha(path) != INPUT_SHA:
        raise ValueError("unknown split or changed dataset bytes")
    with np.load(path, allow_pickle=False) as archive:
        order = archive["order"].copy()
        if (order.shape != (1797,) or order.dtype.kind not in "iu"
                or sorted(order.tolist()) != list(range(1797))):
            raise ValueError("invalid fixed permutation")
        start, stop = allowed[split]
        indices = order[start:stop]
        pixels, labels = archive["pixels"], archive["labels"]
        if pixels.shape != (1797, 64) or labels.shape != (1797,):
            raise ValueError("invalid input archive shape")
        fit_pixels = pixels[order[:512]].astype(np.float64)/16
        images = pixels[indices].astype(np.float64)/16
        target_labels = labels[indices].copy()
    if (not np.isfinite(fit_pixels).all() or np.any(fit_pixels < 0) or np.any(fit_pixels > 1)
            or not np.isfinite(images).all() or np.any(images < 0) or np.any(images > 1)
            or target_labels.dtype.kind not in "iu" or np.any(target_labels < 0)
            or np.any(target_labels >= 10)):
        raise ValueError("invalid admitted input data")
    mean = np.where(a.model.legacy.VISIBLE, fit_pixels.mean(0), 0.)
    observed = np.where(a.model.legacy.VISIBLE, images, 0.)
    return {"centered": observed-mean, "observed": observed, "mean": mean,
            "labels": target_labels, "targets": images[:, a.model.legacy.MISSING],
            "full_targets": images, "indices": indices}
