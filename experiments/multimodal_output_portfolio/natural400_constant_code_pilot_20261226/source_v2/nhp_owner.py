"""Original 825327 words and the only permitted 17-word head change."""
from hashlib import sha256
import numpy as np
import natural400_core as core
import natural400_heads as heads
import natural400_input as inputs
from natural400_kernel import FrozenInnovationKernel
from nhp_contract import MODE, OFFSET, CInitial

def blocks(owner):
    owner.validate()
    out = dict(owner.input_weights.arrays())
    for mode in range(4):
        out["head_w"+str(mode)] = owner.head_owner.weights[mode]
        out["head_b"+str(mode)] = owner.head_owner.biases[mode]
    out.update(dict(owner.arrays()))
    return out

def inventory(owner):
    arrays = blocks(owner)
    if len(arrays) != 17 or sum(a.size for a in arrays.values()) != 825327:
        raise ValueError("Complete original seventeen-block parameter layout required")
    return {name: {"shape": tuple(a.shape), "dtype": a.dtype.str,
                   "words": int(a.size), "raw_bytes": int(a.nbytes),
                   "c_order_sha256": sha256(a.tobytes(order="C")).hexdigest()}
            for name, a in arrays.items()}

def preflight(owner, kernel, baseline):
    if type(owner) is not core.Owner or type(kernel) is not FrozenInnovationKernel:
        raise TypeError("Exact restored core and frozen-kernel owner classes required")
    if type(baseline) is not CInitial:
        raise TypeError("The unified C loader must supply the declared baseline record")
    owner.validate(); kernel.check(); baseline.validate()
    if (owner.identity != baseline.owner_identity
            or owner.input_weights.identity != baseline.input_owner_identity
            or owner.head_owner.identity != baseline.head_owner_identity
            or kernel.source_id != baseline.kernel_identity):
        raise ValueError("Restored owner/kernel differ from the frozen C baseline")
    return {"baseline_binding_identity": baseline.identity(), "owner_identity": owner.identity,
            "input_owner_identity": owner.input_weights.identity,
            "head_owner_identity": owner.head_owner.identity, "kernel_identity": kernel.source_id,
            "parameters": inventory(owner), "parameter_words": 825327,
            "initializer_called_here": False, "old_tree_reconstructed_here": False}

def change_report(original, candidate):
    if type(original) is not core.Owner or type(candidate) is not core.Owner:
        raise TypeError("Actual old/new complete core owners required")
    left, right = blocks(original), blocks(candidate)
    details, outside_changed, changed, allowed = {}, 0, 0, 0
    for name in left:
        a, b = left[name], right[name]
        if a.shape != b.shape or a.dtype != b.dtype:
            raise ValueError("Original full parameter layout changed")
        different = a.view(np.uint64) != b.view(np.uint64)
        mask = np.zeros(a.shape, dtype=bool)
        if name == "head_w"+str(MODE): mask[OFFSET, :] = True
        elif name == "head_b"+str(MODE): mask[OFFSET] = True
        count = int(np.count_nonzero(different))
        outside = int(np.count_nonzero(different & ~mask))
        details[name] = {"changed_words": count, "unselected_changed_words": outside,
                         "original_sha256": sha256(a.tobytes()).hexdigest(),
                         "candidate_sha256": sha256(b.tobytes()).hexdigest()}
        changed += count; outside_changed += outside; allowed += int(mask.sum())
    return {"original_owner": original.identity, "candidate_owner": candidate.identity,
            "original_head_owner": original.head_owner.identity,
            "candidate_head_owner": candidate.head_owner.identity,
            "blocks": details, "parameter_words": 825327, "allowed_words": allowed,
            "changed_words": changed, "unselected_changed_words": outside_changed,
            "passed": allowed == 17 and changed <= 17 and outside_changed == 0,
            "input_body_driver_actor_fixed": all(details[n]["changed_words"] == 0
                for n in tuple(inputs.SHAPES) + tuple(core.SHAPES))}

def with_head(original, new_head):
    original.validate(); heads.validate_owner(new_head)
    return core.make_owner(original.input_weights, new_head,
                           *(a for _, a in original.arrays()))
