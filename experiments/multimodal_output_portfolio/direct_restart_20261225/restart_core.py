"""Explicit zero-moment Adam restart, with full state for subsequent exact resume."""
from dataclasses import dataclass
import numpy as np
from frozen_direct import model

# Preserve the original dictionary order, including the order in the L2 sum.
SHAPES = {"encoder_w": (64, 5), "encoder_b": (5,), "head_w": (8, 42),
          "head_b": (42,), "hidden_w": (5, 8), "hidden_b": (8,)}
ETA, PRICE, WORK = 4., .0005, 4.
HYPER = {"steps": 240, "learning_rate": .01, "beta1": .9, "beta2": .999,
         "epsilon": 1e-8, "gradient_norm_cap": 5., "parameter_box": [-16., 16.]}


@dataclass
class State:
    parameters: dict
    first: dict
    second: dict
    step: int


def same_words(left, right):
    return (left.dtype == right.dtype and left.shape == right.shape
            and left.tobytes(order="C") == right.tobytes(order="C"))


def validate(state):
    if type(state.step) is not int or not 0 <= state.step <= HYPER["steps"]:
        raise ValueError("Restart step must be an integer from zero through 240")
    for field in (state.parameters, state.first, state.second):
        if tuple(field) != tuple(SHAPES):
            raise ValueError("The six direct arrays must retain their original order")
        for name, shape in SHAPES.items():
            value = field[name]
            if not isinstance(value, np.ndarray) or value.dtype != np.float64 or value.shape != shape:
                raise ValueError("Invalid direct array layout")
            if not np.isfinite(value).all():
                raise ValueError("Nonfinite direct parameter or optimizer state")
    if any(np.any(abs(v) > 16.) for v in state.parameters.values()):
        raise ValueError("Direct parameter outside the original box")
    if any(np.any(v < 0.) for v in state.second.values()):
        raise ValueError("Adam second moments must be nonnegative")
    if state.step == 0 and any(np.count_nonzero(v) for d in (state.first, state.second) for v in d.values()):
        raise ValueError("The declared restart begins with exactly zero Adam moments")


def initialize(parameters):
    if set(parameters) != set(SHAPES):
        raise ValueError("Only the original six direct parameters are admitted")
    state = State({k: np.array(parameters[k], copy=True) for k in SHAPES},
                  {k: np.zeros_like(parameters[k]) for k in SHAPES},
                  {k: np.zeros_like(parameters[k]) for k in SHAPES}, 0)
    validate(state)
    return state


def batch_admission(centered, labels, targets):
    n = len(centered)
    if (centered.shape != (n, 64) or centered.dtype != np.float64 or n == 0
            or targets.shape != (n, 32) or targets.dtype != np.float64
            or labels.shape != (n,) or labels.dtype.kind not in "iu"
            or not np.isfinite(centered).all() or not np.isfinite(targets).all()
            or np.any((targets < 0.) | (targets > 1.)) or np.any((labels < 0) | (labels > 9))):
        raise ValueError("Finite direct training batch with integer labels required")


def advance(state, centered, labels, targets):
    validate(state)
    batch_admission(centered, labels, targets)
    if state.step == 240:
        raise ValueError("No updates beyond the registered 240-step restart")
    loss, gradients, metrics = model.train_step(state.parameters, centered, labels, targets, "direct", ETA)
    norm = float(np.sqrt(sum(np.sum(g * g) for g in gradients.values())))
    if not np.isfinite(norm):
        raise FloatingPointError("Nonfinite original global gradient norm")
    scale = min(1., 5. / max(norm, 1e-300))
    update, clips = state.step + 1, 0
    for name, value in state.parameters.items():
        gradient = gradients[name] * scale
        state.first[name] = .9 * state.first[name] + .1 * gradient
        state.second[name] = .999 * state.second[name] + .001 * gradient ** 2
        direction = (state.first[name] / (1 - .9 ** update)) / (
            np.sqrt(state.second[name] / (1 - .999 ** update)) + 1e-8)
        proposed = value - .01 * direction
        state.parameters[name] = np.clip(proposed, -16., 16.)
        clips += int(np.count_nonzero(proposed != state.parameters[name]))
    state.step = update
    validate(state)
    return {"update": update, "pre_update_loss": loss, "gradient_norm": norm,
            "gradient_scale": scale, "projected_coordinates": clips, **metrics}


def exact_law(outputs, labels, targets, image_u8):
    """Score a caller's actual decoded PNG, with the complete categorical law."""
    if image_u8.dtype != np.uint8 or image_u8.shape != targets.shape:
        raise ValueError("Exact physical uint8 image rows required")
    if outputs.shape != (len(labels), 1, 42):
        raise ValueError("One direct output per context required")
    probability = model.probabilities(outputs)[0][:, 0]
    image = image_u8.astype(np.float64) / 255.
    quality = 1. - np.mean((image - targets) ** 2, axis=1)
    gross = .5 * quality[:, None] + .5 * (np.arange(10)[None, :] == labels[:, None])
    reward = gross - PRICE * WORK
    moment = np.sum(probability * np.exp(-ETA * reward), axis=1)
    root = float(-np.log(moment.mean()) / ETA)
    return {"probability": probability, "image_u8": image_u8, "reward_atoms": reward,
            "exp_moment": moment, "conditional_ce": -np.log(moment) / ETA}, {
        "root_ce_eta4": root, "root_quality_ce_eta4": root + PRICE * WORK,
        "mean_correct_probability": float(probability[np.arange(len(labels)), labels].mean()),
        "mean_image_mse": float((1. - quality).mean()), "mean_work": WORK}
