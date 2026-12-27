"""Finite positive Gaussian drift games, with fixed controls and explicit fees.

An expectation callback supplies mathematical Gaussian expectations. Finite
samples are not promoted to exact integration. This is a new reference profile.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Parameters:
    h: float
    sigma: float
    nu: float
    rho: float
    kappa: float
    cost_rate: float

    def validate(self):
        values = (self.h, self.sigma, self.nu, self.rho, self.kappa, self.cost_rate)
        if not all(math.isfinite(v) for v in values):
            raise ValueError("nonfinite parameter")
        if self.h <= 0 or min(self.nu, self.rho, self.kappa, self.cost_rate) < 0:
            raise ValueError("invalid time or dissipative coefficient")


def symmetric_grid(radius, count):
    if not (math.isfinite(radius) and radius > 0):
        raise ValueError("positive finite radius required")
    if not isinstance(count, int) or count < 3 or count % 2 != 1:
        raise ValueError("odd grid count >= 3 required")
    mid = (count - 1) // 2
    return tuple(radius * (i - mid) / mid for i in range(count))


def inverse_dissipation(score, p):
    def forward(y):
        return y + p.h * (p.rho * y + p.kappa * y ** 3)
    lower, upper = -4.0, 4.0
    if not math.isfinite(score) or not forward(lower) <= score <= forward(upper):
        raise ValueError("score outside fixed [-4,4] root bracket")
    for _ in range(64):
        middle = (lower + upper) / 2.0
        if forward(middle) < score:
            lower = middle
        else:
            upper = middle
    y = (lower + upper) / 2.0
    return y, forward(y) - score, 1.0 + p.h * (p.rho + 3.0 * p.kappa * y * y)


def soft_max(values, temperature):
    if temperature <= 0 or not math.isfinite(temperature):
        raise ValueError("positive algorithmic temperature required")
    shift = max(values)
    weights = [math.exp((value - shift) / temperature) for value in values]
    total = math.fsum(weights)
    return shift + temperature * math.log(total), tuple(w / total for w in weights)


def evaluate_expectations(q, a_grid, b_grid, p):
    """The Jacobian is with respect to q, not covariance or adaptive controls."""
    p.validate()
    if len(q) != len(b_grid) or min(len(a_grid), len(b_grid)) < 2:
        raise ValueError("grid/expectation shape mismatch")
    if not all(math.isfinite(v) for v in (*q, *a_grid, *b_grid)):
        raise ValueError("nonfinite game input")
    ta = p.h ** 2 / (100.0 * math.log(len(a_grid)))
    tb = p.h ** 2 / (100.0 * math.log(len(b_grid)))
    hard_rows, soft_rows, conditional_weights, best_bs = [], [], [], []
    for a in a_grid:
        H = -p.nu * math.tanh(a) ** 2
        energies = tuple(value + p.h * (H - b * a) for value, b in zip(q, b_grid))
        j = max(range(len(energies)), key=energies.__getitem__)
        hard_rows.append(energies[j])
        best_bs.append(j)
        sm, weights = soft_max(energies, tb)
        soft_rows.append(sm)
        conditional_weights.append(weights)
    i = min(range(len(a_grid)), key=hard_rows.__getitem__)
    hard_score = hard_rows[i]
    negative_soft_score, outer_weights = soft_max(tuple(-v for v in soft_rows), ta)
    soft_score = -negative_soft_score
    gradient = tuple(math.fsum(pa * conditional_weights[k][j]
                              for k, pa in enumerate(outer_weights)) for j in range(len(b_grid)))
    hy, hr, hs = inverse_dissipation(hard_score, p)
    sy, sr, ss = inverse_dissipation(soft_score, p)
    output_gradient = tuple(v / ss for v in gradient)
    return {"hard_score": hard_score, "soft_score": soft_score,
            "hard_output": hy - p.h * p.cost_rate, "soft_output": sy - p.h * p.cost_rate,
            "hard_root_residual": hr, "soft_root_residual": sr,
            "hard_root_slope": hs, "soft_root_slope": ss,
            "active_a_index": i, "active_b_index": best_bs[i],
            "active_a": a_grid[i], "active_b": b_grid[best_bs[i]],
            "temperature_a": ta, "temperature_b": tb,
            "soft_minus_hard_score": soft_score - hard_score,
            "score_smoothing_error_bound": p.h ** 2 / 100.0,
            "gradient_score": gradient, "gradient_output": output_gradient,
            "gradient_score_sum": math.fsum(gradient),
            "gradient_output_sum": math.fsum(output_gradient),
            "finite_a_count": len(a_grid), "finite_b_count": len(b_grid),
            "payoff_entries": len(a_grid) * len(b_grid)}


def evaluate(expectation, x, a_grid, b_grid, p):
    """Evaluate each positive expectation once; reuse it for every a."""
    p.validate()
    variance = p.h * p.sigma ** 2
    q = tuple(expectation(x + p.h * p.sigma * b, variance) for b in b_grid)
    result = evaluate_expectations(q, a_grid, b_grid, p)
    result["expectations"] = q
    result["gaussian_expectation_evaluations"] = len(q)
    return result
