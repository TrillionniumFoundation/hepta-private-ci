"""Stored checkpoint, fixed head trajectory metadata, and full joint update audit."""
import json
import math

from audit_bundle import need, sha
from audit_state import verify_checkpoint, verify_gradient, f64_record
from audit_proposal_numeric import (HEADS, close_norm, clipped_bytes, exact_ref, f32_record,
    f32_word, f64_word, finite_time, norm, packed_head, update_block, values,
    same, verify_adam, verify_stats)

INITIAL_SHA = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'
BASE_SHA = 'd82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348'


def plain_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')


def checkpoint(bundle, stem):
    raw = bundle.read('checkpoints/'+stem+'.f32le')
    layout = bundle.json('checkpoints/'+stem+'.layout.json', 16384)
    checked = verify_checkpoint(raw, layout, 'phase_trainable')
    rows = {row['name']: row for row in layout['layout']}
    parts = {name: raw[row['offset']:row['offset']+row['bytes']] for name, row in rows.items()}
    return dict(raw=raw, layout=layout, checked=checked, rows=rows, parts=parts,
                descriptor=bundle.files['checkpoints/'+stem+'.f32le'])


def initial_checkpoint(bundle):
    result = checkpoint(bundle, 'initial')
    need(result['checked']['whole_sha256'] == INITIAL_SHA
         and result['checked']['base_sha256'] == BASE_SHA,
         'Fixed pilot-sealed initial full/base words')
    matrix = result['parts']['base.flow1_w']
    for row in range(32):
        start = 4*(44*row+21)
        need(matrix[start:start+64] == bytes(64),
             'Every frozen feedback coefficient is exact positive-zero F32')
    return result


def milestone(record, stage, step, saved):
    expected = dict(stage=stage, step=step, checkpoint=saved['descriptor'], layout=saved['layout'],
                    layout_canonical_sha256=sha(plain_json(saved['layout'])))
    same(record, expected, 'Complete milestone checkpoint/layout identity')


