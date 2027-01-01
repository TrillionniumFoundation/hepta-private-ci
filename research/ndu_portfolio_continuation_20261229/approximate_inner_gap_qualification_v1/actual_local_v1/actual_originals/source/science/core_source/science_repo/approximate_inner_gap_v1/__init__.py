"""Conditional exact simplex-gap arithmetic, version 1."""

from .contract import CallerScope, GapInput, GapResult, VertexRecord
from .kernel import compute_gap
from .wire import record_bytes
from .work import GapDeadline, GapError, GapWork

__all__ = ["CallerScope", "GapInput", "GapResult", "VertexRecord",
           "GapDeadline", "GapError", "GapWork", "compute_gap", "record_bytes"]
