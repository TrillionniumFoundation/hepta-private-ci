"""Original Direct-after words plus the two already saved reference arrays."""
from pathlib import Path
import hashlib
import json
import numpy as np
import mm4_restore
import text_block as text
import modal_actuators as actuator
import visible_modal_critic as critic
import modal_proposals as proposals
from mm4_inputs import file_read
from modal_recording import cost
from natural400_common import owned

AFTER_ACTUATOR = 'ee6bd49d86a8bdc4afcd0d2b44678d0820d1cda443d661fdd7eef1ea6a9c1db8'
AFTER_CRITIC = '51a25426ff497f68077add557ab5a5953f1c9fa26f4b92b5e91e94630ff63a08'
BASE_ID = 'f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
KERNEL_ID = '6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'


def local_pin(source, descriptor):
    if type(descriptor) is not dict or not {'file', 'bytes', 'sha256'} <= set(descriptor):
        raise ValueError('Exact frozen local input descriptor')
    name = Path(descriptor['file'])
    if name.is_absolute() or '..' in name.parts:
        raise ValueError('Source-owned immutable input file')
    return {'path': str((Path(source) / name).absolute()),
            'bytes': descriptor['bytes'], 'sha256': descriptor['sha256']}


def raw_block(value):
    return {'shape': list(value.shape), 'dtype': value.dtype.str,
            'bytes': value.nbytes, 'sha256': hashlib.sha256(value.tobytes(order='C')).hexdigest()}


def freeze_words(base, kernel, owner, control):
    arrays = proposals.arrays(owner, control)
    return {'base_identity': base.identity, 'kernel_identity': kernel.source_id,
            'base': {n: a.tobytes(order='C') for n, a in mm4_restore.arrays(base).items()},
            'kernel_weight': kernel.weight.tobytes(order='C'),
            'kernel_bias': kernel.bias.tobytes(order='C'),
            'nontext': {n: a.tobytes(order='C') for n, a in arrays.items() if not n.startswith('T_')},
            'beta_word': owner.beta.hex(), 'owner_source': owner.source_manifest_sha256}


def require_frozen(base, kernel, owner, control, frozen):
    if freeze_words(base, kernel, owner, control) != frozen:
        raise ValueError('Original old23/kernel/nine nontext blocks/beta/source words changed')


def _raw_array(raw, shape):
    # Request already retains complete raw F64 bytes; post-return checks follow.
    return owned(np.frombuffer(raw, dtype='<f8').reshape(shape))


def restore_candidate(base, kernel, source, data, original_meta, *, recorder):
    if base.identity != BASE_ID or kernel.source_id != KERNEL_ID or recorder.rows:
        raise ValueError('Original exact base/kernel and a fresh 23-call owner ledger')
    after = data['original_after_metadata']
    if (after['actuator_identity'] != AFTER_ACTUATOR or after['critic_identity'] != AFTER_CRITIC
            or set(after['blocks']) != set(proposals.NAMES)):
        raise ValueError('Exact original Direct-after complete11')
    raw = recorder.call('fixed.after_npz_read', cost(), file_read,
                        local_pin(source, data['files']['after_npz']), 1 << 20)
    parts = recorder.call('fixed.after_npz_members', cost(), mm4_restore._members,
                          raw, proposals.NAMES, 11)
    arrays = {}
    for name in proposals.NAMES:
        pin = after['blocks'][name]
        arrays[name] = recorder.call('fixed.after_array', cost(), mm4_restore._array,
                                    parts[name], tuple(pin['shape']))
        if raw_block(arrays[name]) != pin:
            raise ValueError('Original saved Direct-after array identity: ' + name)
    inherited = original_meta['owners']['shared']
    beta = float.fromhex(inherited['beta_hex'])
    owner_source = inherited['actuator_source_manifest_sha256']
    old_text = recorder.call('fixed.old_text_owner', cost(), text.make_owner, base,
        arrays['T_weight'], arrays['T_bias'], beta=beta, source_manifest_sha256=owner_source)
    old_owner = recorder.call('fixed.old_actuator_owner', cost(), actuator.make_owner,
        base, old_text, tuple(arrays[m + '_weight'] for m in ('I', 'A', 'V')),
        tuple(arrays[m + '_bias'] for m in ('I', 'A', 'V')), arrays['modal_drive'],
        beta=beta, source_manifest_sha256=owner_source)
    old_control = recorder.call('fixed.old_critic_owner', cost(), critic.make_owner,
                               base, old_owner, arrays['critic_weight'], arrays['critic_bias'])
    if old_owner.identity != AFTER_ACTUATOR or old_control.identity != AFTER_CRITIC:
        raise ValueError('Do not reconstruct a different original after owner')
    frozen = freeze_words(base, kernel, old_owner, old_control)
    recorder.snapshot('fixed.original_full_old23_kernel_nontext_words', frozen)
    replacements = {}
    for name, shape in (('T_weight', (4, 94, 16)), ('T_bias', (4, 94))):
        pin = data['files'][name]
        raw = recorder.call('fixed.candidate_raw_read', cost(), file_read,
                            local_pin(source, pin), 65536)
        value = recorder.call('fixed.candidate_raw_array', cost(), _raw_array, raw, shape)
        if (value.dtype.str != '<f8' or value.shape != shape or not value.flags.c_contiguous
                or not np.isfinite(value).all() or np.any(np.abs(value) > 4)
                or value.tobytes(order='C') != raw):
            raise ValueError('Exact complete finite closed-box reference words')
        replacements[name] = value
    next_text = recorder.call('fixed.new_text_owner', cost(), text.make_owner, base,
        replacements['T_weight'], replacements['T_bias'], beta=beta, source_manifest_sha256=owner_source)
    next_owner = recorder.call('fixed.new_actuator_owner', cost(), actuator.make_owner,
        base, next_text, old_owner.weights, old_owner.biases, old_owner.drive_raw,
        beta=beta, source_manifest_sha256=owner_source)
    next_control = recorder.call('fixed.new_critic_owner', cost(), critic.make_owner,
                                base, next_owner, old_control.weight, old_control.bias)
    require_frozen(base, kernel, next_owner, next_control, frozen)
    if len(recorder.rows) != 23 or recorder.failed:
        raise ValueError('Exact23 owner-admission calls')
    recorder.snapshot('fixed.complete_owner_replacement', {
        'old_owner': old_owner, 'old_control': old_control,
        'new_owner': next_owner, 'new_control': next_control,
        'replacements': replacements, 'old_npz': data['files']['after_npz'],
        'all_nontext_raw_words_unchanged': True, 'new_text_words': 6392,
        'critic_identity_rebound_but_parameter_words_unchanged': True,
        'critic_forward_calls': 0, 'new_parameter_training_or_analytic_design_calls': 0,
        'actual_owner_constructors_old_plus_new': 6})
    return {'owner': next_owner, 'control': next_control,
            'old_owner': old_owner, 'old_control': old_control, 'frozen': frozen}
