"""Versioned I/S quality targets; original online dispatch is unchanged.

Core imports require only the frozen four_contract and the Python standard
library. Actual capture/controller submodules require the original Torch stack.
"""
from .quality_contract import (
    PURPOSE, QualityEvidence, read_evidence, score_pair, terminal_debit_ticks,
)

__all__ = (
    "PURPOSE", "QualityEvidence", "read_evidence", "score_pair", "terminal_debit_ticks",
)
