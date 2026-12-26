"""A selected coordinate authorizes exactly one 16-weight row and one bias."""
from hashlib import sha256
import math
import numpy as np
import natural400_core as core
import natural400_heads as heads
import natural400_input as inputs
from nhp_owner import blocks, inventory, with_head
from nhp_contract import word
from image_coordinate_proposal import COORDINATES

def change_report(original, candidate, coordinate):
    if type(coordinate) is not int or coordinate not in COORDINATES:
        raise ValueError("One fixed coordinate, never a caller-chosen edit mask")
    if type(original) is not core.Owner or type(candidate) is not core.Owner:
        raise TypeError("Two actual complete owners")
    left, right = blocks(original), blocks(candidate)
    details = {}; allowed = changed = outside = 0
    for name, a in left.items():
        b = right[name]
        if a.shape != b.shape or a.dtype != b.dtype:
            raise ValueError("Complete parameter layout changed")
        different = a.view(np.uint64) != b.view(np.uint64)
        mask = np.zeros(a.shape, dtype=bool)
        if name == "head_w1": mask[coordinate, :] = True
        elif name == "head_b1": mask[coordinate] = True
        count = int(np.count_nonzero(different))
        other = int(np.count_nonzero(different & ~mask))
        details[name] = {"changed_words": count, "unselected_changed_words": other,
            "original_sha256": sha256(a.tobytes()).hexdigest(),
            "candidate_sha256": sha256(b.tobytes()).hexdigest()}
        changed += count; outside += other; allowed += int(mask.sum())
    return {"original_owner": original.identity, "candidate_owner": candidate.identity,
        "coordinate": coordinate, "parameter_words": 825327, "allowed_words": allowed,
        "changed_words": changed, "unselected_changed_words": outside, "blocks": details,
        "passed": allowed == 17 and changed <= 17 and outside == 0,
        "input_body_driver_actor_fixed": all(details[name]["changed_words"] == 0
            for name in tuple(inputs.SHAPES) + tuple(core.SHAPES))}

def materialize(original, coordinate, code, bias_return):
    original.validate()
    if (type(coordinate) is not int or coordinate not in COORDINATES
            or type(code) is not int or not 0 <= code <= 255
            or bias_return["code"] != code or type(bias_return["bias"]) is not float
            or not math.isfinite(bias_return["bias"]) or abs(bias_return["bias"]) > 4
            or word(bias_return["bias"]) != bias_return["bias_word"]):
        raise ValueError("Actual bounded selected-code bias return and fixed coordinate required")
    weights, biases = list(original.head_owner.weights), list(original.head_owner.biases)
    weights[1] = weights[1].copy(); biases[1] = biases[1].copy()
    weights[1][coordinate, :] = 0.0
    biases[1][coordinate] = bias_return["bias"]
    head = heads.make_owner(tuple(weights), tuple(biases))
    candidate = with_head(original, head)
    return {"candidate": candidate, "coordinate": coordinate, "code": code,
        "bias_return": bias_return, "selected_weights_f64le": head.weights[1][coordinate].tobytes(),
        "selected_bias_f64le": head.biases[1][coordinate:coordinate+1].tobytes(),
        "sixteen_positive_zero_weights": head.weights[1][coordinate].tobytes() == bytes(128),
        "actual_hard_generation_not_yet_done": True}
