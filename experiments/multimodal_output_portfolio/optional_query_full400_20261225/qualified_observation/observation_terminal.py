"""Original 10-token/32-missing-pixel score under each updated target belief.

The formulas follow the pinned conditional_terminal.py, with explicit signed
utility and prior-probability cotangents for the new Bayes boundary. This is a
continuous pre-codec score, not an actual PNG/token payload qualification.
"""
from dataclasses import dataclass
import numpy as np
from observation_contracts import ETA, MISSING, ScoreSupport, VISIBLE, frozen
from observation_dependencies import q


def softmax(raw):
    maximum = raw.max(axis=1, keepdims=True)
    weights = np.exp(raw-maximum)
    probability = weights/weights.sum(axis=1, keepdims=True)
    if not np.isfinite(probability).all() or np.any(probability <= 0):
        raise FloatingPointError("Unrepresentable positive categorical law")
    return probability


@dataclass(frozen=True)
class TerminalTape:
    outputs: np.ndarray
    image: np.ndarray
    probabilities: np.ndarray
    prior: np.ndarray
    labels: tuple
    difference: np.ndarray
    conditional: np.ndarray
    component: np.ndarray
    log_moment: np.ndarray
    posterior: np.ndarray
    value: np.ndarray
    support: ScoreSupport


def terminal(outputs, observed, belief, support):
    n = len(observed)
    if type(support) is not ScoreSupport:
        raise ValueError("The offline fixed score support is required")
    output = frozen(outputs, (n, 42), "terminal logits")
    beta = frozen(belief, (n, 3), "terminal belief", 1.)
    if np.any(beta <= 0) or np.any(np.abs(beta.sum(axis=1)-1) > 2e-14):
        raise ValueError("A possible event needs its complete positive posterior")
    pi = softmax(output[:, :10])
    image = observed.copy()
    image[:, MISSING] = q.sigmoid(output[:, 10:])
    targets = np.broadcast_to(observed[:, None, :], (n, 3, 64)).copy()
    targets[:, :, MISSING] = support.missing_images
    difference = image[:, None, :]-targets
    target_probability = pi[:, support.labels]
    conditional = 1+np.expm1(-ETA*.5)*target_probability
    component = -ETA*.5*(1-np.mean(difference**2, axis=2))+np.log(conditional)
    score = np.log(beta)+component
    maximum = score.max(axis=1)
    weights = np.exp(score-maximum[:, None])
    total = weights.sum(axis=1)
    log_moment = maximum+np.log(total)
    posterior = weights/total[:, None]
    arrays = [image, pi, difference, conditional, component, log_moment, posterior, -log_moment/ETA]
    if not all(np.isfinite(a).all() for a in arrays):
        raise FloatingPointError("Nonfinite complete conditional terminal")
    arrays = [frozen(a, a.shape, "terminal tape", 32.) for a in arrays]
    return TerminalTape(output, arrays[0], arrays[1], beta, support.labels,
                        arrays[2], arrays[3], arrays[4], arrays[5], arrays[6], arrays[7], support)


def pullback(leaf, utility_credit):
    credit = np.asarray(utility_credit, dtype=np.float64)
    if credit.shape != leaf.value.shape or not np.isfinite(credit).all():
        raise ValueError("A complete signed utility cotangent is required")
    risk = credit[:, None]*leaf.posterior
    coefficient = risk*(-np.expm1(-ETA*.5))*leaf.probabilities[:, leaf.labels]/(ETA*leaf.conditional)
    token = -leaf.probabilities*coefficient.sum(axis=1, keepdims=True)
    for y, label in enumerate(leaf.labels):
        token[:, label] += coefficient[:, y]
    image_components = -risk[:, :, None]*leaf.difference/64
    image = image_components.sum(axis=1)
    generated = image[:, MISSING]*q.sigmoid_derivative(leaf.outputs[:, 10:])
    output_bar = np.concatenate((token, generated), axis=1)
    # A gauge-centered probability cotangent; Bayes re-centers it exactly once.
    belief_bar = -credit[:, None]*np.expm1(leaf.component-leaf.log_moment[:, None])/ETA
    observed_bar = np.zeros_like(image)
    # Visible output and the completion-law support both copy the same observed input.
    observed_bar[:, VISIBLE] = image[:, VISIBLE]-image_components[:, :, VISIBLE].sum(axis=1)
    if not all(np.isfinite(a).all() for a in (output_bar, belief_bar, observed_bar)):
        raise FloatingPointError("Nonfinite terminal pullback")
    return output_bar, belief_bar, observed_bar
