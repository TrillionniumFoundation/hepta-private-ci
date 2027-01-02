"""Fixed-depth Gamma observation control with the original M9 unit-step objective."""
from .entry import solve_fixed
from .profile import HistoryControlResult

__all__ = ("solve_fixed", "HistoryControlResult")
