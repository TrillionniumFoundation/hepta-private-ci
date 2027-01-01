"""Bounded learned initial states for the pinned HCSNStem state interface.

SOURCE ONLY. Caller freezes source/checkpoints and owns RNG/resource policy.
This adapter preserves gradients; it grants no runtime or learning authority.
"""
import torch
from torch import nn


MARGIN = 1.0 / 16.0
AMPLITUDE = 7.0 / 8.0
UPSTREAM_SHA256 = "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3"


class BoundedInitialConditioner(nn.Module):
    """Ordered masked embeddings -> bounded (b0, ready0) pairs per layer."""

    def __init__(self, width, layers, steps, *, initialization):
        super().__init__()
        if type(width) is not int or not 1 <= width <= 256:
            raise ValueError("width must be an integer in [1, 256]")
        if type(layers) is not int or not 1 <= layers <= 8:
            raise ValueError("layers must be an integer in [1, 8]")
        if type(steps) is not int or not 1 <= steps <= 64:
            raise ValueError("steps must be an integer in [1, 64]")
        if initialization not in ("legacy_half", "torch_default"):
            raise ValueError("declare initialization")
        self.width = width
        self.layers = layers
        self.steps = steps
        self.initialization = initialization
        self.head = nn.Linear(
            steps * width, 2 * layers * width, bias=True,
            device="cpu", dtype=torch.float64,
        )
        if initialization == "legacy_half":
            # Initialization touches only this new module. No original checkpoint.
            nn.init.zeros_(self.head.weight)
            nn.init.zeros_(self.head.bias)

    def forward(self, embedded, valid_mask):
        if not isinstance(embedded, torch.Tensor):
            raise TypeError("embedded must be a Tensor")
        if embedded.device.type != "cpu" or embedded.dtype != torch.float64:
            raise ValueError("CPU float64 embeddings required")
        if embedded.ndim != 3:
            raise ValueError("embeddings must be [B, T, width]")
        batch, steps, width = embedded.shape
        if not 1 <= batch <= 8 or steps != self.steps or width != self.width:
            raise ValueError("bounded embedding shape")
        if (not isinstance(valid_mask, torch.Tensor)
                or valid_mask.dtype != torch.bool
                or valid_mask.device.type != "cpu"
                or tuple(valid_mask.shape) != (batch, steps)):
            raise ValueError("CPU boolean validity mask must be [B, T]")
        if not bool(torch.isfinite(embedded).all()):
            raise ValueError("non-finite embedding")
        if any(p.device.type != "cpu" or p.dtype != torch.float64
               for p in self.parameters()):
            raise ValueError("conditioner parameters must remain CPU float64")
        counts = valid_mask.sum(dim=1)
        if bool((counts == 0).any()):
            raise ValueError("each example needs a valid event")
        weights = valid_mask.to(dtype=embedded.dtype)
        context = (embedded * weights[..., None]).reshape(batch, steps * width)
        logits = self.head(context)
        if not bool(torch.isfinite(logits).all()):
            raise ArithmeticError("non-finite initial-state logits")
        flat_state = MARGIN + AMPLITUDE * torch.sigmoid(logits)
        if not bool(torch.isfinite(flat_state).all()):
            raise ArithmeticError("non-finite initial state")
        if bool(((flat_state < MARGIN) | (flat_state > 1.0 - MARGIN)).any()):
            raise ArithmeticError("initial-state range")
        shaped = flat_state.reshape(batch, self.layers, 2, self.width)
        state = tuple((shaped[:, i, 0], shaped[:, i, 1])
                      for i in range(self.layers))
        return {
            "state": state,
            "embedding": embedded,
            "ordered_context": context,
            "logits": logits,
            "flat_state": flat_state,
            "valid_counts": counts,
        }


def conditioned_stem_forward(stem, conditioner, inputs, valid_mask, *,
                             conditioning_mode, return_edit_cache=False):
    """Call the existing public state interface without replacing the scan.

    The first projection supplies the initializer. The existing stem projects
    the generation stream again; both projections must be counted.
    initial_only supplies a fixed zero generation stream of the declared shape.
    initial_and_stream also supplies the original context stream to dynamics.
    valid_mask affects initializer encoding only. Output readout/length semantics belong to
    the frozen modality wrapper and must not silently change between modes.
    """
    if conditioning_mode not in ("initial_only", "initial_and_stream"):
        raise ValueError("declare conditioning mode")
    if not isinstance(conditioner, BoundedInitialConditioner):
        raise TypeError("bounded conditioner required")
    if not isinstance(inputs, torch.Tensor) or inputs.ndim != 3:
        raise ValueError("inputs must be a three-dimensional Tensor")
    if inputs.device.type != "cpu" or inputs.dtype != torch.float64:
        raise ValueError("CPU float64 inputs required")
    if (stem.config.width != conditioner.width
            or stem.config.layers != conditioner.layers
            or inputs.shape[-1] != stem.config.input_dim
            or inputs.shape[1] != conditioner.steps):
        raise ValueError("stem and initial-state dimensions differ")
    if any(p.device.type != 'cpu' or p.dtype != torch.float64
           for p in stem.parameters()):
        raise ValueError('stem parameters must remain CPU float64')
    if any(p.device.type != "cpu" or p.dtype != torch.float64
           for p in conditioner.parameters()):
        raise ValueError("conditioner parameters must remain CPU float64")
    # Validate caller-owned inputs before invoking either learned projection.
    if (not 1 <= inputs.shape[0] <= 8 or not 1 <= inputs.shape[1] <= 64
            or not bool(torch.isfinite(inputs).all())):
        raise ValueError("bounded finite inputs required")
    if (not isinstance(valid_mask, torch.Tensor)
            or valid_mask.dtype != torch.bool
            or valid_mask.device.type != "cpu"
            or tuple(valid_mask.shape) != tuple(inputs.shape[:2])
            or bool((valid_mask.sum(dim=1) == 0).any())):
        raise ValueError("validity mask before learned projections")
    embedded = stem.input_projection(inputs)
    initial = conditioner(embedded, valid_mask)
    generation = (torch.zeros_like(inputs, requires_grad=False)
                  if conditioning_mode == "initial_only" else inputs)
    output = stem(
        generation, state=initial["state"], return_edit_cache=return_edit_cache,
        scan_mode="sequential",
    )
    return {"stem_output": output, "initial": initial,
            "conditioning_mode": conditioning_mode,
            "zero_query_stream": conditioning_mode == "initial_only"}
