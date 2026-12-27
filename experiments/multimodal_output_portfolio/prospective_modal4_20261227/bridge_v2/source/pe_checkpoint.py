"""Admit real A/B artifacts, then export the saved development checkpoint.

This is a NEW B admission; the A-only public restore gate is not reused as
proof of B. It opens no original target source. A later authorized audit does
read already-retained development returns, which can contain supervision.
No model, LP, update, or native factor is replayed.
"""
import io
import json
import zipfile
from pathlib import Path
import numpy as np
from actor72_io import read, write, save, record, manifest, identity
from mm4_resume import pinned, admit_stage_a, restore as restore_A
from mm4_artifacts import admit_normal, complete_stage, checked
from mm4_readback import read_all, Session
from mm4_typed import admitted_classes
import mm4_restore as original_owner
import modal_proposals as proposals
from pe_contract import (SOURCE_SHA, EXECUTOR_SHA, BASE_OWNER, KERNEL_ID,
    TRAINING_LABEL, freeze_metadata, digest, sha, DEVELOPMENT, ORDINALS,
    ORIGINAL_A_SOURCE_SHA, ORIGINAL_A_EXECUTOR_SHA)
import mm4_recovery as recovery

PHASES = {'targets': ('training', 22, None), 'baseline_score': ('full', 463, 'score_saved'),
    'training': ('training', 59, None), 'shared': ('full', 1491, None),
    'direct': ('direct', 749, None), 'summary': ('training', 1, None)}


def _restore_entry(root, entry, journal):
    session = Session(Path(root) / 'records'); view = None
    try:
        if {k: session.index[k] for k in ('bytes', 'sha256')} != journal:
            raise ValueError('The whole admitted original journal must match')
        view = session.view(entry)
        return view.restore_live(admitted_classes())
    finally:
        if view is not None:
            view.close()
        session.close()


