"""Fixed uncommitted training trajectories; no quality evaluation or model selection."""
import time

import torch

from proposal_numerics import (HEAD_NAMES, adam_step, batched_logits, clipped_gradients,
    f64_bits, head_blocks, site_tensors, stats, text_loss, words)
from proposal_types import ArtifactRef, Milestone, canonical, digest, require

INITIAL_SHA = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'


def _packed(values):
    parts, layout, offset = [], [], 0
    for name, value in zip(HEAD_NAMES, values):
        raw = words(value)
        parts.append(raw)
        layout.append(dict(name=name, shape=list(value.shape), offset=offset,
                           bytes=len(raw), sha256=digest(raw)))
        offset += len(raw)
    require(offset == 1118464, 'Complete ordered two-head-block byte count differs')
    return b''.join(parts), layout


def _frozen_words(model):
    return tuple((name, words(value), value.requires_grad)
                 for name, value in model.blocks() if name not in HEAD_NAMES)


def _milestone(model, store, save_checkpoint, stage, step):
    item, layout = save_checkpoint(model, store, 'checkpoints/%s_%02d' % (stage, step))
    require(item['sha256'] == layout['sha256'] and item['bytes'] == 3308588,
            'Complete original checkpoint identity and coordinate count required')
    return Milestone(stage, step, ArtifactRef.from_dict(item), canonical(layout))


def supervised_trajectory(model, sites, labels, store, save_checkpoint, *, prefix='supervised'):
    """Run all 32 steps on one clone; return both saved endpoint references."""
    require(prefix == 'supervised', 'Frozen supervised namespace required')
    original, original_layout = model.checkpoint()
    require(digest(original) == INITIAL_SHA == sites.checkpoint_sha256
            and original_layout['sha256'] == INITIAL_SHA, 'Pilot-sealed initial model/sites required')
    before = _frozen_words(model)
    working = model.clone()
    parameters = head_blocks(working)
    feedback = dict(working.blocks())['base.flow1_w'][:, 21:37]
    require(bool((feedback == 0).all()), 'Zero feedback columns are required for frozen-site admission')
    inputs, targets, lengths = site_tensors(sites, labels)
    moments = (tuple(torch.zeros_like(p) for p in parameters),
               tuple(torch.zeros_like(p) for p in parameters))
    milestones = []
    for step in range(1, 33):
        store.check()
        started = time.monotonic()
        pre = [stats(p) for p in parameters]
        logits = batched_logits(parameters[0], parameters[1], inputs)
        loss = text_loss(logits, targets, lengths)
        gradients = tuple(torch.autograd.grad(loss, parameters, create_graph=False))
        clipped, norm, scale, scale32 = clipped_gradients(gradients)
        row = dict(schema='natural-proposal-supervised-adam-step-v1', step=step,
            optimized_blocks=list(HEAD_NAMES), optimized_coordinates=279616,
            whole_checkpoint_active_coordinates=827147, requires_grad_flags_changed=False,
            actual_serialized_reward_gradient_claimed=False, targets_used_only_in_loss=True,
            loss_f64_bits=f64_bits(loss.detach()), loss_f32_le=words(loss.detach()).hex(),
            raw_gradient_l2_f64_bits=f64_bits(norm), clip_scale_f64_bits=f64_bits(scale),
            clip_scale_f32_le=scale32, pre_parameter_stats=pre,
            raw_gradient_stats=[stats(g) for g in gradients],
            clipped_gradient_stats=[stats(g) for g in clipped],
            work=dict(site_rows=152, batched_head_calls=1, phase_calls=0,
                      original_scalar_head_calls=0, actual_codec_calls=0))
        if step in (8, 32):
            raw, layout = _packed(gradients)
            row['full_raw_gradient'] = store.write('gradients/supervised_%02d.f32le' % step,
                                                    raw, 4194304)
            row['gradient_layout'] = layout
        moments, operation = adam_step(parameters, clipped, moments, step)
        row.update(adam=operation, post_parameter_stats=[stats(p) for p in parameters],
            moment_m_stats=[stats(m) for m in moments[0]], moment_v_stats=[stats(v) for v in moments[1]])
        require(_frozen_words(working) == before, 'Nonhead parameter words or eligibility flags changed')
        row['all_nonhead_parameter_words_equal_initial'] = True
        if step in (8, 32):
            for tag, values in zip(('m', 'v'), moments):
                raw, layout = _packed(values)
                row['full_moment_'+tag] = store.write('moments/supervised_%02d_%s.f32le' % (step, tag),
                                                     raw, 4194304)
                row['moment_'+tag+'_layout'] = layout
            milestone = _milestone(working, store, save_checkpoint, 'supervised', step)
            row['milestone'] = milestone.as_dict()
            milestones.append(milestone)
        row.update(wall_seconds=time.monotonic()-started,
                   full_raw_gradient_and_moments_saved=step in (8, 32),
                   other_step_full_arrays_reconstructable_claimed=False)
        store.json('supervised/step_%02d.json' % step, row, 65536)
        del logits, loss, gradients, clipped
    require(model.checkpoint()[0] == original, 'Input anchor model changed during shadow trajectory')
    require(tuple(x.step for x in milestones) == (8, 32), 'Both fixed supervised endpoints required')
    return tuple(milestones)


def joint_trajectory(anchor_model, training_packets, api, store, save_checkpoint, *, prefix='joint'):
    """Two original full-gradient updates; step two always uses uncommitted step one."""
    require(prefix == 'joint' and len(training_packets) == 8, 'Fixed joint namespace/eight training packets')
    original = anchor_model.checkpoint()[0]
    working = anchor_model.clone()
    head_blocks(working)
    milestones = []
    for step in (1, 2):
        store.check()
        started, counts = time.monotonic(), dict(working.counts)
        old_sha = digest(working.checkpoint()[0])
        values, raw, metadata, scale = api.gradient(working, training_packets)
        require(metadata['active_coordinates'] == 827147 and len(raw) == 3308588,
                'Original complete joint gradient required')
        metadata = dict(metadata)
        metadata['full_gradient'] = store.write('gradients/joint_%02d.f32le' % step, raw, 4194304)
        metadata['calls'] = {key: working.counts[key]-counts[key] for key in counts}
        metadata['gradient_seconds'] = time.monotonic()-started
        store.json('gradients/joint_%02d.layout.json' % step, metadata, 32768)
        candidate, projection = api.update(working, values, scale)
        milestone = _milestone(candidate, store, save_checkpoint, 'joint', step)
        row = dict(schema='natural-proposal-joint-shadow-step-v1', step=step,
            old_checkpoint_sha256=old_sha, initial_warmup_anchor_sha256=digest(original),
            preceding_uncommitted_candidate_used=step == 2,
            original_gradient=metadata, original_projection=projection,
            milestone=milestone.as_dict(), actual_gate_evaluated_here=False,
            committed_here=False, wall_seconds=time.monotonic()-started)
        store.json('joint/step_%02d.json' % step, row, 65536)
        milestones.append(milestone)
        working = candidate
        del values, raw
    require(anchor_model.checkpoint()[0] == original, 'Warmup anchor changed during shadow trajectory')
    return tuple(milestones)
