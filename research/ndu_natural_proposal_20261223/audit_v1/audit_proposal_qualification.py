"""New complete retained loss/interface qualification auditor; standard library."""
import math

from audit_bundle import need
from audit_proposal_admission import QUALIFICATION_COUNTS
from audit_proposal_numeric import (HEADS, adam_coordinate, f32, f32_word, f64_word,
    finite_time, same, sha, verify_adam)
from audit_proposal_qual_arrays import (ARRAYS, array, dtype_case, formula_case,
                                       represented_inputs, scalar_case)
from audit_proposal_qual_fd import finite_differences

RAW_GRADIENTS = ((-2, 3), (0.2, -0.4), (0, 0), (7, -1), (-0.01, 0.03), (1, 1))
CASE_COUNTS = dict(scalar_batched=1, dtype_comparison=1, analytic_formula=1,
                   finite_difference_directions=8, finite_difference_objectives=32,
                   synthetic_Adam_steps=6)


def adam_cases(bundle, result):
    need(type(result['synthetic_adam']) is list and len(result['synthetic_adam']) == 6,
         'All six declared synthetic Adam steps')
    parameters, first, second = [f32(3.99), f32(-3.99)], [0.0, 0.0], [0.0, 0.0]
    for step, raw in enumerate(RAW_GRADIENTS, 1):
        gradients = tuple(f32(value) for value in raw)
        length = math.sqrt(sum(value*value for value in gradients))
        scale = 1.0/max(1.0, length)
        scale32 = f32(scale)
        clipped = tuple(f32(value*scale32) for value in gradients)
        projected = []
        for block in range(2):
            parameters[block], first[block], second[block], count = adam_coordinate(
                parameters[block], clipped[block], first[block], second[block], step)
            projected.append(count)
        row = bundle.json('qualification/adam_arithmetic_%02d.json' % step, 16384)
        same(row, result['synthetic_adam'][step-1], 'Complete synthetic Adam original record')
        required = {'step', 'passed', 'comparisons', 'clip_norm_f64_bits', 'clip_scale_f64_bits',
            'clip_scale_f32_le', 'reference_clip_scale_f32_le', 'original_actual_model_parameters_used', 'operations'}
        need(set(row) == required and type(row['step']) is int and row['step'] == step
             and row['passed'] is True and row['original_actual_model_parameters_used'] is False,
             'Exact synthetic-only optimizer fixture schema')
        expected_scalars = dict(clip_norm_f64_bits=f64_word(length), clip_scale_f64_bits=f64_word(scale),
            clip_scale_f32_le=f32_word(scale32).hex(), reference_clip_scale_f32_le=f32_word(scale32).hex())
        for key, value in expected_scalars.items():
            same(row[key], value, 'Independent F32 synthetic clipping scalars')
        verify_adam(row['operations'], step)
        same(row['operations']['projected_coordinates'], projected, 'Independent fixture projection counts')
        expected_comparisons = []
        for kind, values_ in (('parameter', parameters), ('m', first), ('v', second)):
            for block, (value, (_, shape)) in enumerate(zip(values_, HEADS)):
                blob = f32_word(value)+bytes(4*(math.prod(shape)-1))
                expected_comparisons.append(dict(kind=kind, block=block, complete_words_equal=True,
                    actual_sha256=sha(blob), expected_sha256=sha(blob), active_f32_le=blob[:4].hex(),
                    expected_active_f32_le=blob[:4].hex(),
                    full_array_reconstructable_from_active_coordinate_and_positive_zero=True))
        same(row['comparisons'], expected_comparisons, 'All synthetic array hashes/active words')
    return dict(steps=6, complete_synthetic_expected_words_reconstructed=True,
        all_original_active_words_and_recorded_array_hashes_match=True,
        actual_runtime_array_equality_observation_not_reexecuted=True)


def verify_qualification(bundle, site, initial, reported):
    result = bundle.json('qualification/RESULT.json', 131072)
    same(reported, result, 'Complete scientific qualification result identity')
    required = {'schema', 'passed', 'initial_checkpoint_sha256', 'context_indices', 'sites', 'arrays',
        'scalar_batched', 'f32_f64', 'formula', 'fd_directions', 'fd_objectives', 'finite_differences',
        'synthetic_adam_steps', 'synthetic_adam', 'real_model_parameter_updates',
        'actual_model_words_before_after_equal', 'training_32_step_trajectory_executed',
        'phase_VJP_requalification_claimed', 'original_scalar_head_calls',
        'full_F64_intermediate_logits_retained', 'wall_seconds'}
    need(set(result) == required, 'Exact completed new qualification result schema')
    expected = dict(schema='natural-proposal-loss-qualification-v1', passed=True,
        initial_checkpoint_sha256=initial['descriptor']['sha256'], context_indices=[8, 9], sites=38,
        fd_directions=8, fd_objectives=32, synthetic_adam_steps=6, real_model_parameter_updates=0,
        actual_model_words_before_after_equal=True, training_32_step_trajectory_executed=False,
        phase_VJP_requalification_claimed=False, original_scalar_head_calls=38,
        full_F64_intermediate_logits_retained=False)
    for key, value in expected.items():
        same(result[key], value, 'Fixed qualification case count/scope')
    finite_time(result['wall_seconds'])
    need(type(result['arrays']) is dict and set(result['arrays']) == set(ARRAYS),
         'All eight complete retained raw arrays and no omitted dtype')
    arrays = {key:array(bundle, result['arrays'][key], key) for key in ARRAYS}
    return dict(passed=True, cases=dict(CASE_COUNTS), qualified_case_counts=dict(QUALIFICATION_COUNTS),
        stored_array_count=8,
        inputs=represented_inputs(site, arrays), scalar=scalar_case(bundle, result, site, arrays),
        dtype=dtype_case(bundle, result, arrays), formula=formula_case(bundle, result),
        finite_differences=finite_differences(bundle, result, arrays, initial),
        Adam=adam_cases(bundle, result), recorded_wall_seconds=result['wall_seconds'],
        producer_or_ML_imported=False, full_neural_or_gradient_computation_replayed=False,
        complete_actual_result_originals_checked=True)
