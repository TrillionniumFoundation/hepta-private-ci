"""Exact consumption of ideal-gradient/value enclosures, not physical admission.

The existing saved_error_budget Work is unchanged. The caller must register it,
save its report on every outcome, and latch ordinary format/IO/checkpoint errors.
Source/epoch/word/actual-parent identities are outside this arithmetic component.
"""
from fractions import Fraction as F
from saved_error_budget import need, record, pair_record
from certified_activations import G, checked


def dyadic(value, work, exponent=1074):
    need(type(value) is F, "bridge_exact_fraction_type")
    work.integer(value.numerator, 4096)
    work.integer(value.denominator, 4096)
    need(value.denominator & (value.denominator - 1) == 0
         and value.denominator.bit_length() - 1 <= exponent,
         "bounded_exact_dyadic")
    return value


def linear_error_bounds(gradient, reference, direction, work):
    """B4/B5; direction may be a ray vector or an actual saved-word difference."""
    need(type(gradient) in (list, tuple) and len(gradient) == 96
         and type(reference) in (list, tuple) and len(reference) == 96
         and type(direction) in (list, tuple) and len(direction) == 96,
         "full_same_order_96_gradient_reference_and_direction")
    work.checkpoint()
    delta = support = work.ratio(0)
    for index, (a, saved, step) in enumerate(zip(gradient, reference, direction)):
        if index % 16 == 0:
            work.checkpoint()
        checked(a)
        saved = dyadic(saved, work)
        step = dyadic(step, work)
        need(abs(saved) < (1 << 1024) and abs(step) <= 1,
             "finite_word_reference_and_original_box_direction")
        low = work.sub(work.ratio(a.lo, G), saved)
        high = work.sub(work.ratio(a.hi, G), saved)
        delta = work.add(delta, max(work.absolute(low), work.absolute(high)))
        support = work.add(support, work.mul(high if step >= 0 else low, step))
    work.checkpoint()
    return dict(delta_l1_upper=record(delta), signed_linear_error_upper=record(support),
                input_direction_scope="caller supplied; no word or epoch admission here",
                AD_error_cause_identified=False, machine_B=None)


def point_residual(actual_delta, ideal_baseline, ideal_candidate, work):
    """B10: a posteriori bound; cannot certify an unobserved machine endpoint."""
    work.checkpoint()
    actual_delta = dyadic(actual_delta, work, 1300)
    need(abs(actual_delta) <= 1, "complete_convex_pixel_difference_range")
    checked(ideal_baseline)
    checked(ideal_candidate)
    need(0 <= ideal_baseline.lo <= ideal_baseline.hi <= G
         and 0 <= ideal_candidate.lo <= ideal_candidate.hi <= G,
         "certified_ideal_unit_pixel_values")
    low = work.add(work.sub(actual_delta, work.ratio(ideal_candidate.hi, G)),
                   work.ratio(ideal_baseline.lo, G))
    high = work.add(work.sub(actual_delta, work.ratio(ideal_candidate.lo, G)),
                    work.ratio(ideal_baseline.hi, G))
    need(low <= high, "ordered_machine_minus_ideal_increment")
    work.checkpoint()
    return dict(residual_increment=pair_record((low, high)),
                status="pointwise_saved_endpoint_bound_only",
                future_machine_bound=None, machine_kernel_rounding_proved=False)


def certified_pixel_upper(reference_dot, signed_error_upper,
                          half_quadratic_upper, machine_increment_upper, work):
    """One row of B12. Returns a scalar bound, never nine-gate acceptance."""
    for item in (reference_dot, signed_error_upper, half_quadratic_upper,
                 machine_increment_upper):
        need(type(item) is F, "exact_supplied_pixel_certificate_terms")
        work.integer(item.numerator, 8192)
        work.integer(item.denominator, 8192)
        need(item.denominator & (item.denominator - 1) == 0
             and item.denominator.bit_length() - 1 <= 4096,
             "pixel_certificate_terms_share_bounded_dyadic_grid")
    need(half_quadratic_upper >= 0, "nonnegative_sharp_PSD_upper")
    answer = work.add(work.add(reference_dot, signed_error_upper),
                      work.add(half_quadratic_upper, machine_increment_upper))
    return dict(pixel_increment_upper=record(answer),
                sufficient_pixel_nonincrease=answer <= 0,
                other_eight_conditions=None, nine_gate_acceptance=None)
