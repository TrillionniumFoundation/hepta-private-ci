"""Bounded exact TV-row admission and unchanged P256 interval construction."""
from dataclasses import dataclass, field
from categorical256_ndu_interval_v1 import interval_fixed as fixed

MAX_N = 1 << 40
MAX_B = (1 << 64) - 1
MAX_C = (1 << 104) - 1
MAX_CHILD = (1 << 32) - 1


@dataclass(frozen=True)
class LawScope:
    row_id: str
    model_id: str
    objective_id: str
    joint_axis_id: str
    epoch: int
    child_ids: tuple


@dataclass(frozen=True)
class CommonDenominatorLaw:
    scope: LawScope
    counts: tuple
    sample_count: int
    radius_numerator: int
    radius_denominator: int
    denominator: int
    numerators: tuple


@dataclass(frozen=True)
class P256Law:
    law: CommonDenominatorLaw
    intervals: tuple
    tv_l1_numerator: int
    tv_l1_limit: int
    lower_sum_units: int
    upper_sum_units: int


@dataclass
class Progress:
    entered: bool = False
    returned: bool = False
    input_law: object = None
    expected_scope: object = None
    scope_role: str | None = None
    phase: str = "new"
    index: int = -1
    attempted_steps: int = 0
    completed_steps: int = 0
    checkpoints_attempted: int = 0
    checkpoints_completed: int = 0
    last_value: object = None
    count_prefix: list = field(default_factory=list)
    mass_prefix: list = field(default_factory=list)
    tv_prefix: list = field(default_factory=list)
    intervals: list = field(default_factory=list)
    rational_attempts: int = 0
    rational_returns: int = 0
    last_interval: object = None
    lower_sum_units: int = 0
    upper_sum_units: int = 0
    provisional: object = None


def _need(condition, code):
    if not condition:
        raise ValueError(code)


def _uint(value, bits, maximum, code, minimum=0):
    if type(value) is not int:
        raise TypeError(code + "_INTEGER")
    _need(value.bit_length() <= bits and minimum <= value <= maximum, code)
    return value


def _prefix(rows, value, limit, code):
    total = rows[-1] if rows else 0
    _need(value <= limit - total, code)
    total += value
    rows.append(total)
    return total


def _fresh(progress):
    if type(progress) is not Progress:
        return False
    original = Progress().__dict__
    current = progress.__dict__
    if len(current) != len(original) or set(current) != set(original):
        return False
    return all(type(current[key]) is type(value) and current[key] == value
               for key, value in original.items())


