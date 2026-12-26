"""Copy authenticated image words into the authenticated text incumbent; no fitting."""
from hashlib import sha256
import numpy as np
import natural400_core as core
import natural400_heads as heads
from nhp_owner import blocks, inventory, with_head
from npe_restore import prior_change as text_change

TEXT_OWNER = "d891bc232a5294c4893e0bc287456efb90b9fe3f1de5fb9c35e45ffdff82f9d3"
IMAGE_OWNER = "e0de44a72f7032e781ade21b159bf2dc4ae6d847f5f14af76e59e45b21351a4f"
C_OWNER = "d42403d389888aef91de0b668c1c473d72422103c9963d544191d2fa3b0010f9"
IMAGE_ROWS = (792, 795, 891)
TEXT_ROWS = tuple(257 + c for c in range(33, 127))

def image_change(original, candidate):
    left, right = blocks(original), blocks(candidate)
    if set(left) != set(right):
        raise ValueError("Complete original parameter block membership")
    details = {}; changed = outside = allowed = 0
    for name, a in left.items():
        b = right[name]
        if a.shape != b.shape or a.dtype != b.dtype:
            raise ValueError("Original complete parameter shape/dtype")
        different = a.view(np.uint64) != b.view(np.uint64)
        mask = np.zeros(a.shape, dtype=bool)
        if name == "head_w1": mask[list(IMAGE_ROWS), :] = True
        if name == "head_b1": mask[list(IMAGE_ROWS)] = True
        count = int(np.count_nonzero(different))
        bad = int(np.count_nonzero(different & ~mask))
        details[name] = {"changed_words": count, "unselected_changed_words": bad,
            "original_sha256": sha256(a.tobytes()).hexdigest(),
            "candidate_sha256": sha256(b.tobytes()).hexdigest()}
        changed += count; outside += bad; allowed += int(mask.sum())
    return {"passed": allowed == 51 and changed <= 51 and outside == 0,
        "original_owner": original.identity, "candidate_owner": candidate.identity,
        "parameter_words": 825327, "allowed_words": allowed, "changed_words": changed,
        "unselected_changed_words": outside, "coordinates": IMAGE_ROWS, "blocks": details}

def preflight(original, text, image, kernel, baseline):
    for owner in (original, text, image):
        if type(owner) is not core.Owner: raise TypeError("Actual restored owner class")
        owner.validate(); inventory(owner)
    baseline.validate(); kernel.check()
    tx = text_change(original, text, 1); im = image_change(original, image)
    checks = {"fixed_original_C": original.identity == baseline.owner_identity == C_OWNER,
        "fixed_text_incumbent": text.identity == TEXT_OWNER,
        "fixed_image_donor": image.identity == IMAGE_OWNER,
        "text_only1598": tx["passed"] and tx["allowed_words"] == 1598,
        "image_only51": im["passed"],
        "same_input_owner": original.input_weights.identity == text.input_weights.identity
            == image.input_weights.identity == baseline.input_owner_identity,
        "same_kernel": kernel.source_id == baseline.kernel_identity,
        "profile_unchanged": (core.CAP,core.INIT_UNITS,core.EMIT_UNITS,core.REFINE_UNITS,
            core.TICKS,core.FLOOR,core.INTERIOR) == (52,7,9,18,16,1/16,13/16)}
    return {"passed": all(checks.values()), "checks": checks,
        "text_prior_change": tx, "image_prior_change": im,
        "original_C": C_OWNER, "text_incumbent": TEXT_OWNER, "image_donor": IMAGE_OWNER}

def materialize(original, text, image, kernel, baseline):
    admitted = preflight(original, text, image, kernel, baseline)
    if not admitted["passed"]: raise ValueError("The two accepted edits do not share original C")
    weights, biases = list(text.head_owner.weights), list(text.head_owner.biases)
    weights[1] = weights[1].copy(); biases[1] = biases[1].copy()
    # Copy saved floating words; never reconstruct a bias from an integer code.
    weights[1][list(IMAGE_ROWS), :] = image.head_owner.weights[1][list(IMAGE_ROWS), :]
    biases[1][list(IMAGE_ROWS)] = image.head_owner.biases[1][list(IMAGE_ROWS)]
    head = heads.make_owner(tuple(weights), tuple(biases))
    combined = with_head(text, head)
    change = image_change(text, combined)
    out, donor, incumbent = blocks(combined), blocks(image), blocks(text)
    checks = {"only51_slots_from_text": change["passed"],
        "full_image_parameter_words_equal_donor": out["head_w1"].tobytes() == donor["head_w1"].tobytes()
            and out["head_b1"].tobytes() == donor["head_b1"].tobytes(),
        "all_other_blocks_equal_text": all(out[name].tobytes() == incumbent[name].tobytes()
            for name in out if name not in ("head_w1","head_b1")),
        "entire_text_head_equal_incumbent": out["head_w0"].tobytes() == incumbent["head_w0"].tobytes()
            and out["head_b0"].tobytes() == incumbent["head_b0"].tobytes(),
        "candidate_input_owner_unchanged": combined.input_weights.identity == text.input_weights.identity}
    return {"candidate": combined, "passed": all(checks.values()), "checks": checks,
        "change_from_text": change, "original_C_admission": admitted,
        "copied_parameter_slots": 51, "text_authorized_slots_retained": 1598,
        "candidate_parameters": inventory(combined), "computed_bias_or_refit": False,
        "source_text_owner": text.identity, "source_image_owner": image.identity,
        "new_training_or_search": False}
