"""Create metadata/source pins only, no target imports or scientific array reads."""
from pathlib import Path
import ast,hashlib,json

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
REMOTE='/home/qian-qi/wsp0b80-development177-reachable-safe-ray-proposal-v1'

def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def put(name,raw):
    with (HERE/name).open('xb') as file:file.write(raw)
    return pin(raw)

def main():
    previous=json.loads((WORK/'actual_risk_safe_ray_v1/PROTOCOL_FROZEN.json').read_text())
    producer=json.loads((WORK/'actual_ray_producer_v2/PROTOCOL_FROZEN.json').read_text())
    meta=dict(previous['metadata_inputs'])
    for role in ('result','manifest','H_status','H_log'):
        meta['old_proposal_'+role]=producer['metadata_inputs']['proposal_'+role]
    qraw=(WORK/'reachable_safe_ray_v1/synthetic_once/RESULT.json').read_bytes();q=json.loads(qraw)
    execution=dict(start=json.loads((WORK/'reachable_safe_ray_v1/ORIGINAL_SYNTHETIC_START.json').read_text()),
        terminal=json.loads((WORK/'reachable_safe_ray_v1/ORIGINAL_SYNTHETIC_TERMINAL.json').read_text()))
    eraw=(json.dumps(execution,sort_keys=True,indent=2)+'\n').encode()
    for role,name,raw in [('reachable_qualification','REACHABLE_QUALIFICATION.json',qraw),
                          ('reachable_execution','REACHABLE_QUALIFICATION_EXECUTION.json',eraw)]:
        meta[role]=dict(path=REMOTE+'/'+name,**put(name,raw))
    origins={}
    for name in ('affine_regions.py','dyadic_direction.py','input_io.py','ray_pipeline.py'):
        raw=(HERE/name).read_bytes();need_ref=previous['sources'][name]
        assert pin(raw)==need_ref;origins[name]=dict(unchanged=True,source='actual_risk_safe_ray_v1/'+name,**need_ref)
    name='reachable_regions.py';raw=(HERE/name).read_bytes();assert pin(raw)==q['source_files'][name]
    origins[name]=dict(unchanged=True,source='reachable_safe_ray_v1/'+name,**pin(raw))
    put('SOURCE_ORIGINS.json',(json.dumps(origins,sort_keys=True,indent=2)+'\n').encode())
    names=['affine_regions.py','dyadic_direction.py','input_io.py','ray_pipeline.py','reachable_regions.py',
           'reachable_pipeline.py','run_once.py','prepare_protocol.py','METHOD_ZH.md','SOURCE_ORIGINS.json']
    sources={name:pin((HERE/name).read_bytes()) for name in names}
    for name in names:
        if name.endswith('.py'):ast.parse((HERE/name).read_text(),filename=name)
    payload_bytes=previous['inputs']['total_pinned_input_bytes']-sum(x['bytes'] for x in previous['metadata_inputs'].values())
    resources=dict(previous['resources']);resources.update(graph_node_cap=8192,graph_positive_edge_cap=65536,
        retained_and_live_components_per_graph=100000,interval_operations_per_graph=1000000,
        winner_comparison_upper_bound_per_graph=1000000,
        counting='High-level interval calls and separate comparison upper bounds; counted components exclude temporary objects.')
    protocol=dict(schema='hepta.original177-reachable-safe-ray-proposal.v1',status='DRAFT_AWAITING_PEER_REVIEW',
        event='wsp0b80-development177-reachable-safe-ray-proposal-once-v1',remote_root=REMOTE,
        reward_root=previous['reward_root'],gate_root=previous['gate_root'],sources=sources,metadata_inputs=meta,
        scope=dict(worlds=177,states=76984,legal_actions=289166,joint_safe_actions=106996,
            normalized_original_edges=83478,normalized_rows=58214,symbolic_direction_dots=230952,
            integer_dot_multiplications=11316648,actual_BLAS_head_calls=0,Actor=0,hidden_reconstruction=0,
            probability_propagation=0,value_DP=0,PMF=0,LP=0,gradient_steps=0,new_worlds=0,independent_law_reads=0,
            stored_parameter_proposals=1,new_directional_qualification=0,new_support_qualification=0,production_changes=0),
        reused_reachable_qualification_counts=q['counts'],
        inputs=dict(metadata_files=len(meta),science_file_reads=previous['inputs']['science_file_reads'],
            total_pinned_input_bytes=payload_bytes+sum(x['bytes'] for x in meta.values()),complete_sha_and_axes_required=True),
        resources=resources,comparison='Complete new global feasible set must contain original all-state safe set; no alpha grid.',
        failure='Preserve event and partial output; no automatic rerun or resource enlargement. Cap failure is incomplete.',
        limitations=['Exact affine scores require a separate original-producer check for every distinct proposed body.',
            'All original177 worlds have already been exposed; no unseen quality or production NDU claim.',
            'Global common-eta guarantee is sufficient, not necessary, and not per-world CVaR.',
            'Historical real147 UNKNOWN and its future fence are untouched.'])
    assert len(meta)==20 and protocol['inputs']['science_file_reads']==887
    identity=put('PROTOCOL_DRAFT.json',(json.dumps(protocol,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps(dict(protocol=identity,sources=sources,inputs=protocol['inputs'],target_imports=0,actual_payload_reads=0)))

if __name__=='__main__':main()
