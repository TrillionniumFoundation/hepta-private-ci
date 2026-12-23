"""Independent F32 layout/finite-word checks; no autograd or update replay."""
import math
import struct

from audit_bundle import descriptor, need, sha

FUSION = 'typed-text-image-audio-video-4x768-to-4x4-v2'
ARMS = ('plain', 'phase_fixed', 'phase_trainable')
BASE = (
    ('base.adapter_w', (4, 4, 768)), ('base.adapter_b', (4, 4)),
    ('base.flow1_w', (32, 44)), ('base.flow1_b', (32,)),
    ('base.flow2_w', (16, 32)), ('base.flow2_b', (16,)),
    ('base.policy_w', (5, 22)), ('base.policy_b', (5,)),
    ('base.head0_w', (16448, 16)), ('base.head0_b', (16448,)),
    ('base.head1_w', (3072, 16)), ('base.head1_b', (3072,)),
    ('base.head2_w', (16000, 16)), ('base.head2_b', (16000,)),
    ('base.head3_w', (12288, 16)), ('base.head3_b', (12288,)))
BODY = (('phase.bias_0', (4,)), ('phase.U_1', (4, 4)), ('phase.bias_1', (4,)))
BASE_PARAMETERS = 827123


def shapes(arm, active=False):
    need(arm in ARMS and type(active) is bool, 'Exact architecture/activity selection')
    return BASE + (BODY if arm != 'plain' and (not active or arm == 'phase_trainable') else ())


def count(rows):
    return sum(math.prod(shape) for _name, shape in rows)


