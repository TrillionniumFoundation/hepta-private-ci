"""Constrained, minimum-norm affine readout editing of finite sets of final states."""
import copy
import math

import torch
from torch import Tensor

from .literal_fv import FinancialChannelFVNetwork


class InfeasibleReadoutEdit(ValueError):
    """The constraints exceed available reliable directions, error or norm budget."""


def final_features(model: FinancialChannelFVNetwork, state) -> Tensor:
    """Return the exact features consumed by the native head at the final time."""
    if len(state) != len(model.cells) or any(type(row) is not model._state_type for row in state):
        raise ValueError("Expected one native streaming state per layer in the model's risk channel")
    last = state[-1]
    width = model.cells[-1].width
    last_fields = (last.log_boundary, last.refractory, last.equity, last.risk_value)
    if last.log_boundary.ndim != 2 or last.log_boundary.shape[1] != width:
        raise ValueError("Expected final-layer log boundaries of shape [batch,width]")
    if any(field.shape != last.log_boundary.shape or field.dtype != model.head.weight.dtype
           or field.device != model.head.weight.device for field in last_fields):
        raise ValueError("All final-layer features must match the head's width, dtype and device")
    return torch.cat((last.log_boundary, last.refractory, last.equity/20, last.risk_value/20), dim=-1)


def _augmented(features):
    values = features.detach().to(device="cpu", dtype=torch.float64)
    return torch.cat((values, values.new_ones((len(values), 1))), dim=1)


@torch.no_grad()
def edited_readout(model: FinancialChannelFVNetwork, edit_state, targets: Tensor, *,
                   protected_state=None, rcond=1e-4, max_update_norm=None,
                   atol=None, rtol=None) -> FinancialChannelFVNetwork:
    """Copy the network and edit its affine head to match specified final-state logits.

    A row of 'targets' specifies every output for the corresponding batched state.
    'protected_state' carries a separate batch of rows whose logits must be preserved.
    Solve on CPU in double precision, then validate the actual head in its own dtype.
    The relative singular-value cutoff references unprojected edit features. The
    default Frobenius update budget is 100 times max(1, original augmented-head norm).
    'atol' and 'rtol' default to 64 dtype epsilons. InfeasibleReadoutEdit signals a
    conflict, unsafe direction, oversized update, or excessive deployed residual.
    """
    if not math.isfinite(rcond) or not 0 < rcond < 1:
        raise ValueError("rcond must be finite and strictly between zero and one")
    features = final_features(model, edit_state)
    if features.shape[0] == 0:
        raise ValueError("At least one edit row is required")
    if not isinstance(targets, Tensor) or not targets.is_floating_point() or targets.shape != (
            len(features), model.head.out_features):
        raise ValueError("targets must be a real floating tensor of shape [edit_rows,outputs]")
    protected = features[:0] if protected_state is None else final_features(model, protected_state)
    design = _augmented(features)
    keep = _augmented(protected)
    target = targets.detach().to(device="cpu", dtype=torch.float64)
    theta = torch.cat((model.head.weight, model.head.bias[:, None]), dim=1).detach().to(
        device="cpu", dtype=torch.float64).T
    if not all(torch.isfinite(x).all() for x in (design, keep, target, theta)):
        raise ValueError("Readout constraints and original head must be finite")
    eps = torch.finfo(features.dtype).eps
    atol = 64 * eps if atol is None else float(atol)
    rtol = 64 * eps if rtol is None else float(rtol)
    budget = 100 * max(1., theta.norm().item()) if max_update_norm is None else float(max_update_norm)
    if not all(math.isfinite(x) and x >= 0 for x in (atol, rtol, budget)):
        raise ValueError("Tolerances and update budget must be finite and nonnegative")

    dimension = design.shape[1]
    null = torch.eye(dimension, dtype=torch.float64, device="cpu")
    if len(keep):
        # Complete the right basis if there are fewer protected rows than features.
        _, singular, vh = torch.linalg.svd(keep, full_matrices=(len(keep) < dimension))
        threshold = singular.max() * max(keep.shape) * torch.finfo(torch.float64).eps
        null = vh[int((singular > threshold).sum()):].T
    delta = torch.zeros_like(theta)
    if null.shape[1]:
        left, singular, vh = torch.linalg.svd(design @ null, full_matrices=False)
        scale = torch.linalg.matrix_norm(design, ord=2)
        stable = singular > max(rcond, math.sqrt(eps)) * scale
        residual = target - design @ theta
        correction = vh[stable].T @ ((left[:, stable].T @ residual) / singular[stable, None])
        delta = null @ correction
    if not torch.isfinite(delta).all() or delta.norm().item() > budget:
        raise InfeasibleReadoutEdit("Required readout update exceeds the finite norm budget")

    # Validate using exactly the native, deployment-dtype Linear path. An edit is
    # transactional even when this last check fails. The caller's model is untouched.
    candidate = copy.deepcopy(model)
    revised = (theta + delta).T.to(candidate.head.weight)
    if not torch.isfinite(revised).all():
        raise InfeasibleReadoutEdit("Revised coefficients exceed the storage dtype range")
    candidate.head.weight.copy_(revised[:, :-1])
    candidate.head.bias.copy_(revised[:, -1])
    actual_target = candidate.head(features).to(target)
    actual_protected = candidate.head(protected).to(target)
    original_protected = model.head(protected).to(target)
    if not all(torch.isfinite(x).all() for x in (actual_target, actual_protected, original_protected)):
        raise InfeasibleReadoutEdit("Deployment produced nonfinite readout logits")
    if not torch.allclose(actual_target, target, atol=atol, rtol=rtol):
        raise InfeasibleReadoutEdit("Edit targets are inconsistent, unresolved or above deployed tolerance")
    if not torch.allclose(actual_protected, original_protected, atol=atol, rtol=rtol):
        raise InfeasibleReadoutEdit("Protected logits exceed deployed tolerance")
    return candidate
