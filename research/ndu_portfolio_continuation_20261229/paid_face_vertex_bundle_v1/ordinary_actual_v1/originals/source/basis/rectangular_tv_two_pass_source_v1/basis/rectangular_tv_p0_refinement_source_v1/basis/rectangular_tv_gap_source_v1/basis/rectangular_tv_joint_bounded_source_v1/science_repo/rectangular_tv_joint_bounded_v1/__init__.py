"""Fixed-graph rectangular TV lower bound paired with one feasible fixed P0."""
from .contract import VERSION, Bound, Progress, RowSet
from .lower import bound

__all__ = ["VERSION", "Bound", "Progress", "RowSet", "bound"]
