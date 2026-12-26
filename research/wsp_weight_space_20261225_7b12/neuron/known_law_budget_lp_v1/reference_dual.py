"""Original qualified dual formula, copied verbatim for sparse-encoding qualification."""
from fractions import Fraction as F
GAMMA = F(1,4)

def dual_upper(problem, y, z, eta):
    """Exact residual correction for any finite y and nonnegative z."""
    assert len(y) == len(problem["D"]) and len(z) == 3 and all(v >= 0 for v in z)
    residual = [c - sum(row[j] * yi for row, yi in zip(problem["D"], y))
                - sum(row[j] * zi for row, zi in zip(problem["A"], z))
                for j, c in enumerate(problem["c"])]
    positive = max([F(0)] + residual)
    uncorrected = sum(v * yi for v, yi in zip(problem["nu"], y))
    uncorrected += sum(v * zi for v, zi in zip(problem["b"], z)) - GAMMA * eta
    upper = uncorrected + problem["occupancy_mass_bound"] * positive
    return {"upper": upper, "uncorrected": uncorrected, "max_positive_residual": positive}
