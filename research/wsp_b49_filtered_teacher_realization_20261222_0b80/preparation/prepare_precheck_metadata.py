"""Metadata-only preparation; never opens a selected scientific payload."""
from pathlib import Path
from collections import Counter
import hashlib
import json

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
OLD = WORK/'q147_filtered_teacher_box_lp_v1/full_review_v4'
FILTER = WORK/'old196_joint_gate_filter_proposal_v1/downloaded_output'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def read_metadata(path, expected=None):
    raw = path.read_bytes()
    assert len(raw) <= 2*1024*1024
    if expected is not None:
        assert pin(raw) == expected
    return json.loads(raw), dict(path=str(path), **pin(raw))


def write_once(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False,
                      allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:
        f.write(raw)
    return dict(name=name, **pin(raw))


def main():
    selected, selected_pin = read_metadata(OLD/'SELECTED_INPUTS_DRAFT.json')
    fm_rows, fm_pin = read_metadata(FILTER/'OUTPUT_MANIFEST.json',
        dict(bytes=206145,sha256='e29f96eda3f5a14b2d36f7160f79d0d4f5e6737e43af5473057d0955e1f9e9a1'))
    fc, fc_pin = read_metadata(FILTER/'CASE_INDEX.json',
        dict(bytes=43712,sha256='3df3fd44627b1d2998ade299149828b35753c58bddedcb7ee14ad835ab8169b6'))
    fm = {r['name']:r for r in fm_rows}
    assert len(fm) == len(fm_rows) == 1427
    assert selected['worlds'] == len(fc) == len(selected['cases']) == 177
    assert selected['states'] == 76984 and selected['maximum_states_per_world'] == 1035
    assert selected['teacher_arm'] == 'filtered_direct_q147'
    metadata_reads = [selected_pin,fm_pin,fc_pin]
    reward_ref = next(r for r in selected['metadata_source_reads']
        if r['sha256'] == '7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26')
    rm_rows, rm_pin = read_metadata(Path(reward_ref['path']),
        {k:reward_ref[k] for k in ('bytes','sha256')})
    metadata_reads.append(rm_pin)
    rm = {r['name']:r for r in rm_rows}
    assert len(rm) == len(rm_rows) == 716
    cases=[]
    totals=Counter()
    filter_root=Path(selected['metadata_inputs']['filter_OUTPUT_MANIFEST.json']['path']).parent
    reward_root=Path(selected['metadata_inputs']['reward_OUTPUT_MANIFEST.json']['path']).parent
    for i, case in enumerate(selected['cases']):
        name=f'development_{i:03d}'
        assert case['output_name'] == name and case['ordinal'] == i
        assert case['group'] == 'development177'
        assert all(case[k] == fc[i][k] for k in ('ordinal','case_id','group','split','states'))
        roles={}
        for role,suffix in (('hidden48','H48.f64le.gz'),('own','OWN_SAFE_INPUTS.json.gz'),
                            ('parent_q6','PARENT_Q6.f64le.gz')):
            old=case['roles'][role]
            relative=name+'/'+suffix
            assert old == dict(path=str(reward_root/relative),
                               **{k:rm[relative][k] for k in ('bytes','sha256')})
            roles[role]=dict(old)
        relative=name+'_filtered_direct_belief49_ACTIONS.u8'
        teacher=fm[relative]
        assert teacher['bytes'] == case['states']
        roles['teacher']=dict(path=str(filter_root/relative),
                             **{k:teacher[k] for k in ('bytes','sha256')})
        for role,ref in roles.items():
            totals[role]+=ref['bytes']
        cases.append(dict({k:case[k] for k in
            ('ordinal','output_name','case_id','group','split','states')},roles=roles))
    assert Counter(c['split'] for c in cases)==dict(old=1,train=16,validation=16,iid=72,ood=72)
    assert sum(c['states'] for c in cases)==76984
    seal=fm['GLOBAL_FILTER_SEAL.json']
    assert seal['bytes']==770070 and seal['sha256']=='92f51b7b1888865146c96423a0d4fa7b1405daf8a8132517736708bedc69efd2'
    index=dict(schema='hepta.b49-fixed-teacher-g-precheck-inputs-draft.v1',
        status='METADATA_ONLY_NO_SCIENTIFIC_PAYLOAD_OPENED',teacher='filtered_direct_belief49',
        worlds=177,states=76984,maximum_states_per_world=1035,
        original_payload_files=708,payload_bytes=sum(totals.values()),role_bytes=dict(totals),
        metadata_reads=metadata_reads,original_metadata_inputs=selected['metadata_inputs'],
        original_global_seal=dict(path=str(filter_root/'GLOBAL_FILTER_SEAL.json'),
                                  **{k:seal[k] for k in ('bytes','sha256')}),
        original_producer_remote_root=selected['original_producer_remote_root'],
        original_producer_result=selected['original_producer_result'],
        original_producer_profile=selected['original_producer_profile'],
        teacher_support_states=None,teacher_support_traversals_completed=0,
        group_intersections_completed=0,payload_reads=0,cases=cases)
    out=write_once('INPUT_INDEX_DRAFT.json',index)
    names=[
        ('producer',OLD/'joint_deploy.original.py'),
        ('cached_original_head',OLD/'cached_program.py'),
        ('producer_profile',OLD/'ORIGINAL_NUMERIC_PROFILE.json'),
        ('own_table_law',ROOT/'source_evidence/planning.original.py'),
        ('owner_task',WORK/'head147_reward_only_export_preparation_v1/source_evidence/joint_task.py'),
        ('allowed_context',WORK/'six_arm_delivery/241/allowed_context.py'),
        ('filter_rule',WORK/'old196_joint_gate_filter_proposal_v1/frozen_review_v3/filter_rule.py'),
        ('filter_pipeline',WORK/'old196_joint_gate_filter_proposal_v1/frozen_review_v3/filter_pipeline.py'),
        ('filter_saved_inputs',WORK/'old196_joint_gate_filter_proposal_v1/frozen_review_v3/saved_inputs.py'),
        ('filter_payoff_flow',WORK/'old196_joint_gate_filter_proposal_v1/frozen_review_v3/policy_flow.py'),
        ('prior_support_traversal_source',OLD/'teacher_support.py'),
        ('prior_b49_parent_safe_math',WORK/'belief49_safe_projection_v1/MATHEMATICS_ZH.md'),
        ('b49_reference_and_masks',WORK/'belief49_saved_reference_read_v1/REFERENCE_AND_MASK_IDENTITY_ZH.md'),
        ('fee_channel_saved_report',WORK/'representation_collision_audit/Hepta_Hidden_Alias_Cost_Channel_Diagnosis_20261221_0b80_ZH.md'),
        ('all_threshold_saved_report',WORK/'saved_pmf_stop_loss_order_v1/Hepta_Filtered_177_All_Threshold_StopLoss_20261222_0b80_ZH.md')]
    sources={}
    for role,path in names:
        raw=path.read_bytes()
        assert len(raw) < 100000
        sources[role]=dict(path=str(path),**pin(raw))
    sp=write_once('SOURCE_IDENTITY.json',dict(status='READ_ONLY_SOURCE_AND_EXISTING_REPORTS',sources=sources,
        source_imports=0,scientific_payload_reads=0,new_intervals_on_actual_states=0,
        new_support_traversals=0,new_LP=0,new_forward=0,new_PMF_or_DP=0,
        original_law_remote_source='/tmp/wsp0b80-six-arm-rog-v1/pinned/planning.py'))
    print(json.dumps(dict(index=out,sources=sp,worlds=177,states=76984,payload_files=708,
                          payload_bytes=sum(totals.values()),payload_reads=0),sort_keys=True))


if __name__=='__main__':
    main()