def head_trajectory(bundle, initial):
    candidates = {step: checkpoint(bundle, 'supervised_%02d' % step) for step in (8, 32)}
    for candidate in candidates.values():
        for name, raw in initial['parts'].items():
            if name not in dict(HEADS):
                need(candidate['parts'][name] == raw, 'Every nonhead saved parameter word unchanged')
        need(candidate['layout'] == dict(initial['layout'], sha256=candidate['descriptor']['sha256']),
             'Head milestone preserves complete architecture/layout metadata')
    common = {'schema', 'step', 'optimized_blocks', 'optimized_coordinates',
        'whole_checkpoint_active_coordinates', 'requires_grad_flags_changed',
        'actual_serialized_reward_gradient_claimed', 'targets_used_only_in_loss',
        'loss_f64_bits', 'loss_f32_le', 'raw_gradient_l2_f64_bits', 'clip_scale_f64_bits',
        'clip_scale_f32_le', 'pre_parameter_stats', 'raw_gradient_stats', 'clipped_gradient_stats',
        'work', 'adam', 'post_parameter_stats', 'moment_m_stats', 'moment_v_stats',
        'all_nonhead_parameter_words_equal_initial', 'wall_seconds',
        'full_raw_gradient_and_moments_saved', 'other_step_full_arrays_reconstructable_claimed'}
    extra = {'full_raw_gradient', 'gradient_layout', 'full_moment_m', 'moment_m_layout',
             'full_moment_v', 'moment_v_layout', 'milestone'}
    previous, summaries = None, []
    for step in range(1, 33):
        row = bundle.json('supervised/step_%02d.json' % step, 65536)
        saved = step in candidates
        need(type(row) is dict and set(row) == common | (extra if saved else set())
             and row['schema'] == 'natural-proposal-supervised-adam-step-v1'
             and type(row['step']) is int and row['step'] == step
             and row['optimized_blocks'] == [name for name, _ in HEADS]
             and type(row['optimized_coordinates']) is int and row['optimized_coordinates'] == 279616
             and type(row['whole_checkpoint_active_coordinates']) is int
             and row['whole_checkpoint_active_coordinates'] == 827147,
             'Every fixed ordered head step and exact metadata schema')
        for field in ('requires_grad_flags_changed', 'actual_serialized_reward_gradient_claimed',
                      'other_step_full_arrays_reconstructable_claimed'):
            need(row[field] is False, 'Head training scope and unsaved-array boundary')
        need(row['targets_used_only_in_loss'] is True
             and row['all_nonhead_parameter_words_equal_initial'] is True
             and row['full_raw_gradient_and_moments_saved'] is saved,
             'Head-step declared target/freeze/retention scope')
        need(row['work'] == dict(site_rows=152, batched_head_calls=1, phase_calls=0,
             original_scalar_head_calls=0, actual_codec_calls=0)
             and all(type(x) is int for x in row['work'].values()),
             'Exact recorded fixed-site work per step')
        loss = f32_record(row['loss_f32_le'])
        need(loss > 0 and row['loss_f64_bits'] == f64_word(loss),
             'Same represented positive F32 proxy loss in both scalar encodings')
        recorded_norm = f64_record(row['raw_gradient_l2_f64_bits'])
        scale = 1.0/max(1.0, recorded_norm)
        need(recorded_norm >= 0 and row['clip_scale_f64_bits'] == f64_word(scale)
             and row['clip_scale_f32_le'] == f32_word(scale).hex(),
             'Exact stored norm-to-clip scalar formula and F32 cast')
        scale32 = f32_record(row['clip_scale_f32_le'])
        need(scale32 > 0, 'Positive represented clip multiplier')
        field_names = ('pre_parameter_stats', 'raw_gradient_stats', 'clipped_gradient_stats',
                       'post_parameter_stats', 'moment_m_stats', 'moment_v_stats')
        for field in field_names:
            rows = row[field]
            need(type(rows) is list and len(rows) == 2, 'All two-block step summaries')
            for record, (_, shape) in zip(rows, HEADS):
                verify_stats(record, shape,
                    bound=4 if field in ('pre_parameter_stats', 'post_parameter_stats') else None,
                    nonnegative=field == 'moment_v_stats')
        summed_norm = math.sqrt(sum(f64_record(x['l2_f64_bits'])**2
                                    for x in row['raw_gradient_stats']))
        close_norm(recorded_norm, summed_norm, 279616)
        if previous is not None:
            need(row['pre_parameter_stats'] == previous,
                 'Exact prior-post to next-pre parameter metadata/hash chain')
        else:
            for record, (name, shape) in zip(row['pre_parameter_stats'], HEADS):
                verify_stats(record, shape, initial['parts'][name], bound=4)
        if scale32 == 1.0:
            need(row['clipped_gradient_stats'] == row['raw_gradient_stats'],
                 'Unit clipping multiplier preserves exact complete statistics')
        verify_adam(row['adam'], step)
        finite_time(row['wall_seconds'])
        saved_check = []
        if saved:
            raw = exact_ref(bundle, row['full_raw_gradient'], 'gradients/supervised_%02d.f32le' % step)
            gradients = packed_head(raw, row['gradient_layout'])
            true_norm = norm(tuple(value for part in gradients for value in values(part)))
            close_norm(recorded_norm, true_norm, 279616)
            for part, raw_stat, clipped_stat, (_, shape) in zip(
                    gradients, row['raw_gradient_stats'], row['clipped_gradient_stats'], HEADS):
                verify_stats(raw_stat, shape, part)
                verify_stats(clipped_stat, shape, clipped_bytes(part, scale32))
            for kind in ('m', 'v'):
                original = exact_ref(bundle, row['full_moment_'+kind],
                                     'moments/supervised_%02d_%s.f32le' % (step, kind))
                parts = packed_head(original, row['moment_'+kind+'_layout'])
                for part, record, (_, shape) in zip(parts, row['moment_'+kind+'_stats'], HEADS):
                    verify_stats(record, shape, part, nonnegative=kind == 'v')
            candidate = candidates[step]
            milestone(row['milestone'], 'supervised', step, candidate)
            for record, (name, shape) in zip(row['post_parameter_stats'], HEADS):
                verify_stats(record, shape, candidate['parts'][name], bound=4)
            saved_check = ['checkpoint', 'raw_gradient', 'clipped_gradient_reconstruction', 'moment_m', 'moment_v']
        summaries.append(dict(step=step, stored_arrays_checked=saved_check,
            metadata_sha256=bundle.files['supervised/step_%02d.json' % step]['sha256'],
            recorded_loss=loss, recorded_gradient_norm=recorded_norm,
            recorded_wall_seconds=row['wall_seconds']))
        previous = row['post_parameter_stats']
    return candidates, dict(steps=32, complete_saved_milestones=[8, 32],
        coordinate_count=279616, statistics_rows=32*12, steps_metadata=summaries,
        saved_arrays_finite_layout_hash_extrema_and_norm_checked=True,
        every_recorded_Adam_scalar_and_parameter_hash_link_checked=True,
        full_internal_32_step_Adam_numeric_replay=False,
        unsaved_parameter_gradient_and_moment_words_cannot_be_reconstructed=True)


