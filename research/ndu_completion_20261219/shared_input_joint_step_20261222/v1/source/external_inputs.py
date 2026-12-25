"""Explicit bounded external feature; the original solver remains unchanged."""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import step_math as sm

DECLARED_INPUTS = (("negative", "-1", "1/3", 3),
                   ("half", "1/2", "1/3", 3),
                   ("default", "1", "1/3", 3))
INITIAL_THETA = (.35, .1, -.15, .4, .2, .5, -.1)
MAX_ITERATIONS = 3


@dataclass(frozen=True)
class Context:
    name: str
    feature: F
    weight: F
    budget: int

    def __post_init__(self):
        sm.require(type(self.name) is str and self.name.isascii() and
                   self.name.replace("_", "a").isalnum(), "safe_public_input_id")
        sm.require(type(self.feature) is F and -1 <= self.feature <= 1,
                   "bounded_exact_external_feature")
        sm.require(type(self.weight) is F and self.weight > 0, "positive_fixed_weight")
        sm.require(type(self.budget) is int and 0 <= self.budget <= 3,
                   "original_budget_domain")

    @property
    def diagonal(self):
        return (self.feature,) + (F(1),) * 6

    @property
    def operator_norm_squared(self):
        return max(abs(a) for a in self.diagonal) ** 2

    def map_theta(self, shared):
        old = tuple(float(v) for v in shared)
        sm.require(len(old) == 7 and all(math.isfinite(v) for v in old),
                   "seven_finite_shared_parameters")
        target = F.from_float(old[0]) * self.feature
        # Feature 1 preserves the original entry, including a signed zero.
        first = old[0] if self.feature == 1 else float(target)
        sm.require(math.isfinite(first) and F.from_float(first) == target,
                   "exact_binary64_input_mapping_required")
        local = (first,) + old[1:]
        sm.require(all(local[i].hex() == old[i].hex() for i in range(1, 7)),
                   "input_only_changes_encoder_coordinate")
        return local

    def local_radius(self, shared_radius):
        radius = sm.rational(shared_radius)
        sm.require(radius > 0, "positive_shared_radius")
        # For this diagonal map its infinity norm and spectral norm coincide.
        return max(abs(a) for a in self.diagonal) * radius

    def verify_image(self, old_shared, new_shared, radius):
        before, after = self.map_theta(old_shared), self.map_theta(new_shared)
        local_radius = self.local_radius(radius)
        for i, a in enumerate(self.diagonal):
            actual = F.from_float(after[i]) - F.from_float(before[i])
            expected = a * (F.from_float(float(new_shared[i])) -
                            F.from_float(float(old_shared[i])))
            sm.require(actual == expected and abs(actual) <= local_radius,
                       "stored_affine_image_inside_common_domain")
        return before, after

    def pullback(self, local_gradient, local_intervals, local_bound):
        g, eps = sm.gradient_errors(local_gradient, local_intervals)
        diagonal = self.diagonal
        shared_g = tuple(a * v for a, v in zip(diagonal, g))
        shared_eps = tuple(abs(a) * e for a, e in zip(diagonal, eps))
        intervals = tuple((min(a * v.lower(), a * v.upper()),
                           max(a * v.lower(), a * v.upper()))
                          for a, v in zip(diagonal, local_intervals))
        for v, e, (lo, hi) in zip(shared_g, shared_eps, intervals):
            sm.require(v - e <= lo <= hi <= v + e, "shared_coordinate_error")
        sm.require(local_bound.L >= 0, "nonnegative_local_curvature")
        return dict(gradient=shared_g, epsilon=shared_eps, intervals=intervals,
                    local_gradient=g, local_epsilon=eps,
                    curvature=self.operator_norm_squared * local_bound.L,
                    operator_norm_squared=self.operator_norm_squared,
                    local_curvature=local_bound.L)

    def record(self):
        return dict(name=self.name, feature=self.feature, weight=self.weight,
                    budget=self.budget, diagonal=self.diagonal,
                    operator_norm_squared=self.operator_norm_squared)


def declared_contexts():
    contexts = tuple(Context(name, F(feature), F(weight), budget)
                     for name, feature, weight, budget in DECLARED_INPUTS)
    sm.require(sum((c.weight for c in contexts), F(0)) == 1, "fixed_mean_weights")
    sm.require(len({c.name for c in contexts}) == len(contexts), "unique_public_input_ids")
    return contexts
