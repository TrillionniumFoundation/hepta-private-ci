"""Interval evaluation of the actual four-particle proper-kernel difference.

The kernel callback must evaluate the delivered complete multimodal observations.
It returns an outward interval for the registered kernel, not a learned score.
"""

from dataclasses import dataclass
from fractions import Fraction


def rational(value):
    if isinstance(value, Fraction):
        return value
    if type(value) is int or isinstance(value, str):
        return Fraction(value)
    raise TypeError("Use exact rationals, not unqualified floating endpoints")


@dataclass(frozen=True)
class Interval:
    lower: Fraction
    upper: Fraction

    def __post_init__(self):
        object.__setattr__(self, "lower", rational(self.lower))
        object.__setattr__(self, "upper", rational(self.upper))
        if self.lower > self.upper:
            raise ValueError("Reversed interval")

    @classmethod
    def point(cls, value):
        return cls(value, value)

    def __add__(self, other):
        return Interval(self.lower + other.lower, self.upper + other.upper)

    def __sub__(self, other):
        return Interval(self.lower - other.upper, self.upper - other.lower)

    def scale(self, coefficient):
        c = rational(coefficient)
        endpoints = (c * self.lower, c * self.upper)
        return Interval(min(endpoints), max(endpoints))

    def intersect(self, lower, upper):
        return Interval(max(self.lower, rational(lower)), min(self.upper, rational(upper)))

    def json(self):
        return {"lower": str(self.lower), "upper": str(self.upper)}


def proper_student_term(students, targets, weights, kernel):
    """PP - 2 PQ; the identical target-target term cancels between models.

One block is four independently generated complete outputs from ONE frozen
model, at ONE public input, plus the fixed exact conditional target law.
No gradient or smooth/learned proxy participates in this evaluation.
"""
    if len(students) != 4 or len(targets) != len(weights) or not targets:
        raise ValueError("Four complete students and a nonempty full target law required")
    masses = tuple(rational(w) for w in weights)
    if min(masses) <= 0 or sum(masses) != 1:
        raise ValueError("Target masses must be a fixed exact probability law")
    calls = 0

    def checked(left, right):
        nonlocal calls
        value = kernel(left, right)
        if not isinstance(value, Interval):
            raise TypeError("Kernel must return a qualified outward interval")
        if value.lower < 0 or value.upper > 1:
            raise ValueError("Registered kernel envelope [0,1] violated")
        calls += 1
        return value

    result = Interval.point(0)
    for i in range(4):
        for j in range(i + 1, 4):
            result = result + checked(students[i], students[j]).scale(Fraction(1, 6))
        for target, weight in zip(targets, masses, strict=True):
            result = result + checked(students[i], target).scale(-weight / 2)
    # The analytic envelope is independent of the observed sample extrema.
    return result.intersect(-2, 1), calls


@dataclass(frozen=True)
class PairedBlock:
    incumbent_students: tuple
    candidate_students: tuple
    targets: tuple
    target_weights: tuple
    incumbent_public_sha256: str
    candidate_public_sha256: str
    incumbent_model_sha256: str
    candidate_model_sha256: str
    population_sha256: str
    objective_sha256: str
    role: str
    evidence: dict


def evaluate_paired_block(block, kernel):
    if block.role != "fit_qualification":
        raise ValueError("Formal DEV/TEST or unidentified labels cannot select an update")
    if block.incumbent_public_sha256 != block.candidate_public_sha256:
        raise ValueError("Both models must evaluate the same sampled public input")
    old, old_calls = proper_student_term(
        block.incumbent_students, block.targets, block.target_weights, kernel
    )
    new, new_calls = proper_student_term(
        block.candidate_students, block.targets, block.target_weights, kernel
    )
    difference = (new - old).intersect(-3, 3)
    return difference, {
        "incumbent_student_term": old.json(),
        "candidate_student_term": new.json(),
        "difference": difference.json(),
        "kernel_interval_calls": old_calls + new_calls,
        "student_paths": 8,
        "independent_statistical_units": 1,
        "target_target_cancels": True,
    }


def parent_native_kernel(left, right):
    """Adapter for the already-audited native-media kernel interval evaluator.

The caller makes the sealed parent source importable. No change of bandwidth,
normalization, text encoding or proper objective is made here.
"""
    from proper_joint_data_v1.kernel_intervals import pair_record
    row = pair_record(left, right, ("image", "audio", "video", "text"))
    return Interval(Fraction(*map(int, row["lower"])), Fraction(*map(int, row["upper"])))
