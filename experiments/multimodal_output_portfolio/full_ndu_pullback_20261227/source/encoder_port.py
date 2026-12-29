"""Continuous pooling port only; no Torch/model/processor execution."""
from fractions import Fraction as F
from rational_intervals import rational, exact_tuple, interval, box, add, sub, mul, div, total


def norm_enclosure(vector, *, retain):
    if type(vector) is not tuple or not 1 <= len(vector) <= 768:
        raise ValueError("One bounded pooled vector")
    vector = exact_tuple(vector, len(vector), "pooled")
    squared = rational(sum((v*v for v in vector), F()))
    if squared <= 0:
        raise ValueError("Nonzero pooled vector")
    lo, hi = F(), max(F(1), squared)
    initial = (lo, hi)
    for _ in range(192):
        mid = (lo+hi)/2
        if mid*mid < squared:
            lo = mid
        elif mid*mid > squared:
            hi = mid
        else:
            lo = hi = mid
    result = {"squared_norm": squared, "norm": interval(lo, hi), "initial": initial,
        "steps": 192, "final_square_inequalities": (lo*lo <= squared, squared <= hi*hi)}
    retain("encoder.norm_return", result)
    return result


def pooling_pullback(pooled, unit_bar, mask, *, epsilon, retain):
    """Math reference for mean pooling then active Euclidean normalization.

    Input pooled values are exact real operands. This is NOT a derivative of
    the saved F32 conversion or of frozen inference_mode model outputs.
    """
    pooled = exact_tuple(pooled, len(pooled), "pooled")
    unit_bar = exact_tuple(unit_bar, len(pooled), "unit cotangent")
    epsilon = rational(epsilon)
    if (type(mask) is not tuple or not 1 <= len(mask) <= 1024
            or any(type(v) is not int or v not in (0, 1) for v in mask) or not sum(mask)):
        raise ValueError("Fixed nonempty binary attention mask")
    norm = norm_enclosure(pooled, retain=retain)["norm"]
    if epsilon < 0 or norm.lo <= epsilon:
        raise ValueError("Active normalization branch must be strictly proved")
    unit = tuple(div(v, norm) for v in pooled)
    radial = total(mul(e, b) for e, b in zip(unit, unit_bar))
    pooled_bar = tuple(div(sub(b, mul(e, radial)), norm) for b, e in zip(unit_bar, unit))
    denominator = F(sum(mask))
    hidden_bar = tuple(tuple(mul(F(m)/denominator, b) for b in pooled_bar) for m in mask)
    result = {"pooled_bar": pooled_bar, "hidden_bar": hidden_bar, "norm": norm,
        "attention_mask_bar": None, "normalization_branch": "norm_strictly_above_epsilon",
        "fixed_processor_and_mask": True, "model_parameter_bars": None,
        "saved_F32_cast_gradient_claimed": False, "foundation_backward_executed": False}
    retain("encoder.pooling_pullback_return", result)
    return result


def model_backward_contract(*, forward_identity, model_identity, processor_identity,
                            continuous_embedding_seed_identity):
    for value in (forward_identity, model_identity, processor_identity, continuous_embedding_seed_identity):
        if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("All actual source/input/seed identities required")
    return {"schema": "ndu.full-pullback.encoder-backward-requirements.v1",
        "forward_identity": forward_identity, "model_identity": model_identity,
        "processor_identity": processor_identity, "seed_identity": continuous_embedding_seed_identity,
        "requires_new_grad_enabled_forward_or_admitted_checkpoint_recomputation": True,
        "requires_dtype_cast_and_normalization_surrogate_definition": True,
        "requires_actual_backward_tensor_and_parameter_return_retention": True,
        "requires_new_budget_source_review_and_root_authorization": True,
        "existing_inference_mode_tensors_are_not_autograd_tapes": True,
        "ready_to_execute": False}
