"""Synthetic complete stored training arrays; no neural loss or producer imports."""
from fractions import Fraction as F
import hashlib
import json
import math
import struct

from audit_fixture_io import FixtureBundle
from audit_state import BASE, BODY

HEADS = (('base.head0_w', (16448, 16)), ('base.head0_b', (16448,)))


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def f(value):
    return struct.unpack('<f', struct.pack('<f', value))[0]


def d(value):
    return struct.pack('>d', float(value)).hex()


def plain(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def stats(raw, shape):
    data = tuple(x[0] for x in struct.iter_unpack('<f', raw))
    return dict(shape=list(shape), count=len(data), bytes=len(raw), sha256=h(raw), finite=True,
        finite_count=len(data), min_f64_bits=d(min(data)), max_f64_bits=d(max(data)),
        l2_f64_bits=d(math.sqrt(math.fsum(x*x for x in data))),
        linf_f64_bits=d(max(abs(x) for x in data)))


def full_layout(raw):
    rows, offset = [], 0
    for name, shape in BASE+BODY:
        size = 4*math.prod(shape)
        rows.append(dict(name=name, shape=list(shape), offset=offset, bytes=size, requires_grad=True))
        offset += size
    assert offset == len(raw) == 3308588
    return dict(schema='natural-phase-complete-f32-checkpoint-v1', arm='phase_trainable', layout=rows,
        parameters=827147, active_parameters=827147,
        original_initial_fusion='typed-text-image-audio-video-4x768-to-4x4-v2', sha256=h(raw),
        phase=dict(steps=4, held_U_0=[[0.0]]*4, center=-0.2, scale=0.1,
            signature_repr='SYNTHETIC_NO_ENGINE_EXECUTED', internal_dtype='binary64',
            parameter_dtype='F32LE', train_body=True))


def save_checkpoint(bundle, stage, raw):
    layout = full_layout(raw)
    descriptor = bundle.write('checkpoints/'+stage+'.f32le', raw)
    bundle.save('checkpoints/'+stage+'.layout.json', layout)
    rows = {row['name']:row for row in layout['layout']}
    return dict(raw=raw, layout=layout, descriptor=descriptor, rows=rows,
        parts={name:raw[row['offset']:row['offset']+row['bytes']] for name, row in rows.items()})


def initial(bundle):
    raw = bytearray(3308588)
    rows = {row['name']:row for row in full_layout(raw)['layout']}
    for name, value in (('base.adapter_w', 3.99), ('base.head0_w', 0.1),
                        ('base.head0_b', 0.5), ('phase.U_1', 0.99)):
        struct.pack_into('<f', raw, rows[name]['offset'], value)
    return save_checkpoint(bundle, 'initial', bytes(raw))


def scalar_constants(step):
    constants = dict(beta1=F(9,10), beta2=F(999,1000), one_minus_beta1=F(1,10),
        one_minus_beta2=F(1,1000), correction1=1-F(9,10)**step,
        correction2=1-F(999,1000)**step, learning_rate=F(1,32), epsilon=F(1,100000000))
    return {key+'_f32_le':struct.pack('<f', float(value)).hex() for key, value in constants.items()}


def packed_layout(raw):
    offset, rows = 0, []
    for name, shape in HEADS:
        size = 4*math.prod(shape)
        rows.append(dict(name=name, shape=list(shape), offset=offset, bytes=size,
                         sha256=h(raw[offset:offset+size])))
        offset += size
    return rows


def milestone(candidate, stage, step):
    return dict(stage=stage, step=step, checkpoint=candidate['descriptor'],
        layout=candidate['layout'], layout_canonical_sha256=h(plain(candidate['layout'])))


def head_fixture(root):
    bundle = FixtureBundle(root)
    anchor = initial(bundle)
    pre = [stats(anchor['parts'][name], shape) for name, shape in HEADS]
    zeros = [bytes(4*math.prod(shape)) for _, shape in HEADS]
    zero_stats = [stats(raw, shape) for raw, (_, shape) in zip(zeros, HEADS)]
    all_zero, layout = b''.join(zeros), packed_layout(b''.join(zeros))
    for step in range(1, 33):
        row = dict(schema='natural-proposal-supervised-adam-step-v1', step=step,
            optimized_blocks=[name for name, _ in HEADS], optimized_coordinates=279616,
            whole_checkpoint_active_coordinates=827147, requires_grad_flags_changed=False,
            actual_serialized_reward_gradient_claimed=False, targets_used_only_in_loss=True,
            loss_f64_bits=d(1), loss_f32_le=struct.pack('<f', 1).hex(),
            raw_gradient_l2_f64_bits=d(0), clip_scale_f64_bits=d(1),
            clip_scale_f32_le=struct.pack('<f', 1).hex(), pre_parameter_stats=pre,
            raw_gradient_stats=zero_stats, clipped_gradient_stats=zero_stats,
            work=dict(site_rows=152, batched_head_calls=1, phase_calls=0,
                      original_scalar_head_calls=0, actual_codec_calls=0),
            adam=dict(step=step, **scalar_constants(step), projected_coordinates=[0, 0],
                      moment_reset=False, fused_add_multiply_or_torch_optimizer_used=False),
            post_parameter_stats=pre, moment_m_stats=zero_stats, moment_v_stats=zero_stats,
            all_nonhead_parameter_words_equal_initial=True, wall_seconds=0.01,
            full_raw_gradient_and_moments_saved=step in (8, 32),
            other_step_full_arrays_reconstructable_claimed=False)
        if step in (8, 32):
            row['full_raw_gradient'] = bundle.write('gradients/supervised_%02d.f32le'%step, all_zero)
            row['gradient_layout'] = layout
            for kind in ('m', 'v'):
                row['full_moment_'+kind] = bundle.write('moments/supervised_%02d_%s.f32le'%(step, kind), all_zero)
                row['moment_'+kind+'_layout'] = layout
            candidate = save_checkpoint(bundle, 'supervised_%02d'%step, anchor['raw'])
            row['milestone'] = milestone(candidate, 'supervised', step)
        bundle.save('supervised/step_%02d.json'%step, row)
    bundle.save('FIXTURE_SCOPE.json', dict(synthetic=True, original_initial_seals_mocked=True,
        real_neural_loss_or_derivative_claimed=False, constant_loss_zero_gradient_proxy=True,
        original_source_or_training_outcome_read=False))
    return bundle, anchor


def joint_fixture(root):
    bundle = FixtureBundle(root)
    anchor = initial(bundle)
    previous = anchor
    for step in (1, 2):
        gradient = bytearray(3308588)
        gvalue = -2.0 if step == 1 else 1.0
        for name in ('base.adapter_w', 'phase.U_1'):
            struct.pack_into('<f', gradient, previous['rows'][name]['offset'], gvalue)
        norm = math.sqrt(2*gvalue*gvalue)
        scale = 0.125/max(1, norm)
        scale32 = f(scale)
        proposed = bytearray(previous['raw'])
        projections, blocks = [], []
        for row in previous['layout']['layout']:
            name, start, size = row['name'], row['offset'], row['bytes']
            bound = 1 if name == 'phase.U_1' else 4
            part = bytes(gradient[start:start+size])
            old = tuple(x[0] for x in struct.iter_unpack('<f', previous['raw'][start:start+size]))
            grad = tuple(x[0] for x in struct.iter_unpack('<f', part))
            changes, count = [], 0
            for index, (p, g) in enumerate(zip(old, grad)):
                value = f(p-f(scale32*g))
                count += abs(value) > bound
                new = max(-bound, min(bound, value))
                struct.pack_into('<f', proposed, start+4*index, new)
                changes.append(f(new-p))
            projections.append(dict(name=name, box=[-bound, bound], projected_coordinates=count,
                gradient_l2=math.sqrt(math.fsum(g*g for g in grad)),
                update_l2=math.sqrt(math.fsum(x*x for x in changes))))
            blocks.append(dict(name=name, shape=row['shape'], offset=start, bytes=size, sha256=h(part)))

        grad_item = bundle.write('gradients/joint_%02d.f32le'%step, bytes(gradient))
        metadata = dict(schema='natural-phase-active-gradient-v1', blocks=blocks,
            active_coordinates=827147, frozen_blocks_not_requested=[],
            surrogate_value_f64_bits=d(1), gradient_l2_f64_bits=d(norm), scale_f64_bits=d(scale),
            step='1/8', global_norm_cap='1', full_active_gradient_arrays_saved=True,
            actual_serialized_gradient_claimed=False, full_gradient=grad_item,
            calls=dict(initial=8, head=608, policy=72, advance=64, phase_rows=8), gradient_seconds=0.01)
        bundle.save('gradients/joint_%02d.layout.json'%step, metadata)
        candidate = save_checkpoint(bundle, 'joint_%02d'%step, bytes(proposed))
        bundle.save('joint/step_%02d.json'%step, dict(schema='natural-proposal-joint-shadow-step-v1',
            step=step, old_checkpoint_sha256=previous['descriptor']['sha256'],
            initial_warmup_anchor_sha256=anchor['descriptor']['sha256'],
            preceding_uncommitted_candidate_used=step == 2, original_gradient=metadata,
            original_projection=projections, milestone=milestone(candidate, 'joint', step),
            actual_gate_evaluated_here=False, committed_here=False, wall_seconds=0.02))
        previous = candidate
    bundle.save('FIXTURE_SCOPE.json', dict(synthetic=True, original_initial_seals_mocked=True,
        full_19_block_F32_old_gradient_new_buffers_retained=True,
        actual_neural_gradient_correctness_claimed=False, real_model_or_data_used=False))
    return bundle, anchor
