"""Joint target/token CE and its complete VJP, before intermediate recursion."""
from dataclasses import dataclass
import numpy as np
from conditional_dependencies import kernel, model, q
import conditional_core as core


@dataclass
class Terminal:
    outputs: np.ndarray
    image: np.ndarray
    probabilities: np.ndarray
    target_probability: np.ndarray
    difference: np.ndarray
    mse: np.ndarray
    conditional: np.ndarray
    component_log_moment: np.ndarray
    log_moment: np.ndarray
    value: np.ndarray
    target_posterior: np.ndarray
    law: object


def terminal(outputs, observed, law):
    law.validate_for(observed)
    outputs = np.asarray(outputs, dtype=np.float64)
    n = len(observed)
    if outputs.shape != (n, 42) or not np.isfinite(outputs).all():
        raise ValueError("finite complete token/image logits required")
    _, probabilities = model.log_softmax(outputs[:, :10])
    image = np.array(observed, dtype=np.float64, copy=True)
    image[:, core.MISSING] = q.sigmoid(outputs[:, 10:])
    difference = image[:, None, :]-law.images
    mse = np.mean(difference**2, axis=2)
    py = np.take_along_axis(probabilities, law.labels, axis=1)
    conditional = (1-py)+np.exp(-core.ETA*.5)*py
    component = -core.ETA*.5*(1-mse)+np.log(conditional)
    score = np.log(law.probabilities)+component
    maximum = score.max(axis=1)
    weights = np.exp(score-maximum[:, None])
    normalizer = weights.sum(axis=1)
    posterior = weights/normalizer[:, None]
    log_moment = maximum+np.log(normalizer)
    if (not np.isfinite(log_moment).all() or not np.isfinite(posterior).all()
            or np.any(posterior <= 0)):
        raise FloatingPointError("unrepresentable positive complete target posterior")
    return Terminal(outputs.copy(), image, probabilities, py, difference, mse,
                    conditional, component, log_moment, -log_moment/core.ETA, posterior, law)


def pullback(leaf, weight, *, use_prior=False):
    """weight is positive loss credit for -T; no repeated reach or policy score."""
    weight = np.asarray(weight, dtype=np.float64)
    if weight.shape != leaf.value.shape or not np.isfinite(weight).all() or np.any(weight < 0):
        raise ValueError("finite nonnegative complete terminal loss credit required")
    law = leaf.law
    posterior = law.probabilities if use_prior else leaf.target_posterior
    credit = kernel.credit_product(weight[:, None], posterior)
    coefficient = -kernel.credit_product(credit, -np.expm1(-core.ETA*.5))
    coefficient = kernel.credit_product(coefficient, leaf.target_probability)/(core.ETA*leaf.conditional)
    token_bar = -kernel.credit_product(leaf.probabilities, coefficient.sum(axis=1, keepdims=True))
    for r in range(law.labels.shape[1]):
        token_bar[np.arange(len(weight)), law.labels[:, r]] += coefficient[:, r]
    full_image_components = kernel.credit_product(credit[:, :, None], leaf.difference/64)
    image_bar = full_image_components.sum(axis=1)
    generated_bar = kernel.credit_product(image_bar[:, core.MISSING],
                                          q.sigmoid_derivative(leaf.outputs[:, 10:]))
    output_bar = np.concatenate((token_bar, generated_bar), axis=1)
    law_logit_bar = kernel.credit_product(weight[:, None]/core.ETA,
                                          posterior-law.probabilities)
    support_image_bar = -full_image_components
    copy_bar = np.zeros_like(image_bar)
    copy_bar[:, core.VISIBLE] = image_bar[:, core.VISIBLE]
    if not all(np.isfinite(a).all() for a in (output_bar, copy_bar, law_logit_bar, support_image_bar)):
        raise FloatingPointError("nonfinite complete joint-terminal cotangent")
    return output_bar, copy_bar, law_logit_bar, support_image_bar
