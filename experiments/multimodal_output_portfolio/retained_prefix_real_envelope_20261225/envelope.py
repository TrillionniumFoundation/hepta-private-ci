"""Whole-class real-tail moment lower bound with charged dynamic stopping."""
from fractions import Fraction as F
from interval_core import fraction, point
from model_contract import ETA, PRICE, MARGIN, PROFILE
from geometry import readout_boxes, output_boxes, stop_box
from terminal_envelope import terminal_bounds


def mix_lower(stop, emit, continuation):
    values = tuple(fraction(q*emit+(1-q)*continuation) for q in (stop.lo, stop.hi))
    return min(values), values


def context_envelope(engine, context, head, context_index):
    engine.journal('context_started', context_index=context_index)
    boxes = readout_boxes(engine, context.boundary)
    engine.journal('readout_boxes_returned', context_index=context_index, boxes=boxes)
    chi = engine.sub(point(1), engine.exp_point(F(-2)))
    terminal = []
    for depth, box in enumerate(boxes):
        engine.journal('depth_started', context_index=context_index, depth=depth)
        outputs = output_boxes(engine, head, box)
        engine.journal('output_boxes_returned', context_index=context_index,
                       depth=depth, outputs=outputs)
        bounds = terminal_bounds(engine, context, outputs, chi, depth == 0)
        engine.journal('terminal_bounds_returned', context_index=context_index,
                       depth=depth, bounds=bounds)
        terminal.append(bounds)
    stops = tuple(stop_box(engine, head, boxes[g], context.encoded, g) for g in (0, 1))
    fees = tuple(engine.exp_point(ETA*PRICE*units) for units in (4, 22, 40))
    paid = tuple(fraction(fee.lo*bounds['lower']) for fee, bounds in zip(fees, terminal))
    continuation, depth1_witness = mix_lower(stops[1], paid[1], paid[2])
    dynamic, root_witness = mix_lower(stops[0], paid[0], continuation)
    emit_factor = engine.exp_point(ETA*PRICE*3)
    emit = engine.mul(emit_factor, terminal[0]['direct_interval'])
    row = {'context_index': context_index, 'profile': PROFILE, 'readout_boxes': boxes,
           'terminal': tuple(terminal), 'stop_boxes': stops, 'cumulative_fee_factors': fees,
           'paid_terminal_lower': paid, 'depth1_endpoint_values': depth1_witness,
           'depth1_lower': continuation, 'root_endpoint_values': root_witness,
           'dynamic_moment_lower': dynamic, 'emit3_moment_interval': emit,
           'target_raw_probability_sum': context.raw_probability_sum}
    engine.journal('context_returned', **row)
    return row


def aggregate(engine, rows):
    if not rows:
        raise ValueError('A nonempty admitted cohort is required')
    count = len(rows)
    dynamic = fraction(sum((r['dynamic_moment_lower'] for r in rows), F(0))/count)
    emit_lower = fraction(sum((r['emit3_moment_interval'].lo for r in rows), F(0))/count)
    emit_upper = fraction(sum((r['emit3_moment_interval'].hi for r in rows), F(0))/count)
    threshold_factor = engine.exp_point(-ETA*MARGIN)
    threshold = fraction(threshold_factor.hi*emit_upper)
    engine.journal('cohort_moments_returned', dynamic_moment_lower=dynamic,
                   emit3_moment_lower=emit_lower, emit3_moment_upper=emit_upper,
                   threshold_factor=threshold_factor, strict_threshold_upper=threshold,
                   strict_gap=fraction(dynamic-threshold))
    # Display-only projection bounds denominator growth in the log series.
    # All strict moment comparisons below retain their original exact Fractions.
    dynamic_display = engine.rounded(dynamic, dynamic)
    emit_display = engine.rounded(emit_upper, emit_upper)
    ce_upper = engine.div(engine.neg(engine.log(dynamic_display)), point(ETA))
    emit_ce_lower = engine.div(engine.neg(engine.log(emit_display)), point(ETA))
    result = {'profile': PROFILE, 'status': 'excluded_real_profile' if dynamic > threshold
              else 'not_excluded', 'contexts': count, 'margin': MARGIN,
              'dynamic_moment_lower': dynamic, 'emit3_moment_lower': emit_lower,
              'emit3_moment_upper': emit_upper, 'threshold_factor': threshold_factor,
              'strict_threshold_upper': threshold, 'strict_gap': fraction(dynamic-threshold),
              'dynamic_moment_display_box': dynamic_display,
              'emit3_moment_display_box': emit_display,
              'dynamic_ce_upper_enclosure': ce_upper,
              'emit3_ce_lower_enclosure': emit_ce_lower,
              'machine_enclosure': 'not_established',
              'new_model_forwards': 0, 'new_gradients': 0, 'new_training_updates': 0,
              'selection_or_evaluation_contexts_read': 0, 'work': engine.stats()}
    engine.journal('cohort_result_returned', **result)
    return result
