"""F64 ZOH bank recurrence, with the same post-interval output as IntegratedHX.

This candidate does not install itself in IntegratedHX or a durable Cell owner.
Inference retains a B*W*M state and the requested B*T*W outputs. Autograd may
retain T*B*W*M intermediate states; constant training memory is not claimed.
"""

from numbers import Real

import torch


def streaming_memory(drive, initial, rates, weights, dt):
    """Return all endpoint outputs and final unweighted mode state.

    drive: [B,T,W], initial: [B,W,M], rates/weights: [M], all finite F64
    tensors on one device. Rates and durations must be strictly positive.
    dt is a Python scalar, F64 scalar tensor, or F64 tensor of shape [T].
    Weights are finite linear readout coefficients; positivity/normalization
    belong to the caller's bank profile. Inputs are not mutated or detached.
    """
    tensors = (drive, initial, rates, weights)
    if any(not isinstance(x, torch.Tensor) for x in tensors):
        raise TypeError("drive, initial, rates and weights must be tensors")
    if any(x.dtype != torch.float64 or x.device != drive.device for x in tensors):
        raise ValueError("one device and F64 tensors required")
    if drive.ndim != 3 or min(drive.shape) < 1:
        raise ValueError("nonempty drive [B,T,W] required")
    batch, length, width = drive.shape
    if rates.ndim != 1 or rates.numel() < 1 or weights.shape != rates.shape:
        raise ValueError("nonempty matching rate/weight vectors required")
    if initial.shape != (batch, width, rates.numel()):
        raise ValueError("initial state must have shape [B,W,M]")
    if isinstance(dt, bool):
        raise ValueError("duration cannot be bool")
    if isinstance(dt, torch.Tensor):
        if dt.dtype != torch.float64 or dt.device != drive.device:
            raise ValueError("duration must use the same F64 device")
        duration = dt
    elif isinstance(dt, Real):
        duration = torch.as_tensor(dt, dtype=drive.dtype, device=drive.device)
    else:
        raise TypeError("duration must be a real scalar or F64 tensor")
    if duration.ndim > 1 or (duration.ndim == 1 and duration.shape != (length,)):
        raise ValueError("duration must be scalar or [T]")
    if any(not bool(torch.isfinite(x).all()) for x in (*tensors, duration)):
        raise ValueError("finite inputs required")
    if bool((rates <= 0).any()) or bool((duration <= 0).any()):
        raise ValueError("strictly positive rates and durations required")
    if not bool(torch.isfinite(duration.max() * rates.max())):
        raise ValueError("rate-duration products exceed F64 range")

    state, outputs = initial, []
    if duration.ndim == 0:
        decay = torch.exp(-rates * duration)
        gain = -torch.expm1(-rates * duration) / rates
    for index in range(length):
        if duration.ndim == 1:
            decay = torch.exp(-rates * duration[index])
            gain = -torch.expm1(-rates * duration[index]) / rates
        state = state * decay + drive[:, index, :, None] * gain
        outputs.append((state * weights).sum(dim=-1))
    output = torch.stack(outputs, dim=1)
    if not bool(torch.isfinite(output).all() and torch.isfinite(state).all()):
        raise ArithmeticError("state or output exceeds F64 range")
    return output, state