def joint_trajectory(bundle, warm):
    previous, candidates, summaries = warm, {}, []
    for step in (1, 2):
        candidate = checkpoint(bundle, 'joint_%02d' % step)
        need(candidate['layout'] == dict(warm['layout'], sha256=candidate['descriptor']['sha256']),
             'Joint checkpoint architecture remains fixed')
        metadata = bundle.json('gradients/joint_%02d.layout.json' % step, 32768)
        raw = exact_ref(bundle, metadata['full_gradient'], 'gradients/joint_%02d.f32le' % step)
        gradient = verify_gradient(raw, metadata, 'phase_trainable')
        row = bundle.json('joint/step_%02d.json' % step, 65536)
        need(type(row) is dict and set(row) == {'schema', 'step', 'old_checkpoint_sha256',
             'initial_warmup_anchor_sha256', 'preceding_uncommitted_candidate_used', 'original_gradient',
             'original_projection', 'milestone', 'actual_gate_evaluated_here', 'committed_here', 'wall_seconds'}
             and row['schema'] == 'natural-proposal-joint-shadow-step-v1'
             and type(row['step']) is int and row['step'] == step
             and row['old_checkpoint_sha256'] == previous['descriptor']['sha256']
             and row['initial_warmup_anchor_sha256'] == warm['descriptor']['sha256']
             and row['preceding_uncommitted_candidate_used'] is (step == 2)
             and row['original_gradient'] == metadata
             and row['actual_gate_evaluated_here'] is False and row['committed_here'] is False,
             'Two-step uncommitted complete joint trajectory and original metadata chain')
        milestone(row['milestone'], 'joint', step, candidate)
        finite_time(row['wall_seconds'])
        need(row['wall_seconds'] >= metadata['gradient_seconds'], 'Recorded nested timing order')
        recorded_norm = f64_record(metadata['gradient_l2_f64_bits'])
        true_norm = norm(values(raw))
        norm_check = close_norm(recorded_norm, true_norm, 827147)
        scale = 0.125/max(1.0, recorded_norm)
        need(metadata['scale_f64_bits'] == f64_word(scale),
             'Original exact F64 step/norm scale formula')
        projections = row['original_projection']
        need(type(projections) is list and len(projections) == len(metadata['blocks']),
             'Every active original projection block')
        updates = []
        for block, projection in zip(metadata['blocks'], projections):
            name = block['name']
            bound = 1 if name == 'phase.U_1' else 4
            part = raw[block['offset']:block['offset']+block['bytes']]
            check = update_block(previous['parts'][name], part, candidate['parts'][name], scale, bound)
            need(type(projection) is dict and set(projection) == {'name', 'box', 'projected_coordinates',
                 'gradient_l2', 'update_l2'} and projection['name'] == name
                 and projection['box'] == [-bound, bound]
                 and all(type(x) is int for x in projection['box'])
                 and type(projection['projected_coordinates']) is int
                 and projection['projected_coordinates'] == check['projected_coordinates'],
                 'Exact independent joint projection count/box')
            close_norm(projection['gradient_l2'], check['gradient_reference_l2'], check['coordinates'])
            close_norm(projection['update_l2'], check['update_reference_l2'], check['coordinates'])
            updates.append(dict(name=name, **check))
        summaries.append(dict(step=step, gradient=gradient, gradient_norm=norm_check,
            all_original_update_words_reproduced=True, blocks=updates,
            autograd_derivative_or_original_neural_forward_replayed=False))
        previous, candidates[step] = candidate, candidate
    return candidates, dict(steps=2, initial_warmup_anchor=warm['descriptor'],
        uncommitted_first_candidate_used_for_second_step=True, complete_F32_updates_bitwise_replayed=True,
        steps_audit=summaries)
