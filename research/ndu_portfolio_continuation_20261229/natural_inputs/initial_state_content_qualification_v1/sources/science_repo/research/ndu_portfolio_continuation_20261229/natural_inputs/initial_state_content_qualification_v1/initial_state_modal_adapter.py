"""Original image/speech readouts with a separately owned learned HCSN initial state.

Source candidate only. The caller pins upstream modules/checkpoints and owns
initialization, execution admission, counters, snapshots, and gradient checks.
"""
import torch
from torch import nn

from initial_state_conditioner import (
    BoundedInitialConditioner, conditioned_stem_forward,
)


class InitialStateModalAdapter(nn.Module):
    """Preserve the original state-only decoder and explicit conditioning mode."""

    def __init__(self, model, conditioner, *, kind, conditioning_mode):
        super().__init__()
        if kind not in ("image", "speech"):
            raise ValueError("declare image or speech")
        if conditioning_mode not in ("initial_only", "initial_and_stream"):
            raise ValueError("declare conditioning mode")
        if not isinstance(model, nn.Module):
            raise TypeError("original model must be an nn.Module")
        if not isinstance(conditioner, BoundedInitialConditioner):
            raise TypeError("bounded initial conditioner required")
        steps, channels = (28, 28) if kind == "image" else (64, 64)
        config = model.stem.config
        if (config.width, config.layers, config.input_dim) != (32, 2, channels):
            raise ValueError("pinned original modality architecture")
        if (conditioner.width, conditioner.layers, conditioner.steps) != (32, 2, steps):
            raise ValueError("conditioner must match the original modality profile")
        self.model = model
        self.conditioner = conditioner
        self.kind = kind
        self.conditioning_mode = conditioning_mode

    def _inputs(self, value, lengths):
        if not isinstance(value, torch.Tensor):
            raise TypeError("content must be a Tensor")
        if value.device.type != "cpu" or value.dtype != torch.float64:
            raise ValueError("CPU float64 content required")
        shape = (28, 28) if self.kind == "image" else (4096,)
        if (value.ndim != len(shape) + 1 or tuple(value.shape[1:]) != shape
                or not 1 <= value.shape[0] <= 8):
            raise ValueError("bounded original content shape")
        if not bool(torch.isfinite(value).all()):
            raise ValueError("finite original content required")
        if any(p.device.type != "cpu" or p.dtype != torch.float64
               for p in self.parameters()):
            raise ValueError("all model and conditioner parameters must be CPU float64")
        if self.kind == "image":
            if lengths is not None:
                raise ValueError("image profile has no lengths")
            mask = torch.ones(value.shape[:2], device="cpu", dtype=torch.bool)
            return value, mask, None
        if (not isinstance(lengths, torch.Tensor) or lengths.device.type != "cpu"
                or lengths.dtype != torch.int64
                or tuple(lengths.shape) != (value.shape[0],)
                or not bool(((lengths > 0) & (lengths <= 4096)).all())):
            raise ValueError("CPU int64 valid PCM lengths in [1,4096] required")
        samples = torch.arange(4096, device="cpu")[None, :] < lengths[:, None]
        frames = torch.arange(64, device="cpu")[None, :] * 64 < lengths[:, None]
        masked = value * samples
        last = torch.div(lengths - 1, 64, rounding_mode="floor")
        return masked.reshape(-1, 64, 64), frames, last

    def forward(self, value, lengths=None):
        inputs, valid_frames, last = self._inputs(value, lengths)
        routed = conditioned_stem_forward(
            self.model.stem, self.conditioner, inputs, valid_frames,
            conditioning_mode=self.conditioning_mode, return_edit_cache=True,
        )
        output = routed["stem_output"]
        if self.kind == "image":
            states = [tensor for pair in output["state"] for tensor in pair]
        else:
            blocks = output["cache"]["blocks"]
            if not isinstance(blocks, dict) or set(blocks) != {0, 1}:
                raise ValueError("pinned per-layer causal state cache required")
            batch = torch.arange(value.shape[0], device="cpu")
            states = [blocks[layer][key][batch, last]
                      for layer in range(2) for key in ("b", "ready")]
        latent = torch.cat(states, dim=-1)
        # Call the original decode method. Neither raw content nor lengths is
        # passed to its decoder; the speech readout time remains a condition.
        reconstruction = self.model.decode(latent)
        return {
            "reconstruction": reconstruction,
            "latent": latent,
            "states": states,
            "initial": routed["initial"],
            "valid_frames": valid_frames,
            "last_valid_indices": last,
            "conditioning_mode": self.conditioning_mode,
            "zero_query_stream_declared": routed["zero_query_stream"],
            "cache": output["cache"],
        }
