"""Fixed characteristic kernel on the complete canonical four-modal alphabet.

Every integer coordinate and both text labels enter an injective embedding.
Positive scales are fixed before training. They are neither learned nor chosen
on development outcomes. The joint kernel detects dependence across modalities.
"""

import math

import numpy as np

from .observable_codec_v3 import validate_observation


PROFILE = "hepta.observable-joint-characteristic-kernel.v4"
BANDWIDTHS = (.1, .3, 1.)


def continuous_squared_distance(left, right):
    left, right = validate_observation(left), validate_observation(right)
    return math.fsum(float(np.square((left[name].astype(np.float64) - right[name].astype(np.float64))
                                     / (32767. if name == "audio" else 255.)).mean())
                     for name in ("image", "audio", "video"))


def kernel(left, right):
    left, right = validate_observation(left), validate_observation(right)
    # Each text one-hot is divided by sqrt(2). Unequal classes add one unit
    # of squared distance per head, not two.
    distance = continuous_squared_distance(left, right) + float(np.count_nonzero(left["text"] != right["text"]))
    return math.fsum(math.exp(-distance / (2 * bandwidth ** 2)) for bandwidth in BANDWIDTHS) / len(BANDWIDTHS)


def sample_score(observations, target):
    if type(observations) not in (tuple, list) or not 2 <= len(observations) <= 64:
        raise ValueError("Use independent particle indices, including repeated output values, with K >= 2")
    count = len(observations)
    targets = [kernel(value, target) for value in observations]
    pairs = [[0. if i == j else kernel(left, right) for j, right in enumerate(observations)]
             for i, left in enumerate(observations)]
    score = 2 * math.fsum(targets) / count - math.fsum(x for row in pairs for x in row) / (count * (count - 1))
    return {"score": score, "target_kernels": targets, "offdiagonal_pair_kernels": pairs,
            "per_particle_score_coefficients": [2 / count * (targets[i] - math.fsum(pairs[i]) / (count - 1))
                                                 for i in range(count)],
            "diagonal_or_duplicate_output_filter_used": False}
