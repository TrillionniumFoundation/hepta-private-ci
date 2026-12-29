"""Eight observed bodies and one original 58-array NPZ; honest path relocation.

Old embedding/owner/kernel containers are neither opened nor claimed present.
The restored array words and original owner identities remain mandatory.
"""
from pathlib import Path
import hashlib
import eg_contract as R


def load_public(paired, observed, capture):
    import gc_contract as C
    import gh_io as io
    import hl_contract
    import mm4_contract as old
    import mm4_inputs
    import natural400_media as media
    import modal_finite_table as table
    from modal_recording import Recorder, cost, codec_hooks
    paired = Path(paired); base = paired / 'dependencies/base'
    raw = io.read_file(paired / 'metadata/PUBLIC_INPUT_BINDING.original.json', R.META_CAP)
    if io.sha(raw) != hl_contract.PUBLIC_SOURCE: raise ValueError('Whole original binding bytes')
    original = io.read_json(paired / 'metadata/PUBLIC_INPUT_BINDING.original.json', R.META_CAP)
    if type(observed) is not list or len(observed) != 2 or any(type(x) is not list or len(x) != 4 for x in observed):
        raise ValueError('Exactly eight actual observed file descriptors')
    om_raw = io.read_file(base / 'bindings/OBSERVED_MANIFEST.original.json', 16384)
    em_raw = io.read_file(base / 'bindings/EMBEDDING_MANIFEST.original.json', 131072)
    if io.sha(om_raw) != old.OBSERVED_SHA or io.sha(em_raw) != old.EMBEDDING_SHA:
        raise ValueError('Unchanged full observed/embedding metadata')
    om = io.read_json(base / 'bindings/OBSERVED_MANIFEST.original.json', 16384)
    em = io.read_json(base / 'bindings/EMBEDDING_MANIFEST.original.json', 131072)
    C.keep(capture.snapshot, 'encoder_gc.original_public_metadata', {
        'binding_raw': raw, 'observed_raw': om_raw, 'embedding_metadata_raw': em_raw,
        'new_observed_locations': observed, 'historical_embedding_bodies_read': False,
        'historical_preparation_receipt_not_reasserted_as_this_transfer': True})
    rec = Recorder(cost(decode=8), capture.retain, max_calls=32)
    packets = []; cohort_rows = []
    for i, ordinal in enumerate(old.ORDINALS):
        o, e = om['rows'][ordinal], em['rows'][ordinal]
        if (o['ordinal'] != ordinal or e['ordinal'] != ordinal
                or o['episode_id'] != old.EPISODES[i] or e['episode_id'] != old.EPISODES[i]
                or o['group_id'] != old.GROUPS[i] or e['group_id'] != old.GROUPS[i]):
            raise ValueError('Original row selection without target filtering')
        for m, item in enumerate(observed[i]):
            wanted = {k: o['inputs'][m][k] for k in ('bytes', 'sha256')}
            if (set(item) != {'path', 'bytes', 'sha256'}
                    or {k: item[k] for k in wanted} != wanted
                    or wanted != {k: original['observed_files'][i][m][k] for k in wanted}
                    or e['modalities'][m]['input_sha256'] != item['sha256']
                    or {k: e['modalities'][m]['file'][k] for k in wanted}
                       != {k: original['embedding_files'][i][m][k] for k in wanted}):
                raise ValueError('All original observed and historical embedding identities')
        raws = tuple(rec.call('encoder_gc.observed_file', cost(), mm4_inputs.file_read, p, 65536)
                     for p in observed[i])
        with codec_hooks(rec):
            packet = rec.call('encoder_gc.packet_admit', cost(), media.admit_packet, raws)
        if packet.identity != R.PACKETS[i]: raise ValueError('Actual restored packet identity')
        packets.append(packet)
        cohort_rows.append({'ordinal': ordinal, 'episode_id': old.EPISODES[i], 'group_id': old.GROUPS[i],
            'observation_identity': packet.identity, 'input_SHA': tuple(hashlib.sha256(x).hexdigest() for x in raws),
            'embedding_files': tuple({k: p[k] for k in ('bytes', 'sha256')}
                                     for p in original['embedding_files'][i])})
    if len(rec.rows) != 18 or rec.failed or rec.reserved != rec.limits or rec.returned_work != rec.limits:
        raise ValueError('Eighteen public calls, including eight internal decoder returns')
    cohort = table._digest({'schema': 'ndu.modal4.actual-public-cohort.v1', 'rows': cohort_rows,
        'original_selection': old.SELECTED_SHA, 'stage': 'previously_exposed_development'})
    public = {'packets': tuple(packets), 'cohort_identity': cohort}
    C.keep(capture.snapshot, 'encoder_gc.actual_observed_public', {'public': public,
        'historical_cohort_provenance_rows': tuple(cohort_rows), 'recorder': rec.record(),
        'old_embedding_bodies_or_owner_kernel_container_reads': 0,
        'cohort_id_is_original_target_law_provenance_not_new_encoder_identity': True})
    return public


