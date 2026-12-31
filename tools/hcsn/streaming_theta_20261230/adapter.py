"""Explicit experimental opt-in to streaming memory in the frozen full model."""

import hashlib
from pathlib import Path

from .memory import streaming_memory

UPSTREAM_PATH = Path(__file__).resolve().parents[1] / "integrated_operator_20261229_r2/model.py"
UPSTREAM_SHA256 = "ea541d6f86582b2484487cbc3326b5262bb4c95228a4d1313e95214715c9d239"
if hashlib.sha256(UPSTREAM_PATH.read_bytes()).hexdigest() != UPSTREAM_SHA256:
    raise ImportError("StreamingIntegratedHX requires the frozen integrated r2 model")

from ..integrated_operator_20261229_r2.model import IntegratedHX as OriginalIntegratedHX


class StreamingIntegratedHX(OriginalIntegratedHX):
    """Same parameters, buffers, forward and training graph; streaming memory.

    Import this class explicitly for a new experiment. Existing runners retain
    their original class. The carried state is still (z, ready, mode_state),
    with an unweighted mode_state of shape [batch, width, modes]. The inherited
    opposed flow requires a uniform Python scalar dt. A state_dict does not
    serialize dt or fixed HX constants, just as in the original model.
    """

    def memory(self, drive, initial):
        return streaming_memory(drive, initial, self.rates, self.weights, self.dt)
