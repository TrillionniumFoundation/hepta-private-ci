"""Exact descriptive summaries only. This module does not conduct a test.

The previous Fresh128 family allocated all its declared alpha. These new
prospective observations have no new confidence or deployment entitlement.
"""
from fractions import Fraction as F
import math

def pack_fraction(value):
    if type(value) is not F:
        raise TypeError("exact Fraction required")
    return [hex(value.numerator), hex(value.denominator)]

def unpack_fraction(value):
    if (type(value) is not list or len(value) != 2 or
            not all(type(x) is str for x in value)):
        raise ValueError("fraction encoding")
    numerator, denominator = (int(x, 16) for x in value)
    if denominator <= 0:
        raise ValueError("positive denominator required")
    return F(numerator, denominator)

def summarize(values, span):
    if not values or not all(type(v) is F for v in values):
        raise ValueError("nonempty exact observations required")
    if type(span) is not F or span <= 0 or any(abs(v) > span for v in values):
        raise ValueError("declared paired difference support")
    n = len(values)
    mean = sum(values, F(0)) / n
    variance = sum(((v - mean)**2 for v in values), F(0)) / (n - 1) if n > 1 else F(0)
    return {
        "n": n, "mean_exact": pack_fraction(mean), "mean": float(mean),
        "sample_variance_exact": pack_fraction(variance),
        "descriptive_standard_error": math.sqrt(float(variance / n)),
        "negative_roots": sum(v < 0 for v in values),
        "zero_roots": sum(v == 0 for v in values),
        "positive_roots": sum(v > 0 for v in values),
        "minimum_exact": pack_fraction(min(values)),
        "maximum_exact": pack_fraction(max(values)),
        "minimum": float(min(values)), "maximum": float(max(values)),
        "alpha_allocated": "0", "statistical_test": False,
        "confidence_or_simultaneous_coverage": False,
        "native_admission_or_deployment": False,
    }