def load_checkpoint(paired, actual_npz, capture):
    import gc_contract as C
    import gh_io as io
    import mm4_restore, mm4_inputs, saved_checkpoint
    from natural400_kernel import FrozenInnovationKernel
    from modal_recording import Recorder, cost
    metadata = io.read_json(Path(paired) / 'metadata/JOINT_CHECKPOINT_METADATA.json', R.META_CAP)
    if (len(metadata['arrays']) != 58 or metadata['bytes'] != 7039982
            or metadata['sha256'] != saved_checkpoint.NPZ_SHA
            or type(actual_npz) is not dict or set(actual_npz) != {'path', 'bytes', 'sha256'}
            or any(actual_npz[k] != metadata[k] for k in ('bytes', 'sha256'))):
        raise ValueError('Complete original 58-member archive; only its path may relocate')
    C.keep(capture.snapshot, 'encoder_gc.checkpoint_relocation', {'original_metadata': metadata,
        'actual_npz': actual_npz, 'old_two_other_NPZ_containers_read_or_claimed_present': False})
    rec = Recorder(cost(), capture.retain, max_calls=64)
    raw = rec.call('encoder_gc.checkpoint_file', cost(), mm4_inputs.file_read, actual_npz, 8 << 20)
    parts = rec.call('encoder_gc.complete_58_members', cost(), mm4_restore._members,
                     raw, tuple(metadata['arrays']), 58)
    arrays = {}
    for name, p in metadata['arrays'].items():
        a = rec.call('encoder_gc.exact_saved_array', cost(), mm4_restore._array, parts[name], tuple(p['shape']))
        if a.dtype.str != p['dtype'] or io.pin(a.tobytes(order='C')) != p['raw_words']:
            raise ValueError('Every one of the 58 original F64 arrays')
        arrays[name] = a
    base = rec.call('encoder_gc.original_base23', cost(), mm4_restore._restore,
                    {k: arrays['base__' + k] for k in mm4_restore.SHAPES})
    kernel = rec.call('encoder_gc.original_kernel', cost(), FrozenInnovationKernel,
                      arrays['kernel__weight'], arrays['kernel__bias'])
    owners = rec.call('encoder_gc.original_saved_owners', cost(), saved_checkpoint._owners,
                      base, kernel, arrays, metadata)
    if len(rec.rows) != 63 or rec.failed or rec.reserved != rec.limits or rec.returned_work != rec.limits:
        raise ValueError('New declared 63-call restoration ledger')
    C.keep(capture.snapshot, 'encoder_gc.complete_unified_checkpoint', {'metadata': metadata,
        'actual_file': actual_npz, 'ledger': rec.record(), 'restored': owners,
        'old_saved_checkpoint_61_call_actual_claimed': False, 'new_weight_initialization': False})
    return base, kernel, owners['actuator'], owners['critic'], metadata
