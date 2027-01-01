"""Binary monotone backups using the unchanged M9 inverse and one caller Work."""
from fractions import Fraction
from categorical256_ndu_interval_v1 import interval_fixed as f, elementary as e
from fixed_law_multimodal_optimizer_v2.interval_math import Arithmetic
from fixed_law_multimodal_optimizer_v2.evaluation import _phi_point
from .capture import retained_call
from .probabilities import bounded, operation
from .profile import ratio


def binary_backup(work, trace, record, child_bounds, nominal, radius, fee, remaining):
    work.take("backup_metadata_and_exact_constants", 4096)
    if (type(remaining) is not int or not 0 <= remaining <= 2
            or type(child_bounds) is not tuple or len(child_bounds) != 2):
        raise ValueError("fixed binary stage required")
    for lo, hi in child_bounds:
        if type(lo) is not int or type(hi) is not int or not -9 * f.SCALE <= lo <= hi <= 0:
            raise ValueError("complete child interval must lie in M9 box")
    for value in (nominal, radius, fee):
        bounded(value)
    if not 0 <= nominal <= 1 or not 0 <= radius <= 1 or not 0 <= fee <= Fraction(1, 32):
        raise ValueError("fixed binary probability/fee domain")
    probabilities = (operation(work, "sub", Fraction(1), nominal), nominal)
    if probabilities[0] + probabilities[1] != 1:
        raise ArithmeticError("binary normalization changed")
    a = Arithmetic(work)
    lower = _phi_point(tuple(v[0] for v in child_bounds), probabilities, a)
    upper = _phi_point(tuple(v[1] for v in child_bounds), probabilities, a)
    fee_interval = a.exact(fee)
    rhs = a.interval(lower.lo - fee_interval.hi, upper.hi - fee_interval.lo)
    record.update(nominal_phi_lower=(lower.lo, lower.hi),
                  nominal_phi_upper=(upper.lo, upper.hi),
                  raw_rhs_units=(rhs.lo, rhs.hi))
    # Capture the original inverse result inside the original atomic boundary.
    record["inverse_call_index"] = len(trace["calls"])
    def keep_inverse(value):
        raw = (value.lo, value.hi)
        record["raw_inverse_units"] = raw
        return raw
    value, raw = retained_call(work, trace, "inverse_reserved", 200000,
        lambda: e.inverse(rhs), keep_inverse)
    beta = Fraction(f.BETA.lo, f.SCALE)
    contraction = Fraction(f.SCALE, f.SCALE + f.RHO.lo - f.LAMBDA.hi)
    modulus = Fraction(9) + beta * Fraction(81, 2)
    error = operation(work, "mul",
                      operation(work, "mul", contraction, modulus), radius)
    error_interval = a.exact(error)
    outer = a.interval(value.lo - error_interval.hi, value.hi + error_interval.hi)
    stage_lower = -(32 + remaining) * (f.SCALE // 32)
    stage = a.interval(stage_lower, 0)
    result = a.call("intersect", outer, stage)
    record.update(tv_value_error=ratio(error), tv_error_units=error_interval.hi,
                  raw_outer_units=(outer.lo, outer.hi),
                  stage_box_units=(stage.lo, stage.hi),
                  bounds_units=(result.lo, result.hi), local_returned=True)
    work.check()
    record["completed"] = True
    return result.lo, result.hi
