"""NumPy replay of the frozen joint-digits generator and selected-path inference.

``build_tree`` enumerates the original 320 terminal leaves for offline fitting
and evaluation. ``rollout`` executes only selected refiners and never reads a
target. The target-dependent ``quality`` function is a separate scoring step.
Costs count registered linear-layer MACs, not activations, sampling or I/O.
"""

from pathlib import Path

import numpy as np

BASE_MACS = 5792
TEXT_MACS = 3200
IMAGE_MACS = 4928
BUDGET = 18000
FEE_PER_MAC = 0.05 / 10000.0
ROUTES = ("", "T", "TI", "I", "IT")

_LAYER_SHAPES = {
    "encoder.0": (32, 128), "encoder.2": (16, 32),
    "text_head": (10, 16), "image_head": (64, 16),
    "text_refiner.0": (32, 90), "text_refiner.2": (10, 32),
    "image_refiner.0": (32, 90), "image_refiner.2": (64, 32),
    "actor.0": (16, 93), "actor.2": (3, 16),
}
_ONE_HOT = np.eye(10, dtype=np.float32)


def load_weights(path):
    """Read and validate the original float32 state dictionary without pickle."""
    with np.load(Path(path), allow_pickle=False) as archive:
        weights = {key: archive[key].copy() for key in archive.files}
    expected = {}
    for name, shape in _LAYER_SHAPES.items():
        expected[name + ".weight"] = shape
        expected[name + ".bias"] = (shape[0],)
    if set(weights) != set(expected):
        raise ValueError("Checkpoint keys differ from the original joint-digits model")
    for key, shape in expected.items():
        value = weights[key]
        if value.shape != shape or value.dtype != np.float32 or not np.isfinite(value).all():
            raise ValueError(f"Invalid checkpoint array: {key}")
    return weights


def _linear(weights, name, value):
    return value @ weights[name + ".weight"].T + weights[name + ".bias"]


def _refine(weights, name, value):
    return _linear(weights, name + ".2", np.tanh(_linear(weights, name + ".0", value)))


def _sigmoid(value):
    exp = np.exp(-np.abs(value))
    return np.where(value >= 0, 1.0 / (1.0 + exp), exp / (1.0 + exp))


def _softmax(value):
    exp = np.exp(value - np.max(value, axis=-1, keepdims=True))
    return exp / exp.sum(axis=-1, keepdims=True)


def _draft(weights, x):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim != 2 or x.shape[1] != 128 or not len(x) or not np.isfinite(x).all():
        raise ValueError("Observed inputs must be a nonempty finite [N,128] array")
    h = np.tanh(_linear(weights, "encoder.0", x))
    h = np.tanh(_linear(weights, "encoder.2", h))
    return h, _linear(weights, "text_head", h), _linear(weights, "image_head", h)


def _context(h, token, image):
    return np.concatenate((h, _ONE_HOT[token], image), axis=-1)


def build_tree(weights, x, width=100):
    """Return target-blind states and transitions for STOP/T/TI/I/IT.

    The first token axis indexes the draft token, and the second indexes the
    token sampled by the T refiner. Width 90 is h + one-hot token + current
    image; width 100 also includes the current text distribution. This is a
    feature ablation, not a claim that width 90 is non-Markov in this model.
    """
    if width not in (90, 100):
        raise ValueError("Feature width must be 90 or 100")
    h, tl, il = _draft(weights, x)
    count = len(h)
    image0, p0 = _sigmoid(il), _softmax(tl)
    tokens = np.broadcast_to(np.arange(10), (count, 10))
    h10 = np.broadcast_to(h[:, None, :], (count, 10, 16))
    initial_images = np.broadcast_to(image0[:, None, :], (count, 10, 64))
    root = _context(h10, tokens, initial_images)
    tl_t = tl[:, None, :] + _refine(weights, "text_refiner", root)
    p_t = _softmax(tl_t)
    image_i = _sigmoid(il[:, None, :] + _refine(weights, "image_refiner", root))
    after_i = _context(h10, tokens, image_i)
    p_it = _softmax(tl[:, None, :] + _refine(weights, "text_refiner", after_i))
    # T does not change the image. Its I-refiner context depends on the new
    # token j, not on the discarded initial token i or the new text logits.
    after_t = np.broadcast_to(root[:, None, :, :], (count, 10, 10, 90))
    image_ti = np.broadcast_to(image_i[:, None, :, :], (count, 10, 10, 64))
    if width == 100:
        root = np.concatenate((root, np.broadcast_to(p0[:, None, :], (count, 10, 10))), -1)
        after_i = np.concatenate((after_i, np.broadcast_to(p0[:, None, :], (count, 10, 10))), -1)
        after_t = np.concatenate((after_t, np.broadcast_to(p_t[:, :, None, :], (count, 10, 10, 10))), -1)
    return {
        "features_root": root, "features_after_t": after_t,
        "features_after_i": after_i, "p0": p0, "p_t": p_t, "p_it": p_it,
        "image0": image0, "image_i": image_i, "image_ti": image_ti,
        "h": h, "text_logits": tl, "image_logits": il,
    }


