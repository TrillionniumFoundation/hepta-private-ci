from fractions import Fraction
import math
import numpy as np


def require(condition, code):
    if not condition:
        raise ValueError(code)


def fraction_interval(value):
    value = Fraction(value)
    middle = float(value)
    require(math.isfinite(middle), "FINITE_RATIONAL_INPUT")
    lower = math.nextafter(middle, -math.inf) if Fraction(middle) > value else middle
    upper = math.nextafter(middle, math.inf) if Fraction(middle) < value else middle
    require(Fraction(lower) <= value <= Fraction(upper), "RATIONAL_ENCLOSURE")
    return lower, upper


def difference(left, right):
    return np.nextafter(left[0] - right[1], -np.inf), np.nextafter(left[1] - right[0], np.inf)


class ThresholdVector:
    def __init__(self, thresholds):
        self.values = tuple(map(Fraction, thresholds))
        require(self.values, "NONEMPTY_THRESHOLDS")
        self.lower, self.upper = np.asarray([fraction_interval(value) for value in self.values], dtype=np.float64).T
        self.lower.setflags(write=False)
        self.upper.setflags(write=False)


def functional_bounds(pmf, thresholds):
    vector = thresholds if isinstance(thresholds, ThresholdVector) else ThresholdVector(thresholds)
    require(pmf, "NONEMPTY_FUNCTIONAL")
    lower, upper = vector.lower, vector.upper
    total_lower, total_upper = np.zeros(len(vector.values)), np.zeros(len(vector.values))
    mass_sum = Fraction()
    for loss, mass in pmf:
        loss, mass = Fraction(loss), Fraction(mass)
        require(-1 <= loss <= 3 and 0 <= mass <= 1, "PMF_SUPPORT")
        mass_sum += mass
        loss_lower, loss_upper = fraction_interval(loss)
        mass_lower, mass_upper = fraction_interval(mass)
        hinge_lower = np.maximum(0, np.nextafter(loss_lower - upper, -np.inf))
        hinge_upper = np.maximum(0, np.nextafter(loss_upper - lower, np.inf))
        product_lower = np.maximum(0, np.nextafter(hinge_lower * mass_lower, -np.inf))
        product_upper = np.nextafter(hinge_upper * mass_upper, np.inf)
        total_lower = np.maximum(0, np.nextafter(total_lower + product_lower, -np.inf))
        total_upper = np.nextafter(total_upper + product_upper, np.inf)
    require(mass_sum == 1, "PMF_UNIT_MASS")
    result_lower = np.nextafter(lower + np.maximum(0, np.nextafter(20 * total_lower, -np.inf)), -np.inf)
    result_upper = np.nextafter(upper + np.nextafter(20 * total_upper, np.inf), np.inf)
    require(np.all(np.isfinite(result_lower)) and np.all(np.isfinite(result_upper)) and np.all(result_lower <= result_upper), "FUNCTIONAL_ENCLOSURE")
    return result_lower, result_upper


def square_words(magnitudes):
    magnitudes = np.asarray(magnitudes, dtype=np.uint64)
    require(np.all(magnitudes <= np.uint64(1 << 40)), "SQUARE_WORD_DOMAIN")
    lower, higher = magnitudes & np.uint64((1 << 32) - 1), magnitudes >> np.uint64(32)
    first = lower * lower
    cross = np.uint64(2) * lower * higher
    combined = first + (cross << np.uint64(32))
    high = higher * higher + (cross >> np.uint64(32)) + (combined < first).astype(np.uint64)
    return combined, high


class MomentBounds:
    scale = 1 << 32
    maximum_count = 1 << 20

    def __init__(self, dimensions):
        require(type(dimensions) is int and 0 < dimensions <= 20000, "MOMENT_DIMENSIONS")
        self.count = 0
        self.lower_sum = np.zeros(dimensions, dtype=np.int64)
        self.upper_sum = np.zeros(dimensions, dtype=np.int64)
        self.square_low = np.zeros(dimensions, dtype=np.uint64)
        self.square_high = np.zeros(dimensions, dtype=np.uint64)

    def update(self, bounds):
        lower, upper = (np.asarray(value, dtype=np.float64) for value in bounds)
        require(lower.shape == upper.shape == self.lower_sum.shape, "MOMENT_SHAPE")
        require(np.all(np.isfinite(lower)) and np.all(np.isfinite(upper)) and np.all(lower <= upper), "MOMENT_FINITE")
        require(np.all(lower >= -128) and np.all(upper <= 128) and self.count < self.maximum_count, "MOMENT_DOMAIN")
        low_words = np.floor(lower * self.scale).astype(np.int64)
        high_words = np.ceil(upper * self.scale).astype(np.int64)
        magnitudes = np.maximum(np.abs(low_words), np.abs(high_words)).astype(np.uint64)
        squares_low, squares_high = square_words(magnitudes)
        accumulated = self.square_low + squares_low
        self.square_high += squares_high + (accumulated < self.square_low).astype(np.uint64)
        self.square_low = accumulated
        self.lower_sum += low_words
        self.upper_sum += high_words
        self.count += 1

    def merge(self, other):
        require(isinstance(other, MomentBounds) and self.lower_sum.shape == other.lower_sum.shape, "MERGE_SHAPE")
        require(self.count + other.count <= self.maximum_count, "MERGE_COUNT")
        combined = self.square_low + other.square_low
        self.square_high += other.square_high + (combined < self.square_low).astype(np.uint64)
        self.square_low = combined
        self.lower_sum += other.lower_sum
        self.upper_sum += other.upper_sum
        self.count += other.count

    def scalar(self, index):
        require(self.count >= 2 and 0 <= index < len(self.lower_sum), "SCALAR_COUNT")
        lower, upper = int(self.lower_sum[index]), int(self.upper_sum[index])
        squares = (int(self.square_high[index]) << 64) + int(self.square_low[index])
        minimum_sum_square = 0 if lower <= 0 <= upper else min(lower * lower, upper * upper)
        numerator = self.count * squares - minimum_sum_square
        require(numerator >= 0, "VARIANCE_BOUND_NONNEGATIVE")
        mean_lower = Fraction(lower, self.count * self.scale)
        variance_upper = Fraction(numerator, self.count * (self.count - 1) * self.scale ** 2)
        return mean_lower, variance_upper

    def record(self):
        return dict(count=self.count, scale=self.scale, lower_sum=self.lower_sum.tolist(), upper_sum=self.upper_sum.tolist(), square_low=self.square_low.tolist(), square_high=self.square_high.tolist())


def square_root_upper(value, bits=80):
    value = Fraction(value)
    require(value >= 0 and type(bits) is int and 16 <= bits <= 128, "ROOT_DOMAIN")
    scaled_numerator = value.numerator << (2 * bits)
    integer_ceiling = (scaled_numerator + value.denominator - 1) // value.denominator
    root = math.isqrt(integer_ceiling)
    root += root * root < integer_ceiling
    result = Fraction(root, 1 << bits)
    require(result * result >= value, "ROOT_UPPER")
    return result


def empirical_bernstein_lower(mean_lower, variance_upper, width, logarithm, count):
    require(type(count) is int and count >= 2 and variance_upper >= 0 and width >= 0 and logarithm > 0, "BERNSTEIN_DOMAIN")
    return mean_lower - square_root_upper(2 * variance_upper * logarithm / count) - 7 * width * logarithm / (3 * (count - 1))
