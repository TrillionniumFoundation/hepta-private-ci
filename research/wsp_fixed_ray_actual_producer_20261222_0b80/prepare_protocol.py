"""Source and saved-metadata preparation only; no scientific arrays are opened."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
REMOTE='/home/qian-qi/wsp0b80-development177-safe-ray-actual-producer-v2'


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    prior=WORK/'actual_risk_safe_ray_v1'
    old=json.loads((prior/'PROTOCOL_FROZEN.json').read_bytes())
    metadata=dict(old['metadata_inputs'])
    reward=WORK/'head147_reward_only_export_preparation_v1/execution_v2/downloaded_output'
    schema=(reward/'ACTION_AFFINE_SCHEMA.json').read_bytes()
    metadata['producer_schema']=dict(path=old['reward_root']+'/ACTION_AFFINE_SCHEMA.json',**pin(schema))
    for role,name in (('proposal_result','RESULT.json'),('proposal_manifest','OUTPUT_MANIFEST.json')):
        body=(prior/'downloaded_output'/name).read_bytes()
        metadata[role]=dict(path=old['remote_root']+'/proposal_once/'+name,**pin(body))
    original_receipts={}
    for role,name in (('proposal_H_status','ORIGINAL_SCIENCE_STATUS.json'),('proposal_H_log','ORIGINAL_SCIENCE_LOG.json')):
        raw=(prior/'execution'/name).read_bytes()
        original_receipts[role]=pin(raw)
        value=json.loads(raw)
        assert value['isError'] is False
        body=(json.dumps(dict(status='fulfilled',value=value),sort_keys=True,separators=(',',':'))+'\n').encode()
        target=role.upper()+'.json'
        with (HERE/target).open('xb') as file:
            file.write(body)
        metadata[role]=dict(path=REMOTE+'/'+target,**pin(body))
    pm={x['name']:x for x in json.loads((prior/'downloaded_output/OUTPUT_MANIFEST.json').read_bytes())}
    ref=pm['PROPOSED_BODY196.f64le']
    candidate=dict(path=old['remote_root']+'/proposal_once/'+ref['name'],**{k:ref[k] for k in ('bytes','sha256')})
    names=['affine_regions.py','dyadic_direction.py','input_io.py','ray_pipeline.py','cached_program.py',
        'joint_deploy.original.py','ORIGINAL_NUMERIC_PROFILE.json','numeric_profile.py',
        'producer_pipeline.py','run_once.py','prepare_protocol.py','METHOD_ZH.md','SOURCE_ORIGINS.json']
    sources={name:pin((HERE/name).read_bytes()) for name in names}
    total=old['inputs']['total_pinned_input_bytes']+sum(metadata[k]['bytes'] for k in (
        'producer_schema','proposal_result','proposal_manifest','proposal_H_status','proposal_H_log'))+candidate['bytes']
    protocol=dict(schema='hepta.original177-fixed-ray-actual-producer.v1',status='DRAFT',
        event='wsp0b80-development177-safe-ray-actual-producer-once-v2',remote_root=REMOTE,
        reward_root=old['reward_root'],gate_root=old['gate_root'],sources=sources,
        metadata_inputs=metadata,candidate=candidate,original_receipt_bytes=original_receipts,
        inputs=dict(metadata_files=19,science_file_reads=888,file_reads=907,total_pinned_input_bytes=total,
            scientific_release_after_numeric_profile=True,original_parent_full_replay_before_candidate=True),
        scope=dict(worlds=177,states=76984,parent_cached_head_calls=76984,candidate_cached_head_calls=76984,
            actual_cached_head_calls=153968,Actor=0,hidden_reconstruction=0,DP=0,PMF=0,LP=0,
            new_direction_dots=0,new_ray_selection=0,gradient_steps=0,new_worlds=0,independent_law_reads=0,
            production_changes=0,all_worlds_previously_exposed=True),
        resources=dict(CPU_soft_hard_seconds=[60,61],AS_bytes=1<<30,one_CPU=True,nice_min=15,
            scientific_CPU_seconds=50,scientific_wall_seconds=85,alarm_seconds=100,H_timeout_seconds=120,
            H_memory_max_bytes=1280<<20,H_CPU_quota_percent=100,NOFILE=64,CORE=0,
            source_file_bytes=1<<20,input_file_bytes=4<<20,input_expanded_bytes=16<<20,
            retained_cached_input_bytes=40<<20,numerical_file_bytes=64<<20,
            numerical_file_read_count=32,numerical_file_total_read_bytes=256<<20,
            proc_maps_bytes_per_read=1<<20,output_file_bytes=4<<20,output_total_bytes=32<<20,
            output_file_count=1024,terminal_reserve_bytes=1<<20,open_paths=2048),
        candidate_selection='Only original already-produced body742af192; no amplitude change or fallback search.',
        failure='Preserve original event and partial output. No automatic replay, candidate change or resource escalation.',
        limits=['Cached original head execution is not full Actor or encoder inference.',
            'Original177 mixture safety is not individual-world CVaR or new-data improvement.',
            'No historical UNKNOWN event is replayed or treated as quiescent.'])
    body=(json.dumps(protocol,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'PROTOCOL_DRAFT.json').open('xb') as file:
        file.write(body)
    print(json.dumps(dict(protocol=pin(body),inputs=protocol['inputs'],sources=sources),ensure_ascii=False))


if __name__=='__main__':
    main()
