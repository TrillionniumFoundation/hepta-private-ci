"""A causal boundary-only encoder at both ends of the six-slot pairing problem."""

import torch
from av_boundary import AVBoundaryMemory
from roll_cell import run
from roll_audio import causal


class AVBipolarMemory(AVBoundaryMemory):
    _field_file = "roll_bipolar.json"
    _family = "bipolar_4"

    @staticmethod
    def encode_key(x, state=None):
        """x is batch x time x channel; state contains both polarities and filter history."""
        if (
            x.ndim != 3
            or min(x.shape) < 1
            or x.dtype not in (torch.float64, torch.float32)
            or not torch.isfinite(x).all()
        ):
            raise ValueError("finite FP64/FP32 key sequence")
        if state is None:
            pos, neg, h = None, None, None
        else:
            if len(state) != 3 or any(
                q.shape != (3, x.shape[0], x.shape[2])
                or q.device != x.device
                or q.dtype != x.dtype
                or not torch.isfinite(q).all()
                for q in state
            ):
                raise ValueError("invalid key state")
            pos, neg, h = state
            for z in (pos, neg):
                if z[0].abs().max() > 1 or z[1:].min() < 0 or z[1:].max() > 0.294:
                    raise ValueError("invalid boundary or refractory mass")
        x = x * 0.25
        y, pos = run(x, pos)
        z, neg = run(-x, neg)
        out, h = causal(0.5 * (y - z), h)
        return out * 4, (pos, neg, h)

    def _keys(self, x):
        return self.encode_key(x.flatten(0, 1))[0].reshape_as(x)
