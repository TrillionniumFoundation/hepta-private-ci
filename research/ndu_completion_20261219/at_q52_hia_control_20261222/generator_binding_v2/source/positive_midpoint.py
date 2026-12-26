"""SOURCE ONLY: reserve one cell per positive binary64 weight, then midpoint remainder."""
from bisect import bisect_right
import math

MAX_GRID = 1 << 52
MAX_CLASSES = 10
MASS_TOL_DENOMINATOR = 5_000_000_000_000
SCHEMA = "hepta.positive-support-midpoint.binary64-ratio.v1"


def require(condition, code):
    if not condition:
        raise ValueError(code)


def compile_positive_midpoint(probability, grid_size=MAX_GRID):
