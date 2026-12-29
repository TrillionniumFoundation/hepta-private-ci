"""Complete admitted N7 phase readback and exact saved-row restoration."""
import json
from pathlib import Path
from actor72_io import read
from mm4_artifacts import verify_phase,checked
from mm4_readback import Session,read_all
from mm4_typed import admitted_classes
import natural400_media as media
from pe_contract import digest,keys
from pe_prediction import verify_saved_row
from n7_native import verify_saved_native


def auxiliary(reference,*,source_sha,expected_root,expected_named,expected_work,native_expected=0):
    root=Path(expected_root)
    verify_phase(reference,source_sha=source_sha,expected_root=str(root),expected_named=expected_named,
        expected_kind='training')
    index=json.loads(checked(root,reference['logical_index'],16<<20))
    previous=json.loads(checked(root,reference['readback'],16<<20))
    prefix=json.loads(read(root/'FINAL_PREFIX.json',16<<20));entries=tuple(index['entries'])
    result=read_all(root/'records',entries,phase_id=reference['phase_id'],kind='training',
        ledger=prefix['ledger'],expected_named=expected_named,expected_work=expected_work,
        payload_seal=None,complete_comparison=previous['complete_original_comparison'])
    session=Session(root/'records');originals=[]
    try:
        for entry in entries:
            if entry['label']=='pe7.native_original':
                view=session.view(entry)
                try:view.validate();originals.append(view.materialize())
                finally:view.close()
    finally:session.close()
    if len(originals)!=native_expected:raise ValueError('Every actual N7 native original is independently counted')
    native=(verify_saved_native(tuple(originals)) if native_expected else
        {'saved_callbacks':0,'LINEARIZE':0,'new_native_calls_by_readback':0})
    return {'typed':result,'native':native,'entries':entries}


def restore_prediction(item,*,source_sha,generation_root,index,arm_index,arm,observation,models):
    root=Path(generation_root)/'phases'/('prediction_%02d_%d'%(index,arm_index))
    verified=verify_saved_row(item,source_sha=source_sha,expected_root=root,arm=arm,observation=observation)
    ref=item['phase'];session=Session(root/'records');view=None
    try:
        view=session.view(verified['complete_row_entry'])
        if {k:session.index[k] for k in ('bytes','sha256')}!={k:ref['journal'][k] for k in ('bytes','sha256')}:
            raise ValueError('Restore only the same fully admitted original journal')
        row,restoration=view.restore_live(admitted_classes())
    finally:
        if view is not None:view.close()
        session.close()
    owner=models['owners'][arm['phase']];control=models['critics'][arm['phase']]
    media.validate_packet(row['packet'])
    if (row['identity']!=item['row_identity'] or digest(row['metadata'])!=row['identity']
            or row['metadata']['packet_identity']!=observation or row['packet'].identity!=observation
            or row['metadata']['base_identity']!=models['base'].identity
            or row['metadata']['actuator_identity']!=owner.identity
            or row['metadata']['actuator_source_manifest_sha256']!=owner.source_manifest_sha256
            or row['metadata']['kernel_identity']!=models['kernel'].source_id
            or row['metadata']['critic_identity']!=(control.identity if arm['mask'] is None else None)
            or row['metadata']['arm']!=arm or tuple(row['frames'])!=keys(arm)):
        raise ValueError('Restored same frozen owner/kernel/policy/packet and ordered support')
    for key,frame in row['frames'].items():
        if (frame.base_identity!=models['base'].identity or frame.actuator_identity!=owner.identity
                or frame.packet_identity!=observation
                or frame.identity!=dict(row['metadata']['frame_identities'])[key]):
            raise ValueError('Every exact saved physical terminal identity')
    return row,{'row_identity':row['identity'],'source_entry':verified['complete_row_entry'],
        'restoration':restoration,'new_owner_constructed_from_this_graph':False,
        'integrity_hash_and_seal_checks_not_claimed_zero':True,
        'new_physical_head_codec_or_policy_forward_calls':0}