def admit_B(binding, *, source, execution, output):
    """Full normal + both archives + all six typed phase readbacks."""
    if (type(binding) is not dict or set(binding) != {'schema', 'stage_A', 'stage_B'}
            or binding['schema'] != 'ndu.modal4.prospective-checkpoint-input.v2'):
        raise ValueError('Independent checkpoint admission with complete actual A/B pins')
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    source_files = manifest(Path(source), 'SOURCE_MANIFEST.json', SOURCE_SHA)
    executor_files = manifest(Path(execution), 'EXECUTOR_MANIFEST.json', EXECUTOR_SHA)
    compatibility = recovery.source_compatibility(SOURCE_SHA, source_files)
    old_source_files, old_executor_files = recovery._parents()
    a_binding = {'schema': 'ndu.modal4.stage-a-readonly-input.v2',
        'source_manifest_sha256': ORIGINAL_A_SOURCE_SHA, 'executor_manifest_sha256': ORIGINAL_A_EXECUTOR_SHA,
        'stage_A': binding['stage_A']}
    prior = admit_stage_a(a_binding, source_sha=ORIGINAL_A_SOURCE_SHA, executor_sha=ORIGINAL_A_EXECUTOR_SHA,
        source_files=old_source_files, output=output,
        publication={'stage_A_job_id': binding['stage_A']['job_id'],
                     'stage_A_result_sha256': binding['stage_A']['result']['sha256']})
    b = binding['stage_B']
    required = {'root', 'job_id', 'normal_originals', 'result', 'science_receipt', 'outer_receipt',
                'science_archive', 'control_archive', 'training_capture_manifest_sha256', 'recovery_source_bridge'}
    if type(b) is not dict or set(b) != required:
        raise ValueError('Actual B normal, both receipts/archives and unique training capture')
    sha(b['training_capture_manifest_sha256'])
    root = Path(b['root']); science = root / 'science'; control = root / 'control'
    if not root.is_absolute() or root.name != 'first_training_recovery_q1' or root.is_symlink():
        raise ValueError('Exact independent B recovery output; the original FAILED attempt remains separate')
    if set(b['normal_originals']) != {'request', 'start', 'status', 'logs'}:
        raise ValueError('The four unmodified normal tool originals are required')
    normals = {k: pinned(v, 16 << 20) for k, v in b['normal_originals'].items()}
    for k, raw in normals.items():
        write(output / ('PRIOR_B_' + k + '.original.json'), raw)
    request = json.loads(normals['request'])
    normal = admit_normal(normals, expected_job=b['job_id'], expected_request=request)
    if (request['host'] != 'rog' or request['executable'] != '/usr/bin/python3.14'
            or request['idempotency_key'] != 'ndu-modal4-stage-b-recovery-first-29c21622-20261226-v2r2'
            or request['args'][request['args'].index('--stage') + 1] != 'B'
            or request['args'][request['args'].index('--output') + 1] != str(root)
            or SOURCE_SHA not in request['args'] or EXECUTOR_SHA not in request['args']):
        raise ValueError('Exact original B command/profile, no alternate run')
    products = {}
    for name, path in (('result', science/'RESULT.json'),
            ('science_receipt', control/'science.RECEIPT.json'), ('outer_receipt', root/'OUTER_RECEIPT.json')):
        if b[name]['path'] != str(path):
            raise ValueError('Exact original product path: ' + name)
        raw = pinned(b[name], 16 << 20)
        write(output / ('PRIOR_B_' + name + '.original.json'), raw)
        products[name] = json.loads(raw)
    result = products['result']; study = result['study']
    if (b['recovery_source_bridge']['path'] != str(science/'RECOVERY_SOURCE_BRIDGE.json')
            or study.get('recovery_profile') != 'ndu.modal4.stage-b-recovery.v2r2'
            or study.get('original_A_source_manifest_sha256') != ORIGINAL_A_SOURCE_SHA
            or study.get('original_A_executor_manifest_sha256') != ORIGINAL_A_EXECUTOR_SHA
            or study.get('original_failed_B_remains_FAILED') is not True
            or study.get('cumulative_named_attempts_including_failed_B') != 3895
            or study['actual_prior_failed_B']['normal']['job_id'] != recovery.FAILED_JOB):
        raise ValueError('Explicit successful recovery with the original FAILED attempt preserved')
    bridge_raw = pinned(b['recovery_source_bridge'], 1 << 20)
    write(output/'PRIOR_B_RECOVERY_SOURCE_BRIDGE.original.json', bridge_raw)
    prior = dict(prior, consumer_source_bridge=b['recovery_source_bridge'])
    recovery.require_consumer_bridge(prior, {'source_manifest_sha256': SOURCE_SHA})
    if (result['schema'] != 'ndu.modal4.actual-stage-result.v2' or result['stage'] != 'B'
            or result['passed'] is not True or result['source_manifest_sha256'] != SOURCE_SHA
            or result['executor_manifest_sha256'] != EXECUTOR_SHA
            or study['schema'] != 'ndu.modal4.stage-b.result.v2'
            or study['actual_stage_B_named_calls'] != 2785 or study['actual_named_calls_total'] != 3887
            or study['actual_named_calls_by_phase'] != {k: v[1] for k, v in PHASES.items()}
            or study['native_LINEARIZE'] != 16 or study['native_VJP'] != 0
            or study['original23_and_kernel_frozen'] is not True
            or study['prior_stage_A']['generation_identity'] != prior['generation_identity']
            or study['prior_stage_A']['stage_A_result'] != prior['stage_A_result']):
        raise ValueError('Complete actual B and the same admitted Stage A')
    process = json.loads(read(science/'PROCESS.json', 16 << 20))
    child = json.loads(read(control/'CHILD_PROCESS.original.json', 65536))
    after = json.loads(read(science/'SOURCE_AFTER.json', 1 << 20))
    if (child['exit_code'] != 0 or child['timed_out'] or child['stream_limit_exceeded']
            or after != {'source_manifest_sha256': SOURCE_SHA, 'files': source_files, 'unchanged': True}
            or manifest(control/'source', 'SOURCE_MANIFEST.json', SOURCE_SHA) != source_files):
        raise ValueError('Original child exit, source-after, and complete frozen source')
    for name, path, receipt in (('science_archive', root/'science.original.zip', products['science_receipt']),
            ('control_archive', root/'control.original.zip', products['outer_receipt'])):
        if (b[name]['path'] != str(path)
                or receipt['archive']['archive_record'] != {k: b[name][k] for k in ('bytes', 'sha256')}):
            raise ValueError('Actual corresponding archive identities')
    refs = study['phase_references']
    proof = complete_stage('B', normal, process, after, products['science_receipt'],
        products['outer_receipt'], refs, source_sha=SOURCE_SHA,
        roots={k: str(science/'phases'/k) for k in PHASES},
        science_root=science, science_zip=root/'science.original.zip', outer_root=control,
        outer_zip=root/'control.original.zip', science_cap=6 << 30, outer_cap=256 << 20,
        science_archive_pin={k: b['science_archive'][k] for k in ('bytes', 'sha256')},
        outer_archive_pin={k: b['control_archive'][k] for k in ('bytes', 'sha256')})
    typed = {}; training_entry = None; training_journal = None
    for name, (kind, n, split) in PHASES.items():
        ref = refs[name]; phase = science/'phases'/name
        index = json.loads(checked(phase, ref['logical_index'], 16 << 20))
        rb = json.loads(checked(phase, ref['readback'], 16 << 20))
        prefix = json.loads(read(phase/'FINAL_PREFIX.json', 16 << 20))
        seal = None if ref['payload_seal'] is None else json.loads(checked(phase, ref['payload_seal'], 16 << 20))
        entries = tuple(index['entries'])
        typed[name] = read_all(phase/'records', entries, phase_id=name, kind=kind,
            ledger=prefix['ledger'], expected_named=n, expected_work=ref['counts']['work'],
            payload_seal=seal, complete_comparison=rb['complete_original_comparison'],
            split_role=split, saved_generation=prior if split == 'score_saved' else None)
        save(output/(name.upper()+'_FULL_TYPED_READBACK.json'), typed[name])
        if name == 'training':
            candidates = [e for e in entries if e['label'] == TRAINING_LABEL and e['role'] == 'core_snapshot']
            if (len(candidates) != 1 or candidates[0]['capture']['manifest_sha256'] != b['training_capture_manifest_sha256']
                    or not all(candidates[0][k] for k in ('recorded', 'data_durable', 'ack_returned'))):
                raise ValueError('Root-pinned unique full candidate return and actual ACK')
            training_entry = candidates[0]; training_journal = typed[name]['journal']
    live_A, A_restore = restore_A(prior, source_sha=ORIGINAL_A_SOURCE_SHA, output=output)
    proposals_return, B_restore = _restore_entry(science/'phases'/'training', training_entry, training_journal)
    if (set(proposals_return) != {'shared', 'direct', 'source_target_reads_new',
            'independent_Direct_training', 'one_simultaneous_step_each', 'post_supervision_development'}
            or proposals_return['source_target_reads_new'] != 0
            or not all(proposals_return[k] is True for k in ('independent_Direct_training',
                'one_simultaneous_step_each', 'post_supervision_development'))):
        raise ValueError('The original actual two-candidate snapshot, no manufactured checkpoint')
    owners = {'baseline': live_A['initial_actuator']}; controls = {'baseline': live_A['initial_critic']}
    for name in ('shared', 'direct'):
        item = proposals_return[name]['candidate']
        owners[name] = item['actuator']; controls[name] = item['critic']
    for name in owners:
        owners[name].validate(); controls[name].validate()
        if (owners[name].base_identity != BASE_OWNER or controls[name].actuator_identity != owners[name].identity
                or owners[name].identity != study['actuator_owner_identities']['initial' if name == 'baseline' else name]):
            raise ValueError('Actual exported owner and complete B result differ')
    for name in ('baseline', 'shared'):
        if controls[name].identity != study['critic_owner_identities']['initial' if name == 'baseline' else name]:
            raise ValueError('Actual visible controller identity differs')
    if live_A['base'].identity != BASE_OWNER or live_A['kernel'].source_id != KERNEL_ID:
        raise ValueError('Original23 and separate kernel remain exact')
    report = {'schema': 'ndu.modal4.prospective-B-checkpoint-admission.v1', 'passed': True,
        'stage_B': proof, 'stage_A': prior, 'training_entry': training_entry,
        'training_journal': training_journal, 'A_restore': A_restore, 'B_restore': B_restore,
        'source_files': source_files, 'executor_files': executor_files,
        'original_A_source_manifest_sha256': ORIGINAL_A_SOURCE_SHA,
        'original_A_executor_manifest_sha256': ORIGINAL_A_EXECUTOR_SHA,
        'consumer_source_compatibility': compatibility,
        'original_failed_B_preserved': study['actual_prior_failed_B'],
        'recovery_source_bridge': b['recovery_source_bridge'],
        'new_model_native_LP_targets_source_reads': 0,
        'already_retained_development_supervision_is_read': True,
        'integrity_hash_seal_checks_are_not_zero': True, 'new_owner_identity_replacements': 0}
    save(output/'CHECKPOINT_ADMISSION.json', report)
    return {'base': live_A['base'], 'kernel': live_A['kernel'], 'owners': owners, 'critics': controls,
            'fee_policy': live_A['fee_policy'], 'selection': study['selection']}, report


