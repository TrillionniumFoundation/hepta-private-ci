"""Six-slot associative HCSN. No raw media, retraining or C extension required for inference."""

from itertools import permutations
import json
from pathlib import Path

import torch
from torch import nn
from roll_phase import run


class AVBoundaryMemory(nn.Module):
    """Read aligned groups, route continuous values, write twice and hold.

    Use .prepare once on the raw outputs of media.speech and media.visual.
    Inputs to forward are their normalized (batch, 6, 8, d) arrays with d=36 and 32.
    Values have shape (batch,6,8) in [-1,1]. Supply +/-1 for the binary code experiments.
    Current noise has shape (batch,8+delay,6,8). First four frames write old values,
    next four overwrite with new, then all inputs except the disturbance are zero.
    """

    _field_file = "roll_field.json"
    _family = "raw"

    def __init__(self, root=None):
        super().__init__()
        root = Path(root) if root is not None else Path(__file__).resolve().parent
        field = json.loads((root / self._field_file).read_text())
        stats = json.loads((root / "roll_view_stats.json").read_text())
        if field["name"] != self._family or stats["source"] != field["source"]:
            raise ValueError("mismatched input transforms or weight family")
        w = torch.tensor(field["matrix"], dtype=torch.float64)
        if w.shape != (36, 32) or not torch.isfinite(w).all():
            raise ValueError("expected a finite 36 by 32 matrix")
        self.weight = nn.Parameter(w)
        for k, n in (("audio", 36), ("motion", 32)):
            info = stats["views"][k]
            t = torch.tensor([info["mean"], info["sd"]], dtype=w.dtype)
            if (
                t.shape != (2, n)
                or not torch.isfinite(t).all()
                or (t[1] < 0).any()
                or not (t[1] > 1e-6).any()
            ):
                raise ValueError("normalization")
            self.register_buffer(k + "_stats", t)
            scale = float(info["scale"])
            if not 0 < scale < float("inf"):
                raise ValueError("invalid feature scale")
            setattr(self, k + "_factor", scale)
        eye = torch.eye(6, dtype=w.dtype)
        self.register_buffer("orders", eye[list_tensor()].reshape(-1, 36), persistent=False)

    def prepare(self, audio, motion):
        """Match the stored training statistics and FP32 input features on the FP64 reference."""
        out = []
        for k, v in (("audio", audio), ("motion", motion)):
            mu, sd = getattr(self, k + "_stats")
            if v.ndim != 4 or v.shape[1:] != (6, 8, len(mu)) or not torch.isfinite(v).all():
                raise ValueError("raw features must be finite groups of six")
            u = ((v.to(mu) - mu) / sd.clamp_min(1e-6)).clamp(-5.0, 5.0) * (sd > 1e-6)
            out.append((u * getattr(self, k + "_factor")).float().to(mu))
        return tuple(out)

    def _keys(self, x):
        return x

    def matrix(self, audio, motion):
        if (
            not audio.ndim == motion.ndim == 4
            or audio.shape[1:] != (6, 8, 36)
            or motion.shape != (len(audio), 6, 8, 32)
            or len(audio) < 1
        ):
            raise ValueError("pair shape")
        if not torch.isfinite(audio).all() or not torch.isfinite(motion).all():
            raise ValueError("nonfinite features")
        a = self._keys(audio.to(self.weight))
        v = self._keys(motion.to(self.weight))
        a, v = a - a.mean(1, keepdim=True), v - v.mean(1, keepdim=True)
        s = ((a @ self.weight).flatten(2) @ v.flatten(2).transpose(1, 2)) / 8
        if not torch.isfinite(s).all():
            raise ValueError("nonfinite scores")
        return s

    def route(self, audio, motion, direction="V_to_A", power=64):
        if direction not in ("V_to_A", "A_to_V") or power not in (1, 4, 16, 64):
            raise ValueError("routing configuration")
        z = self.matrix(audio, motion).flatten(1) @ self.orders.T
        p = (z.softmax(-1) @ self.orders).view(-1, 6, 6)
        if direction == "A_to_V":
            p = p.transpose(1, 2)
        if power != 1:
            u = p.double().pow(power)
            p = (u / u.sum(-1, keepdim=True)).to(z)
        return p

    @staticmethod
    def drive(p, values):
        if (
            values.shape != (len(p), 6, 8)
            or not torch.isfinite(values).all()
            or values.abs().max() > 1
        ):
            raise ValueError("six finite eight-component values required in [-1,1]")
        return 7 * torch.tanh(10 * (p @ values.to(p)))

    @staticmethod
    def advance(current, state=None):
        if current.ndim != 4 or current.shape[2:] != (6, 8):
            raise ValueError("currents have batch, time, slot and bit axes")
        m, z, trace = run(current.flatten(2), state, gain=9.0)
        return m.unflatten(2, (6, 8)), z, trace[..., 1].unflatten(2, (6, 8))

    def forward(self, audio, motion, old, new, noise, *, direction="V_to_A", power=64, chunk=64):
        if (
            noise.ndim != 4
            or noise.shape[0] != len(audio)
            or noise.shape[1] < 8
            or noise.shape[2:] != (6, 8)
            or not torch.isfinite(noise).all()
            or not isinstance(chunk, int)
            or chunk < 1
        ):
            raise ValueError("need two four-frame writes and a positive chunk")
        p = self.route(audio, motion, direction, power)
        a, b = (self.drive(p, s) for s in (old, new))
        writes = torch.cat([x[:, None].expand(-1, 4, -1, -1) for x in (a, b)], 1)
        m, z, j = self.advance(writes + noise[:, :8].to(p))
        for start in range(8, noise.shape[1], chunk):
            m, z, j = self.advance(noise[:, start : start + chunk].to(p), z)
        return m[:, -1], z, j[:, -1]


def list_tensor():
    return torch.tensor(list(permutations(range(6))), dtype=torch.long)
