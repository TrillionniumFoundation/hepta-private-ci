"""Fixed 64 image + 64 speech empirical NDU value/derivative enclosures."""
from fractions import Fraction

from scalar_arithmetic import (divide_by_positive_interval, expand, interval_scale,
                               interval_sub, rational, require, sqrt_interval)
from scalar_moments import polynomial_at, validate_polynomial


class FixedSpeechObjective:
    def __init__(self, image_values, speech_polynomials, bounds, guard=None):
        require(len(image_values) == 64 and len(speech_polynomials) == 64,
                "fixed 128-point equal-weight law")
        self.image = tuple(map(rational, image_values))
        require(all(-Fraction(9, 4) <= x <= -Fraction(1, 4) for x in self.image),
                "original image Y constants in the fixed support")
        self.speech = tuple(speech_polynomials)
        for row in self.speech:
            validate_polynomial(row)
        require(bounds["degree"] == 25
                and bounds["beta"] == Fraction(3602879701896397, 36028797018963968),
                "fixed degree and actual stored binary64 beta")
        self.bounds, self.guard = bounds, guard

    def evaluate(self, k):
        x = rational(k)
        require(0 <= x <= 1, "predeclared common scalar domain")
        if self.guard is not None:
            self.guard()
        b = self.bounds
        ys = list(self.image)
        dys = [Fraction(0)] * 64
        for row in self.speech:
            y = polynomial_at(row["y_coefficients"], x)
            dy = polynomial_at(row["derivative_coefficients"], x)
            require(-Fraction(9, 4) - b["EY"] <= y <= -Fraction(1, 4) + b["EY"]
                    and abs(dy) <= b["DP"], "derived polynomial analytic range")
            ys.append(y)
            dys.append(dy)
        mu = sum(ys, Fraction(0)) / 128
        mu_derivative = sum(dys, Fraction(0)) / 128
        centered = tuple(y - mu for y in ys)
        variance = sum((v * v for v in centered), Fraction(0)) / 128
        require(0 <= variance <= (1 + b["EY"]) ** 2, "centered variance range")
        numerator = sum((v * dy for v, dy in zip(centered, dys)), Fraction(0)) / 128
        root = sqrt_interval(1 + variance)
        require(root[0] >= 1, "NDU denominator at least one")
        approximate_value = (mu - b["beta"] * (root[1] - 1),
                             mu - b["beta"] * (root[0] - 1))
        correction = interval_scale(divide_by_positive_interval(numerator, root), b["beta"])
        approximate_derivative = interval_sub((mu_derivative, mu_derivative), correction)
        return {"k": x,
                "value_interval": expand(approximate_value, b["EFvalue"]),
                "derivative_interval": expand(approximate_derivative, b["EFprime"]),
                "polynomial_value_interval": approximate_value,
                "polynomial_derivative_interval": approximate_derivative,
                "polynomial_mean": mu, "polynomial_variance": variance,
                "polynomial_derivative_numerator": numerator,
                "polynomial_sqrt_interval": root,
                "uniform_value_error": b["EFvalue"],
                "uniform_derivative_error": b["EFprime"]}