def enclose(law, *, expected_scope, work, progress):
    """Require fresh Progress and one caller-owned shared take/check work object.

    No input label is authentication. Every nominal law is re-admitted here.
    The caller retains Progress, the original exception and the same work object.
    """
    if not _fresh(progress):
        raise TypeError("FRESH_PROGRESS_REQUIRED")
    progress.entered = True
    progress.input_law, progress.expected_scope = law, expected_scope
    if not callable(getattr(work, "take", None)) or not callable(getattr(work, "check", None)):
        raise TypeError("SHARED_TAKE_CHECK_WORK_REQUIRED")

    def checkpoint():
        progress.checkpoints_attempted += 1
        work.check()
        progress.checkpoints_completed += 1

    def step(kind, operation, index=-1, units=1):
        progress.phase, progress.index = kind, index
        progress.attempted_steps += 1
        checkpoint()
        work.take("tv104." + kind, units)
        value = operation()
        progress.last_value = value
        progress.completed_steps += 1
        checkpoint()
        return value

    def scope_check(scope, role):
        progress.scope_role = role
        step("scope_type", lambda: _need(type(scope) is LawScope, "SCOPE_TYPE"))
        step("scope_labels", lambda: _need(all(type(v) is str and 0 < len(v) <= 64
            and v.isascii() for v in (scope.row_id, scope.model_id, scope.objective_id,
            scope.joint_axis_id)), "SCOPE_LABELS"), units=4)
        step("scope_epoch", lambda: _uint(scope.epoch, 64, MAX_B, "SCOPE_EPOCH"))
        step("scope_axis", lambda: _need(type(scope.child_ids) is tuple
            and 1 <= len(scope.child_ids) <= 256, "COMPLETE_CHILD_AXIS"))
        seen = set()
        for index, child in enumerate(scope.child_ids):
            def member():
                _uint(child, 32, MAX_CHILD, "CHILD_ID")
                _need(child not in seen, "DUPLICATE_CHILD_ID")
                seen.add(child)
                return child
            step("scope_member", member, index, 2)

    step("law_type", lambda: _need(type(law) is CommonDenominatorLaw, "LAW_TYPE"))
    step("grid_profile", lambda: _need(fixed.BITS == 256
        and fixed.SCALE == 1 << 256, "P256_PROFILE"))
    scope_check(expected_scope, "expected")
    scope_check(law.scope, "declared")
    progress.scope_role = None
    step("scope_match", lambda: _need(law.scope == expected_scope, "SCOPE_MISMATCH"))
    size = len(law.scope.child_ids)
    step("observed_axis", lambda: _need(type(law.counts) is tuple
        and len(law.counts) == size, "OBSERVED_COUNT_AXIS"))
    n = step("sample_count", lambda: _uint(law.sample_count, 41, MAX_N, "SAMPLE_COUNT", 1))
    b = step("radius_denominator", lambda: _uint(law.radius_denominator, 64,
        MAX_B, "RADIUS_DENOMINATOR", 1))
    a = step("radius_numerator", lambda: _uint(law.radius_numerator, 64,
        b, "RADIUS_NUMERATOR"))
    for index, count in enumerate(law.counts):
        def count_coordinate():
            _uint(count, 41, n, "OBSERVED_COUNT")
            return _prefix(progress.count_prefix, count, n, "COUNT_PREFIX")
        step("count_coordinate", count_coordinate, index, 3)
    step("count_total", lambda: _need(progress.count_prefix[-1] == n, "COUNT_SUM"))
    c = step("denominator", lambda: _uint(law.denominator, 104, MAX_C,
        "COMMON_DENOMINATOR", 1))
    step("denominator_product", lambda: _need(c == n * b, "COMMON_DENOMINATOR_PRODUCT"))
    step("numerator_axis", lambda: _need(type(law.numerators) is tuple
        and len(law.numerators) == size, "NUMERATOR_AXIS"))
    for index, numerator in enumerate(law.numerators):
        def mass_coordinate():
            _uint(numerator, 104, c, "MASS_NUMERATOR")
            return _prefix(progress.mass_prefix, numerator, c, "MASS_PREFIX")
        step("mass_coordinate", mass_coordinate, index, 3)
    step("mass_total", lambda: _need(progress.mass_prefix[-1] == c, "MASS_SUM"))
    tv_limit = step("tv_limit", lambda: 2 * (n * a))
    for index, (numerator, count) in enumerate(zip(law.numerators, law.counts)):
        def tv_coordinate():
            center = count * b
            distance = abs(numerator - center)
            total = (progress.tv_prefix[-1][2] if progress.tv_prefix else 0) + distance
            _need(total.bit_length() <= 105, "TV_INTERMEDIATE_BOUND")
            progress.tv_prefix.append((center, distance, total))
            return progress.tv_prefix[-1]
        step("tv_coordinate", tv_coordinate, index, 4)
    l1 = progress.tv_prefix[-1][2]
    step("tv_membership", lambda: _need(l1 <= tv_limit, "OUTSIDE_DECLARED_TV_BALL"))
    for index, numerator in enumerate(law.numerators):
        def convert():
            progress.rational_attempts += 1
            value = fixed.rational(numerator, c)
            progress.rational_returns += 1
            progress.last_interval = value
            _need(type(value) is fixed.Interval and 0 <= value.lo <= value.hi <= fixed.SCALE
                and value.hi - value.lo <= 1, "P256_PROBABILITY_INTERVAL")
            progress.intervals.append(value)
            progress.lower_sum_units += value.lo
            progress.upper_sum_units += value.hi
            return value
        step("p256_rational", convert, index, 10)
    step("interval_sum", lambda: _need(progress.lower_sum_units <= fixed.SCALE
        <= progress.upper_sum_units, "ENCLOSURE_SUM"))
    def finish():
        progress.provisional = P256Law(law, tuple(progress.intervals), l1, tv_limit,
            progress.lower_sum_units, progress.upper_sum_units)
        return progress.provisional
    step("return", finish)
    progress.returned = True
    return progress.provisional
