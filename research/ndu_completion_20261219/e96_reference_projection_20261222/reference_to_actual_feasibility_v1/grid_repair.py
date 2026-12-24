"""Conditional 20-bit segment intersection; no model, solver, files or F64 words."""
from fractions import Fraction as F
import time
from saved_error_budget import Work, need, record

NROWS = 2049
GRID = 1 << 20
PART_BITS = 4096
CAPS = {"fraction_operations":16, "integer_operations":100000,
        "input_integer_checks":160000}
KINDS = ("quality_improvement", "negative_pixel_change", "negative_MAC_change", "root")


def parts(value, work):
    need(type(value) is F, "exact_conditional_margin")
    return (work.integer(value.numerator, PART_BITS),
            work.integer(value.denominator, PART_BITS))


def kind(index):
    return KINDS[index//512] if index < 2048 else "uniform_armijo_affine"


def integer_row(start, end, required, work):
    np, dp = parts(start, work)
    nc, dc = parts(end, work)
    nb, db = parts(required, work)
    slope = work.iop("sub", work.iop("mul", nc, dp), work.iop("mul", np, dc))
    rhs = work.iop("sub", work.iop("mul", nb, dp), work.iop("mul", np, db))
    coefficient = work.iop("mul", slope, db)
    bound = work.iop("mul", work.iop("mul", GRID, rhs), dc)
    return coefficient, bound


def clipped_interval(low, high, coefficient, bound, strict, work):
    if coefficient == 0:
        if not (0 > bound if strict else 0 >= bound):
            return GRID+1, -1
        return low, high
    if coefficient > 0:
        quotient, remainder = work.iop("divmod", bound, coefficient)
        edge = work.iop("add", quotient, 1 if strict else int(remainder != 0))
        return max(low, min(GRID+1, max(0, edge))), high
    numerator = work.iop("mul", bound, -1)
    denominator = work.iop("mul", coefficient, -1)
    quotient, remainder = work.iop("divmod", numerator, denominator)
    edge = quotient
    if strict:
        edge = work.iop("sub", work.iop("add", quotient, int(remainder != 0)), 1)
    return low, min(high, max(-1, min(GRID, edge)))


def intersect(rows, objective_start, objective_end, objective_kind, certifying_k,
              checkpoint, observation):
    """Only validate supplied affine requirements, not their physical provenance.

    start is the saved interior point and end is the saved primary point.
    Rows contain lower bounds of a beneficial linear functional at both points;
    required includes a previously justified remainder/rounding debit divided
    by r*t. All four original 512-row groups are retained. The last row is a
    sufficient affine uniform-Armijo condition, not a replacement objective.
    A future caller must separately prove the bounds, form the original eight
    F64 points and run the original full row and endpoint checks.
    """
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    need(type(observation) is dict and not observation, "fresh_segment_observation")
    observation.update(complete=False, rows_built=0, selected_rows_verified=0,
                       primary_error=None)
    work = None
    try:
        need(callable(checkpoint), "external_deadline_checkpoint")
        work = Work(checkpoint, CAPS)
        need(type(rows) is list and len(rows) == NROWS, "all_conditional_rows")
        need(type(certifying_k) is int and 0 <= certifying_k < 8, "original_eight_k")
        need(objective_kind in ("exact_uniform_reference", "certified_uniform_lower"),
             "explicit_reference_objective_scope")
        parts(objective_start, work); parts(objective_end, work)
        low, high, built = 0, GRID, []
        for index, row in enumerate(rows):
            checkpoint()
            need(type(row) is dict and set(row) ==
                 {"index","kind","start_lower","end_lower","required"}, "row_fields")
            need(type(row["index"]) is int and row["index"] == index
                 and row["kind"] == kind(index), "complete_original_row_order")
            strict = 1536 <= index < 2048
            coefficient, bound = integer_row(row["start_lower"], row["end_lower"],
                                              row["required"], work)
            built.append((coefficient, bound, strict))
            low, high = clipped_interval(low, high, coefficient, bound, strict, work)
            observation.update(rows_built=index+1, lower_integer=low, upper_integer=high)
        answer = dict(schema="hepta.reference-actual.conditional-segment.v1",
            certifying_k=certifying_k, epsilon=[1,512], eta=5, physical_radius=[1,16],
            original_t_k=list(range(8)), norm="infinity", alpha_grid_bits=20,
            objective_kind=objective_kind, interval=[low,high], alpha=None,
            reference_objective=None, residual_evidence_verified=False,
            original_2048_rows_recomputed=False, actual_words_formed=False,
            actual_endpoints_evaluated=False, physical_feasibility_claimed=False)
        if low <= high:
            slope = work.sub(objective_end, objective_start)
            chosen = high if slope > 0 else low
            alpha = work.ratio(chosen, GRID)
            value = work.add(objective_start, work.mul(alpha, slope))
            for index, (coefficient, bound, strict) in enumerate(built):
                checkpoint()
                residual = work.iop("sub", work.iop("mul", chosen, coefficient), bound)
                need(residual > 0 if strict else residual >= 0, "selected_grid_row")
                observation["selected_rows_verified"] = index+1
            answer.update(status="conditional_segment_requirements_satisfied",
                          alpha=record(alpha), reference_objective=record(value))
        else:
            answer.update(status="no_grid_point_for_given_segment_requirements")
        checkpoint()
        observation.update(complete=True, status=answer["status"])
        return answer
    except BaseException as error:
        observation.update(complete=False, status="unresolved_incomplete",
                           primary_error={"type":type(error).__name__,"message":str(error)})
        raise
    finally:
        observation.update(arithmetic=None if work is None else work.report(),
            wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu)