def quality(tree, target, label):
    """Score frozen candidates using labels and clean pixels, never for rollout.

    q0/q_i have shape [N,10]; q_t/q_ti/q_it have shape [N,10,10].
    Values are text-correct * (1 - foreground-weighted pixel MSE), without
    resource fees. The q_t alias includes the distinct post-T token axis.
    """
    target = np.asarray(target, dtype=np.float64)
    label = np.asarray(label)
    count = len(tree["p0"])
    if target.shape != (count, 64) or label.shape != (count,):
        raise ValueError("Targets and labels must match the frozen candidate batch")
    if not np.isfinite(target).all() or ((target < 0) | (target > 1)).any():
        raise ValueError("Target pixels must be finite and lie in [0,1]")
    if not np.issubdtype(label.dtype, np.integer) or not np.isin(label, np.arange(10)).all():
        raise ValueError("Labels must be integer digit classes")
    weight = 1.0 + 3.0 * target
    mse0 = (((tree["image0"].astype(np.float64) - target) ** 2) * weight).sum(-1) / weight.sum(-1)
    mse_i = (((tree["image_i"].astype(np.float64) - target[:, None, :]) ** 2)
             * weight[:, None, :]).sum(-1) / weight.sum(-1)[:, None]
    correct = np.arange(10)[None, :] == label[:, None]
    q0 = correct * (1.0 - mse0[:, None])
    q_i = correct * (1.0 - mse_i)
    q_t = np.broadcast_to(q0[:, None, :], (count, 10, 10))
    q_ti = np.broadcast_to(q_i[:, None, :], (count, 10, 10))
    q_it = correct[:, None, :] * (1.0 - mse_i[:, :, None])
    return {"q0": q0, "q_t": q_t, "q_i": q_i, "q_ti": q_ti, "q_it": q_it}


def rollout(weights, x1, policy, rng, static_route=None):
    """Execute one target-blind path under a linear continuation policy.

    Heads use weight [d,k], bias [k], or token-indexed [10,d,k]/[10,k].
    Only the observed token's coefficient bank is evaluated. k=2 at root (T,I advantages relative
    to STOP) and k=1 at after_t/after_i (remaining refiner advantage). STOP
    wins unless the largest score strictly exceeds margin; equal non-STOP
    scores choose T. Policy costs are 2*d at root and d at a child, charged
    even when STOP is chosen. A static schedule has no controller charge.
    Text sampling uses the supplied NumPy generator. No outcome enumeration
    or unselected refiner is executed.
    """
    x1 = np.asarray(x1, dtype=np.float32)
    if x1.shape == (128,):
        x1 = x1[None, :]
    if x1.shape != (1, 128):
        raise ValueError("Rollout requires exactly one observed input")
    if static_route is not None and static_route not in ROUTES:
        raise ValueError("Unknown static route; use an empty string for STOP")
    width = int(policy["width"]) if static_route is None else 90
    margin = float(policy.get("margin", 0.0)) if static_route is None else 0.0
    if width not in (90, 100) or not np.isfinite(margin):
        raise ValueError("Invalid policy width or margin")
    if static_route is None:
        for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
            head = policy[name]
            weight, bias = np.asarray(head["weight"]), np.asarray(head["bias"])
            flat = weight.shape == (width, outputs) and bias.shape == (outputs,)
            conditional = weight.shape == (10, width, outputs) and bias.shape == (10, outputs)
            if not flat and not conditional:
                raise ValueError(f"Invalid policy head shape: {name}")
            if not np.isfinite(weight).all() or not np.isfinite(bias).all():
                raise ValueError(f"Nonfinite policy head: {name}")
    h, tl, il = _draft(weights, x1)
    h, tl, il = h[0], tl[0], il[0]
    probabilities = _softmax(tl).astype(np.float64)
    probabilities /= probabilities.sum()
    token = int(rng.choice(10, p=probabilities))
    spent, route, trace = BASE_MACS, "", []
    static_steps = list(static_route) if static_route is not None else None
    while len(route) < 2:
        context = _context(h, token, _sigmoid(il))
        before = spent
        if static_steps is not None:
            action = static_steps.pop(0) if static_steps else ""
            scores = None
        else:
            state = {"": "root", "T": "after_t", "I": "after_i"}[route]
            features = context if width == 90 else np.concatenate((context, _softmax(tl)))
            weight = np.asarray(policy[state]["weight"])
            bias = np.asarray(policy[state]["bias"])
            if weight.ndim == 3:
                weight, bias = weight[token], bias[token]
            scores = features @ weight + bias
            spent += width * (2 if not route else 1)
            available = ("T", "I") if not route else (("I",) if route == "T" else ("T",))
            index = int(np.argmax(scores))
            action = available[index] if scores[index] > margin else ""
        cost = TEXT_MACS if action == "T" else IMAGE_MACS if action == "I" else 0
        reserve = width if action and not route and static_steps is None else 0
        if spent + cost + reserve > BUDGET:
            raise ValueError("Chosen action exceeds the reserved hard budget")
        trace.append({"token": token, "action": action or "STOP", "spent_before": before,
                      "controller_macs": spent - before,
                      "scores": None if scores is None else scores.tolist()})
        if not action:
            break
        if action == "T":
            tl = tl + _refine(weights, "text_refiner", context)
            probabilities = _softmax(tl).astype(np.float64)
            probabilities /= probabilities.sum()
            token = int(rng.choice(10, p=probabilities))
        else:
            il = il + _refine(weights, "image_refiner", context)
        spent += cost
        route += action
    return {"route": route, "token": token, "image": _sigmoid(il), "macs": spent,
            "trace": trace, "forced_stop": len(route) == 2}
