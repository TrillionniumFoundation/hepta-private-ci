"""Pure local affine equations. The membership test has no action output."""
from time import perf_counter_ns as wall

from .......data import require
from ..retain.algebra import equations, residual


class Gate:
    def __init__(self, model):
        self.model = model
        self.rows = equations(model)

    def permits_original(self, model, code, stats):
        require(model is self.model and 0 <= code < 256, "specific local snapshot")
        start = wall()
        yes = residual(self.rows, code) == 0
        stats["filter_ns"] += wall()-start
        stats["decisions"] += 1
        stats["covered"] += int(yes)
        return yes
