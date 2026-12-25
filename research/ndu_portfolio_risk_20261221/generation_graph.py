"""Independent backward recursion for the frozen JointLowCost graph."""

import numpy as np

from risk import certainty_equivalent


BASE_MACS = 5792
TEXT_MACS = 3200
IMAGE_MACS = 4928
ACTOR_MACS = 288
FEE = 5e-6
WIDTHS = (10, 100, 100, 10, 100)
COSTS = np.repeat((6080, 9568, 14496, 11296, 14496), WIDTHS)


def actor(law, name, mode):
    probabilities = law[name]
    if mode == "stochastic":
        return probabilities
    if mode == "greedy":
        return np.eye(3)[np.argmax(probabilities, axis=-1)]
    raise ValueError("Dynamic actors require stochastic or greedy mode")


def reconstructed_mass(law, mode):
    initial = law["p0"]
    if mode == "fixed":
        return (initial[:, :, None] * law["pt"]).reshape(len(initial), 100)
    first, after_text, after_image = (actor(law, name, mode) for name in ("a0", "at", "ai"))
    if np.any(law["at"][..., 1] != 0) or np.any(law["ai"][..., 2] != 0):
        raise ValueError("Export contains an illegal repeated refinement action")
    text_mass = (initial * first[..., 1])[:, :, None] * law["pt"]
    image_mass = initial * first[..., 2]
    parts = (
        initial * first[..., 0],
        text_mass * after_text[..., 0],
        text_mass * after_text[..., 2],
        image_mass * after_image[..., 0],
        (image_mass * after_image[..., 1])[:, :, None] * law["pit"],
    )
    return np.concatenate([part.reshape(len(initial), -1) for part in parts], axis=-1)


def image_quality(images, targets):
    targets = targets.reshape((len(targets),) + (1,) * (images.ndim - 2) + (64,))
    weights = 1 + 3 * targets
    return 1 - np.sum(weights * (images - targets) ** 2, axis=-1) / np.sum(weights, axis=-1)


def leaf_quality(law, targets, labels):
    count = len(targets)
    correct_initial = (np.arange(10)[None, :] == labels[:, None]).astype(np.float64)
    correct_refined = np.broadcast_to(correct_initial[:, None, :], (count, 10, 10))
    initial_quality = image_quality(law["image0"], targets)
    text_quality = correct_refined * initial_quality[:, None, None]
    if "mass_fixed" in law:
        return text_quality.reshape(count, 100)
    image_first = image_quality(law["image_i"], targets)
    image_after_text = image_quality(law["image_ti"], targets)
    parts = (
        correct_initial * initial_quality[:, None],
        text_quality,
        correct_refined * image_after_text[:, None, :],
        correct_initial * image_first,
        correct_refined * image_first[:, :, None],
    )
    return np.concatenate([part.reshape(count, -1) for part in parts], axis=-1)


def nested_value(law, quality, mode, risk_aversion):
    def conditional(probabilities, values):
        return certainty_equivalent(probabilities, values, risk_aversion)

    count = len(quality)
    if mode == "fixed":
        continuation = conditional(law["pt"], quality.reshape(count, 10, 10))
        return conditional(law["p0"], continuation) - FEE * (BASE_MACS + TEXT_MACS)
    stop_quality, text_quality, text_image_quality, image_stop_quality, image_text_quality = np.split(
        quality, np.cumsum(WIDTHS)[:-1], axis=-1
    )
    text_quality = text_quality.reshape(count, 10, 10)
    text_image_quality = text_image_quality.reshape(count, 10, 10)
    image_text_quality = image_text_quality.reshape(count, 10, 10)
    text_values = np.stack((text_quality, text_image_quality - FEE * IMAGE_MACS), axis=-1)
    after_text = conditional(actor(law, "at", mode)[..., [0, 2]], text_values) - FEE * ACTOR_MACS
    refined_image_text = conditional(law["pit"], image_text_quality) - FEE * TEXT_MACS
    image_values = np.stack((image_stop_quality, refined_image_text), axis=-1)
    after_image = conditional(actor(law, "ai", mode)[..., [0, 1]], image_values) - FEE * ACTOR_MACS
    first_values = np.stack((stop_quality, conditional(law["pt"], after_text) - FEE * TEXT_MACS,
                             after_image - FEE * IMAGE_MACS), axis=-1)
    first = conditional(actor(law, "a0", mode), first_values) - FEE * ACTOR_MACS
    return conditional(law["p0"], first) - FEE * BASE_MACS
