"""Prospective frozen dense field; no fitting, model mutation, or token lookup."""
import numpy as np


class DenseLocalParameterField:
    def __init__(self, centers, radii2, coefficients):
        c, r, v = map(np.asarray, (centers, radii2, coefficients))
        if (c.dtype != np.float32 or c.ndim != 2 or c.shape[1] != 128
                or r.dtype != np.float64 or r.shape != (len(c),)
                or v.dtype != np.float64 or v.ndim != 2
                or v.shape[0] != len(c) or v.shape[1] < 2
                or not np.isfinite(c).all() or not np.isfinite(r).all()
                or not np.isfinite(v).all() or not np.all(r > 0)):
            raise ValueError("finite F32 centers, F64 radii and full-vocabulary coefficients required")
        self.centers = c.astype(np.float64)
        self.radii2 = r.copy()
        self.coefficients = v.copy()
        self.norms2 = np.sum(self.centers*self.centers, axis=1, dtype=np.float64)
        if not np.all(self.norms2 > 0):
            raise ValueError("nonzero centers required")
        for x in (self.centers, self.radii2, self.coefficients, self.norms2):
            x.setflags(write=False)

    def coordinates(self, hidden):
        h = np.asarray(hidden)
        if h.dtype != np.float32:
            raise ValueError("the proved runtime contract requires F32 hidden states")
        if h.ndim == 1:
            h = h[None, :]
        if h.ndim != 2 or h.shape[1] != 128 or not np.isfinite(h).all():
            raise ValueError("finite F32 hidden matrix required")
        h = h.astype(np.float64)
        difference = h[:, None, :]-self.centers[None, :, :]
        distance2 = np.sum(difference*difference, axis=2, dtype=np.float64)
        active = distance2 < self.radii2[None, :]
        if np.any(np.sum(active, axis=1) > 1):
            raise ArithmeticError("multiple active cells violate the frozen support contract")
        gates = np.where(active, (1-distance2/self.radii2[None, :])**2, 0.)
        dots = np.sum(h[:, None, :]*self.centers[None, :, :],
                      axis=2, dtype=np.float64)
        ratios = dots/self.norms2[None, :]
        gain = gates*ratios
        if not np.isfinite(gain).all() or np.any(gain[active] < 0):
            raise FloatingPointError("invalid gain under the proved contract")
        return active, gates, gain, distance2

    def apply(self, hidden, parent_logits):
        logits = np.asarray(parent_logits)
        if (logits.dtype != np.float32 or logits.ndim != 2
                or logits.shape[1] != self.coefficients.shape[1]
                or not np.isfinite(logits).all()):
            raise ValueError("finite full-vocabulary F32 parent logits required")
        active, gates, gain, distance2 = self.coordinates(hidden)
        if len(active) != len(logits):
            raise ValueError("hidden and logits batch sizes differ")
        info = {"active": active, "gates": gates, "gain": gain,
                "distances2": distance2}
        if not active.any():
            return logits, info
        rows, cells = np.nonzero(active)
        correction = gain[rows, cells, None]*self.coefficients[cells]
        if not np.isfinite(correction).all():
            raise FloatingPointError("nonfinite dense correction")
        output = logits.copy()
        installed = (logits[rows].astype(np.float64)+correction).astype(np.float32)
        if not np.isfinite(installed).all():
            raise FloatingPointError("nonfinite F32 dense output")
        output[rows] = installed
        zero = ~active.any(axis=1)
        if not np.array_equal(output[zero].view(np.uint32), logits[zero].view(np.uint32)):
            raise AssertionError("zero-gate rows changed")
        return output, info