def export(live, admission, binding, *, output):
    """58 arrays: original23 + kernel2 + three joint11, all stored F64 words."""
    output = Path(output)
    values = {'base__'+k: v for k, v in original_owner.arrays(live['base']).items()}
    values.update(kernel__weight=live['kernel'].weight, kernel__bias=live['kernel'].bias)
    metadata = {}
    for phase in ('baseline', 'shared', 'direct'):
        owner, control = live['owners'][phase], live['critics'][phase]
        values.update({phase+'__'+k: v for k, v in proposals.arrays(owner, control).items()})
        metadata[phase] = {'actuator': owner.identity, 'critic': control.identity,
            'actuator_source_manifest_sha256': owner.source_manifest_sha256,
            'beta_hex': owner.beta.hex(), 'text_owner': owner.text_owner.identity}
    if len(values) != 58 or any(v.dtype.str != '<f8' or not v.flags.c_contiguous or not np.isfinite(v).all()
                                for v in values.values()):
        raise ValueError('Complete finite original58 arrays')
    target = output/'CHECKPOINT_WORDS.npz'
    with target.open('xb') as stream:
        np.savez(stream, **values)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    raw = read(target, 16 << 20); arrays = {}
    with np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=65536) as archive:
        if set(archive.files) != set(values):
            raise ValueError('Complete checkpoint member set')
        for name, original in values.items():
            actual = archive[name]
            if actual.dtype.str != original.dtype.str or actual.shape != original.shape or actual.tobytes() != original.tobytes():
                raise ValueError('Exact saved F64 checkpoint words: ' + name)
            arrays[name] = {'dtype': actual.dtype.str, 'shape': actual.shape,
                'raw_words': identity(actual.tobytes())}
    admission_path = output/'admission'/'CHECKPOINT_ADMISSION.json'
    admission_raw = read(admission_path, 16 << 20)
    if json.loads(admission_raw)['training_entry'] != admission['training_entry']:
        raise ValueError('Complete saved admission must precede checkpoint publication')
    checkpoint = {'path': str(target), **identity(raw), 'arrays': arrays, 'owners': metadata,
        'admission_report': {'path': str(admission_path), **identity(admission_raw)},
        'original_base_identity': BASE_OWNER, 'kernel_identity': KERNEL_ID,
        'initial_mode': 'trainable_mixture', 'readout_mode_preserved_from_base': True,
        'training_capture': admission['training_entry']['capture']}
    freeze = freeze_metadata(live['selection'], checkpoint=checkpoint,
        actual_B={'job_id': binding['stage_B']['job_id'], 'result': binding['stage_B']['result'],
                  'training_capture': admission['training_entry']['capture']},
        actual_A={'job_id': binding['stage_A']['job_id'], 'result': binding['stage_A']['result']},
        fee_policy=live['fee_policy']['value'],
        source_closure={'source_manifest_sha256': SOURCE_SHA, 'executor_manifest_sha256': EXECUTOR_SHA})
    save(output/'CHECKPOINT_WORDS.json', checkpoint)
    save(output/'MODEL_FREEZE.proposed.json', freeze)
    return freeze


