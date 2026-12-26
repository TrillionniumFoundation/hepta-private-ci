"""NumPy adapter for the frozen paired-probability target geometry."""
import importlib.util
import math
from pathlib import Path

import numpy as np

from strict_output import matrix

_source = Path(__file__).resolve().parents[1]/"probability_write_20261225/polytope.py"
_spec = importlib.util.spec_from_file_location("strict_output_frozen_polytope", _source)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
RowWedge = _module.RowWedge


def paired(value):
    """Orthogonal involution: paired sums/differences <-> original classes."""
    value = matrix(value, "paired transform input")
    if value.shape[1] % 2:
        raise ValueError("even class count required")
    left, right = np.split(value, 2, axis=1)
    return matrix(np.concatenate((left+right, left-right), axis=1)/math.sqrt(2.),
                  "paired transform output")


class ProbabilityTargets:
    """Residual targets; interval endpoints are absolute paired coordinates.

    Construction/projection/linear-oracle cost belongs to editing cost. Inputs
    contain support predictions and interval codes, never query labels.
    """
    def __init__(self, base_class, absolute_paired_lo, absolute_paired_hi):
        self.base = matrix(base_class, "base class predictions").copy()
        lo = matrix(absolute_paired_lo, "absolute paired lower", self.base.shape)
        hi = matrix(absolute_paired_hi, "absolute paired upper", self.base.shape)
        self.rows = [RowWedge(l, h, 1/math.sqrt(2.)) for l, h in zip(lo, hi)]
        self.base.setflags(write=False)

    def project(self, residual):
        value = paired(self.base+matrix(residual, "target residual", self.base.shape))
        absolute = np.array([r.project(v) for r, v in zip(self.rows, value)], dtype=np.float64)
        out = paired(absolute)-self.base
        self.check(out)
        return out

    def linear(self, cost):
        value = paired(matrix(cost, "linear target cost", self.base.shape))
        absolute = np.array([r.linear(v) for r, v in zip(self.rows, value)], dtype=np.float64)
        out = paired(absolute)-self.base
        self.check(out)
        return out

    def check(self, residual):
        value = paired(self.base+matrix(residual, "target residual", self.base.shape))
        return max((r.check(v) for r, v in zip(self.rows, value)), default=0.)