def finite_words(raw, bound=None):
    need(type(raw) is bytes and len(raw) > 0 and len(raw) % 4 == 0, 'Whole F32LE words')
    minimum, maximum = math.inf, -math.inf
    for (value,) in struct.iter_unpack('<f', raw):
        need(math.isfinite(value), 'Every stored F32 word is finite')
        if bound is not None:
            need(abs(value) <= bound, 'Stored parameter lies in its declared box')
        minimum, maximum = min(minimum, value), max(maximum, value)
    return dict(minimum=minimum, maximum=maximum, coordinates=len(raw)//4)


def layout_block(row, name, shape, offset, gradient=False, active=True):
    keys = {'name', 'shape', 'offset', 'bytes', 'sha256' if gradient else 'requires_grad'}
    need(type(row) is dict and set(row) == keys and row['name'] == name
         and type(row['shape']) is list and all(type(v) is int for v in row['shape'])
         and row['shape'] == list(shape) and type(row['offset']) is int
         and row['offset'] == offset and type(row['bytes']) is int
         and row['bytes'] == 4*math.prod(shape), 'Exact ordered complete parameter block layout')
    if not gradient:
        need(row['requires_grad'] is active, 'Arm activity flag for every stored parameter block')
    return row['bytes']


def verify_checkpoint(raw, layout, arm):
    rows = shapes(arm)
    required = {'schema', 'arm', 'layout', 'parameters', 'active_parameters',
                'original_initial_fusion', 'sha256'}
    if arm != 'plain':
        required.add('phase')
    need(type(raw) is bytes and type(layout) is dict and set(layout) == required
         and layout['schema'] == 'natural-phase-complete-f32-checkpoint-v1'
         and layout['arm'] == arm and layout['original_initial_fusion'] == FUSION
         and layout['sha256'] == sha(raw), 'Complete checkpoint schema and whole-byte identity')
    need(count(BASE) == BASE_PARAMETERS and count(BODY) == 24
         and len(raw) == 4*count(rows) and type(layout['parameters']) is int
         and layout['parameters'] == count(rows) and type(layout['active_parameters']) is int
         and layout['active_parameters'] == count(shapes(arm, active=True)),
         'Exact full and active parameter coordinate counts')
    need(type(layout['layout']) is list and len(layout['layout']) == len(rows),
         'All stored blocks appear once in original order')
    offset, blocks = 0, []
    for row, (name, shape) in zip(layout['layout'], rows):
        active = not name.startswith('phase.') or arm == 'phase_trainable'
        size = layout_block(row, name, shape, offset, active=active)
        part = raw[offset:offset+size]
        bounds = 1 if name == 'phase.U_1' else 4
        observed = finite_words(part, bounds)
        blocks.append(dict(name=name, shape=list(shape), offset=offset, bytes=size,
            sha256=sha(part), requires_grad=active, stored_box=[-bounds,bounds], **observed))
        offset += size
    need(offset == len(raw), 'No trailing or omitted checkpoint words')
    if arm != 'plain':
        phase = layout['phase']
        need(type(phase) is dict and set(phase) == {'steps','held_U_0','center','scale',
             'signature_repr','internal_dtype','parameter_dtype','train_body'}
             and type(phase['steps']) is int and phase['steps'] == 4
             and phase['held_U_0'] == [[0.0]]*4 and phase['center'] == -0.2
             and phase['scale'] == 0.1 and phase['internal_dtype'] == 'binary64'
             and phase['parameter_dtype'] == 'F32LE'
             and phase['train_body'] is (arm == 'phase_trainable')
             and type(phase['signature_repr']) is str
             and 0 < len(phase['signature_repr']) <= 8192, 'Recorded fixed phase architecture')
    return dict(arm=arm, parameters=count(rows), active_parameters=count(shapes(arm,active=True)),
        bytes=len(raw), whole_sha256=sha(raw), base_sha256=sha(raw[:4*BASE_PARAMETERS]),
        body_sha256=sha(raw[4*BASE_PARAMETERS:]) if arm != 'plain' else None,
        blocks=blocks, all_stored_words_finite=True, all_declared_parameter_boxes_checked=True,
        recorded_only=['Parameter registration/activity and engine signature describe original metadata.',
                       'Seed replay, neural state, unsaved tensors and optimizer equations are not checked.'])


def f64_record(word):
    need(type(word) is str and len(word) == 16
         and all(c in '0123456789abcdef' for c in word), 'Exact big-endian binary64 scalar words')
    value = struct.unpack('>d', bytes.fromhex(word))[0]
    need(math.isfinite(value), 'Finite recorded binary64 scalar')
    return value


def verify_gradient(raw, metadata, arm):
    rows = shapes(arm, active=True)
    required = {'schema','blocks','active_coordinates','frozen_blocks_not_requested',
        'surrogate_value_f64_bits','gradient_l2_f64_bits','scale_f64_bits','step',
        'global_norm_cap','full_active_gradient_arrays_saved','actual_serialized_gradient_claimed','calls'}
    training = {'gradient_seconds','full_gradient'}
    need(type(raw) is bytes and type(metadata) is dict
         and set(metadata) in (required, required|training)
         and metadata['schema'] == 'natural-phase-active-gradient-v1',
         'Exact complete active gradient schema')
    need(len(raw) == 4*count(rows) and type(metadata['active_coordinates']) is int
         and metadata['active_coordinates'] == count(rows)
         and metadata['frozen_blocks_not_requested'] == ([name for name,_ in BODY] if arm == 'phase_fixed' else [])
         and metadata['step'] == '1/8' and metadata['global_norm_cap'] == '1'
         and metadata['full_active_gradient_arrays_saved'] is True
         and metadata['actual_serialized_gradient_claimed'] is False,
         'Complete active coordinates and explicit frozen-gradient omission')
    need(type(metadata['blocks']) is list and len(metadata['blocks']) == len(rows),
         'One saved gradient block per active parameter block')
    blocks, offset = [], 0
    for row, (name, shape) in zip(metadata['blocks'], rows):
        size = layout_block(row,name,shape,offset,gradient=True)
        part = raw[offset:offset+size]
        need(row['sha256'] == sha(part), 'Exact original gradient block words')
        observed = finite_words(part)
        blocks.append(dict(name=name,shape=list(shape),offset=offset,bytes=size,sha256=sha(part),**observed))
        offset += size
    need(offset == len(raw), 'No trailing or omitted active gradient words')
    scalar = {key:f64_record(metadata[key]) for key in
        ('surrogate_value_f64_bits','gradient_l2_f64_bits','scale_f64_bits')}
    need(scalar['gradient_l2_f64_bits'] >= 0 and 0 < scalar['scale_f64_bits'] <= 0.125,
         'Finite nonnegative recorded norm and bounded positive proposal scale')
    expected_calls = dict(initial=8,head=608,policy=72,advance=64,
                          phase_rows=0 if arm == 'plain' else 8)
    calls = metadata['calls']
    need(type(calls) is dict and calls == expected_calls
         and all(type(v) is int for v in calls.values()), 'Recorded full eight-context soft-tree call counts')
    if training <= set(metadata):
        need(type(metadata['gradient_seconds']) in (int,float)
             and math.isfinite(metadata['gradient_seconds']) and metadata['gradient_seconds'] >= 0,
             'Finite nonnegative recorded gradient timing')
        saved = descriptor(metadata['full_gradient'])
        need(saved['name'].startswith('gradients/') and saved['name'].endswith('.f32le')
             and saved['bytes'] == len(raw) and saved['sha256'] == sha(raw),
             'Complete training gradient descriptor identity')
    return dict(arm=arm,active_coordinates=count(rows),bytes=len(raw),whole_sha256=sha(raw),
        blocks=blocks,all_saved_words_finite=True,
        frozen_blocks_not_requested=list(metadata['frozen_blocks_not_requested']),
        recorded_calls=dict(calls),recorded_f64_scalars=scalar,
        recorded_only=['Norm reduction, surrogate scalar, scale formula and autograd execution are not replayed.',
                       'Finite complete saved gradients do not independently establish derivative correctness.'])


def compare_initial_checkpoints(checkpoints):
    """Compare three actual stored initial states, without seed/forward replay."""
    need(type(checkpoints) is dict and set(checkpoints) == set(ARMS), 'All three actual initial checkpoints')
    checked = {}
    for arm in ARMS:
        need(type(checkpoints[arm]) in (tuple,list) and len(checkpoints[arm]) == 2,
             'Original checkpoint bytes and metadata pair')
        checked[arm] = verify_checkpoint(*checkpoints[arm], arm)
    raw = {arm:checkpoints[arm][0] for arm in ARMS}
    need(raw['plain'] == raw['phase_fixed'][:4*BASE_PARAMETERS]
         == raw['phase_trainable'][:4*BASE_PARAMETERS], 'All three stored base initial words are identical')
    need(raw['phase_fixed'] == raw['phase_trainable'], 'Fixed/trainable initial base and body words are identical')
    return dict(base_words_equal=True,fixed_trainable_all_words_equal=True,
        base_sha256=checked['plain']['base_sha256'],
        phase_whole_sha256=checked['phase_fixed']['whole_sha256'],
        initial_forward_laws_equal_claimed=False,seed_replay_claimed=False)