def load_words(freeze):
    """Exact word restoration for a later authorized inference process."""
    from natural400_kernel import FrozenInnovationKernel
    import text_block as text
    import modal_actuators as actuator
    import visible_modal_critic as critic
    from natural400_common import owned
    value = freeze['value']
    if digest(value) != freeze['identity']:
        raise ValueError('Immutable model/arm/fee/metadata freeze')
    cp = value['checkpoint']
    if set(cp['owners']) != {'baseline', 'shared', 'direct'} or len(cp['arrays']) != 58:
        raise ValueError('All actual development generator/controller checkpoints')
    raw = read(cp['path'], 16 << 20, {k: cp[k] for k in ('bytes', 'sha256')})
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if (len(z.infolist()) != 58 or {i.filename for i in z.infolist()} != {k+'.npy' for k in cp['arrays']}
                or any(i.is_dir() or i.flag_bits & 1 or i.file_size > 8 << 20 for i in z.infolist())):
            raise ValueError('Bounded complete actual NPZ')
    with np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=65536) as z:
        a = {k: owned(z[k]) for k in cp['arrays']}
    for name, pin in cp['arrays'].items():
        if (a[name].dtype.str != pin['dtype'] or tuple(a[name].shape) != tuple(pin['shape'])
                or identity(a[name].tobytes()) != pin['raw_words'] or not np.isfinite(a[name]).all()):
            raise ValueError('Every checkpoint parameter word is bound')
    base = original_owner._restore({k: a['base__'+k] for k in original_owner.SHAPES})
    kernel = FrozenInnovationKernel(a['kernel__weight'], a['kernel__bias'])
    if kernel.source_id != KERNEL_ID:
        raise ValueError('Original event kernel identity')
    owners = {}; controls = {}
    for phase, meta in cp['owners'].items():
        p = phase+'__'; beta = float.fromhex(meta['beta_hex']); source_sha = meta['actuator_source_manifest_sha256']
        t = text.make_owner(base, a[p+'T_weight'], a[p+'T_bias'], beta=beta, source_manifest_sha256=source_sha)
        o = actuator.make_owner(base, t, tuple(a[p+m+'_weight'] for m in ('I', 'A', 'V')),
            tuple(a[p+m+'_bias'] for m in ('I', 'A', 'V')), a[p+'modal_drive'],
            source_manifest_sha256=source_sha, beta=beta)
        c = critic.make_owner(base, o, a[p+'critic_weight'], a[p+'critic_bias'])
        if (o.identity != meta['actuator'] or c.identity != meta['critic'] or t.identity != meta['text_owner']):
            raise ValueError('Same actual owner identities, no new initialization')
        owners[phase] = o; controls[phase] = c
    return {'base': base, 'kernel': kernel, 'owners': owners, 'critics': controls}
