"""Signed exact arithmetic for one complete, explicitly qualified mean Gram."""

from fractions import Fraction
import math
import re

import numpy as np

from certified_intervals import Interval
from history_model import rational, require


def exact_integer(value):
    require(type(value) is str, "Gram integers must be strings")
    result = int(value)
    require(str(result) == value, "Noncanonical Gram integer")
    return result


def integer_vector(values):
    require(
        all(isinstance(value, Fraction) for value in values),
        "Expected exact rational vector",
    )
    denominator = math.lcm(*(value.denominator for value in values))
    return [
        value.numerator * (denominator // value.denominator) for value in values
    ], denominator


def square_root_bounds(value, bits=192):
    require(value.hi >= 0, "Negative upper bound on a squared norm")
    low, high = max(Fraction(), value.lo), value.hi
    scale = 1 << bits
    a = math.isqrt((low.numerator * scale**2) // low.denominator)
    b = math.isqrt((high.numerator * scale**2) // high.denominator)
    if b * b * high.denominator != high.numerator * scale**2:
        b += 1
    require(
        Fraction(a, scale) ** 2 <= low and Fraction(b, scale) ** 2 >= high,
        "Directed square root enclosure failed",
    )
    return Interval(Fraction(a, scale), Fraction(b, scale))


class KernelBounds:
    def __init__(self, value):
        require(
            set(value)
            == {
                "schema",
                "labels",
                "denominator",
                "pairs",
                "feature_norm_squared_bound",
                "psd_contract",
            },
            "Unknown Gram declaration fields",
        )
        require(
            value["schema"] == "hepta.general-history-law.mean-gram.v1",
            "Gram schema differs",
        )
        self.labels = tuple(value["labels"])
        self.size = len(self.labels)
        require(
            self.size >= 2
            and len(set(self.labels)) == self.size
            and all(type(label) is str and label for label in self.labels),
            "Invalid complete Gram labels",
        )
        self.denominator = exact_integer(value["denominator"])
        require(self.denominator > 0, "Nonpositive kernel denominator")
        self.bound_square = rational(value["feature_norm_squared_bound"])
        require(self.bound_square > 0, "Nonpositive feature bound")
        count = self.size * (self.size + 1) // 2
        require(len(value["pairs"]) == count, "Incomplete upper-triangle Gram")
        self.low = [[0] * self.size for _ in range(self.size)]
        self.high = [[0] * self.size for _ in range(self.size)]
        order = ((i, j) for i in range(self.size) for j in range(i, self.size))
        for row, (i, j) in zip(value["pairs"], order):
            require(
                set(row) == {"left", "right", "lower", "upper"}
                and type(row["left"]) is int
                and type(row["right"]) is int
                and (row["left"], row["right"]) == (i, j),
                "Gram pair order differs",
            )
            low, high = exact_integer(row["lower"]), exact_integer(row["upper"])
            require(
                -self.bound_square
                <= Fraction(low, self.denominator)
                <= Fraction(high, self.denominator)
                <= self.bound_square,
                "Kernel interval violates the declared feature bound",
            )
            if i == j:
                require(low >= 0, "Negative squared feature norm lower bound")
            self.low[i][j] = self.low[j][i] = low
            self.high[i][j] = self.high[j][i] = high
        contract = value["psd_contract"]
        require(type(contract) is dict, "Missing PSD provenance contract")
        self.psd_kind = contract.get("kind")
        if self.psd_kind == "finite_exact_features":
            require(
                set(contract) == {"kind", "vectors"},
                "Unknown exact-feature contract fields",
            )
            vectors = [tuple(rational(v) for v in row) for row in contract["vectors"]]
            require(
                len(vectors) == self.size
                and len(vectors[0]) > 0
                and all(len(row) == len(vectors[0]) for row in vectors),
                "Incomplete exact feature population",
            )
            for i in range(self.size):
                for j in range(i, self.size):
                    exact = sum(a * b for a, b in zip(vectors[i], vectors[j]))
                    require(
                        Fraction(self.low[i][j], self.denominator)
                        <= exact
                        <= Fraction(self.high[i][j], self.denominator),
                        "Gram enclosure misses its exact feature dot product",
                    )
            self.psd_scope = "verified_finite_exact_feature_Gram"
        else:
            require(
                self.psd_kind == "external_joint_kernel_means"
                and set(contract) == {"kind", "reference_pins", "assumptions"},
                "Unsupported external Gram contract",
            )
            require(
                type(contract["reference_pins"]) is dict
                and contract["reference_pins"]
                and all(
                    type(key) is str
                    and type(pin) is str
                    and re.fullmatch(r"[0-9a-f]{64}", pin)
                    for key, pin in contract["reference_pins"].items()
                ),
                "External mathematical evidence pins are required",
            )
            require(
                type(contract["assumptions"]) is list and contract["assumptions"],
                "The external PSD and mean contracts must remain explicit",
            )
            self.psd_scope = (
                "conditional_on_separately_verified_external_kernel_and_mean_contract"
            )
        self.contract = contract

    def float_midpoint(self):
        return np.asarray(
            [
                [float(Fraction(a + b, 2 * self.denominator)) for a, b in zip(lo, hi)]
                for lo, hi in zip(self.low, self.high)
            ],
            dtype=np.float64,
        )

    def bilinear(self, left, right):
        require(
            len(left) == len(right) == self.size, "Bilinear vector population changed"
        )
        a, da = integer_vector(left)
        b, db = integer_vector(right)
        low = high = 0
        for i in range(self.size):
            for j in range(i, self.size):
                coefficient = a[i] * b[j] if i == j else a[i] * b[j] + a[j] * b[i]
                if coefficient >= 0:
                    low += coefficient * self.low[i][j]
                    high += coefficient * self.high[i][j]
                else:
                    low += coefficient * self.high[i][j]
                    high += coefficient * self.low[i][j]
        denominator = da * db * self.denominator
        require(low <= high, "Signed bilinear interval is reversed")
        return Interval(Fraction(low, denominator), Fraction(high, denominator))

    def squared_norm(self, vector):
        result = self.bilinear(vector, vector)
        require(result.hi >= 0, "PSD norm has negative interval upper bound")
        return Interval(max(Fraction(), result.lo), result.hi)

    def with_basis(self, vector, index):
        require(
            len(vector) == self.size and 0 <= index < self.size,
            "Invalid basis dot product",
        )
        a, denominator = integer_vector(vector)
        low = high = 0
        for i, coefficient in enumerate(a):
            if coefficient >= 0:
                low += coefficient * self.low[i][index]
                high += coefficient * self.high[i][index]
            else:
                low += coefficient * self.high[i][index]
                high += coefficient * self.low[i][index]
        return Interval(
            Fraction(low, denominator * self.denominator),
            Fraction(high, denominator * self.denominator),
        )

    def candidate_terminal_radius(self, terminal_weights):
        require(
            len(terminal_weights) == self.size - 1
            and sum(terminal_weights) == 1
            and min(terminal_weights) >= 0,
            "Candidate terminal law differs",
        )
        integers, scale = integer_vector(terminal_weights)
        baseline_low = baseline_high = 0
        for i, a in enumerate(integers):
            for j in range(i, len(integers)):
                coefficient = a * integers[j] * (1 if i == j else 2)
                baseline_low += coefficient * self.low[i][j]
                baseline_high += coefficient * self.high[i][j]
        intervals = []
        for index in range(self.size - 1):
            # Only this coordinate changes sign in r-e_index. Reuse the positive
            # center quadratic and replace every affected pair's signed endpoint.
            own = integers[index]
            diagonal_delta = scale * scale - 2 * scale * own
            low = baseline_low + diagonal_delta * self.low[index][index]
            high = baseline_high + diagonal_delta * self.high[index][index]
            for j, other in enumerate(integers):
                if j == index:
                    continue
                old = 2 * own * other
                new = 2 * (own - scale) * other
                low += new * self.high[index][j] - old * self.low[index][j]
                high += new * self.low[index][j] - old * self.high[index][j]
            denominator = scale * scale * self.denominator
            require(low <= high and high >= 0, "Candidate radius norm enclosure failed")
            intervals.append(
                Interval(
                    max(Fraction(), Fraction(low, denominator)),
                    Fraction(high, denominator),
                )
            )
        radius_square = Interval(
            max(v.lo for v in intervals), max(v.hi for v in intervals)
        )
        return square_root_bounds(radius_square), intervals
