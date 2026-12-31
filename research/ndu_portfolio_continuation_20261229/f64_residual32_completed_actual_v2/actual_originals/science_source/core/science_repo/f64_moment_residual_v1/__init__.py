"""Exact residual enclosures for supplied F64 words; no execution authority."""
from .arithmetic import ResidualDeadline, ResidualError, WorkReceipt
from .contract import CountAtomWords, Interval, ProfileWords, ResidualEnclosure, WordProblem
from .residual import enclose_residual

__all__ = ("CountAtomWords", "ProfileWords", "WordProblem", "Interval",
           "ResidualEnclosure", "WorkReceipt", "ResidualError", "ResidualDeadline",
           "enclose_residual")
