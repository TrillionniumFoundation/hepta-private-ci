"""Prepare identities from already saved metadata; never decode scientific arrays."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
REMOTE='/home/qian-qi/wsp0b80-development177-safe-ray-proposal-v1'
REWARD='/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once'
GATE='/home/qian-qi/wsp0b80-development177-global-hinge-action-gate-v1/actual_once'


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    reward_local=WORK/'head147_reward_only_export_preparation_v1/execution_v2/downloaded_output'
    gate_local=WORK/'global_hinge_action_gate_v1/downloaded_output'
    rm={row['name']:row for row in json.loads((reward_local/'OUTPUT_MANIFEST.json').read_text())}
    gm={row['name']:row for row in json.loads((gate_local/'OUTPUT_MANIFEST.json').read_text())}
    metadata={}
    for role,root,directory,name in (
            ('reward_manifest',REWARD,reward_local,'OUTPUT_MANIFEST.json'),
            ('reward_case_index',REWARD,reward_local,'CASE_INDEX.json'),
            ('reward_result',REWARD,reward_local,'RESULT.json'),
            ('binding',REWARD,reward_local,'PARAMETER_BINDING.json'),
            ('gate_manifest',GATE,gate_local,'OUTPUT_MANIFEST.json'),
            ('gate_result',GATE,gate_local,'RESULT.json'),
            ('global_eta',GATE,gate_local,'GLOBAL_PARENT_THRESHOLD.json')):
        metadata[role]=dict(path=root+'/'+name,**pin((directory/name).read_bytes()))
    metadata['gate_case_index']=dict(path=GATE+'/CASE_INDEX.json',**{k:gm['CASE_INDEX.json'][k] for k in ('bytes','sha256')})
    original_selection=WORK/'head147_reward_only_export_preparation_v1/SELECTED_INPUT_IDENTITIES.json'
    metadata['selection']=dict(path=str(Path(REWARD).parent/'allowed_inputs/SELECTED_INPUT_IDENTITIES.json'),**pin(original_selection.read_bytes()))
    copies={
        'SYNTHETIC_QUALIFICATION_RESULT.json':('qualification',WORK/'risk_safe_ray_v1/synthetic_once/RESULT.json'),
        'SYNTHETIC_QUALIFICATION_EXECUTION.json':('qualification_execution',WORK/'risk_safe_ray_v1/ORIGINAL_EXECUTION_RESULT.json'),
        'REWARD_H_STATUS.json':('reward_H_status',WORK/'head147_reward_only_export_preparation_v1/execution_v2/reward177ExportStatus.json'),
        'REWARD_H_LOG.json':('reward_H_log',WORK/'head147_reward_only_export_preparation_v1/execution_v2/reward177ExportRead.json'),
        'GATE_H_ORIGINAL.json':('gate_H_original',WORK/'global_hinge_action_gate_v1/execution/SCIENCE_STATUS_AND_LOG.json'),
    }
    for name,(role,source) in copies.items():
        raw=source.read_bytes()
        with (HERE/name).open('xb') as file:
            file.write(raw)
        metadata[role]=dict(path=REMOTE+'/'+name,**pin(raw))
    source_names=['affine_regions.py','dyadic_direction.py','input_io.py','ray_pipeline.py','run_once.py','prepare_protocol.py','DIRECTIONAL_PROPOSAL_METHOD_ZH.md']
    sources={name:pin((HERE/name).read_bytes()) for name in source_names}
    names=[]
    for ordinal in range(177):
        prefix=f'development_{ordinal:03d}'
        names.extend(rm[prefix+'/'+name] for name in ('OWN_SAFE_INPUTS.json.gz','H48.f64le.gz','PARENT_Q6.f64le.gz','PARENT_ACTIONS.u8'))
        names.append(gm[prefix+'_RISK_GATE.json.gz'])
    names.extend(rm[name] for name in ('PARENT_BODY196.f64le','REFERENCE_BODY196.f64le'))
    protocol=dict(schema='hepta.original177-risk-safe-ray-proposal.v1',status='DRAFT',
        event='wsp0b80-development177-joint-risk-safe-ray-proposal-once-v1',remote_root=REMOTE,
        reward_root=REWARD,gate_root=GATE,sources=sources,metadata_inputs=metadata,
        scope=dict(worlds=177,states=76984,legal_actions=289166,joint_safe_actions=106996,
            symbolic_direction_dots=230952,integer_dot_multiplications=11316648,original_BLAS_head_calls=0,
            Actor=0,hidden_reconstruction=0,DP=0,LP=0,PMF=0,gradient_steps=0,new_worlds=0,independent_law_reads=0,
            stored_parameter_proposals=1,actual_producer_admission=False,production_changes=0,
            scoring='saved parent Q6 plus exact cached-H48 dot of the original q147 parameter direction'),
        qualification=dict(reused_interval_event='wsp0b80-safe-affine-ray-synthetic-once-v1',
            new_dyadic_families=40,new_exact_dot_comparisons=120,new_synthetic_parameter_bodies=7,new_parameter_word_checks=1372),
        inputs=dict(metadata_files=len(metadata),science_file_reads=len(names),
            total_pinned_input_bytes=sum(x['bytes'] for x in metadata.values())+sum(x['bytes'] for x in names),
            complete_sha_and_axes_required=True),
        resources=dict(CPU_soft_hard_seconds=[180,181],AS_bytes=512<<20,one_CPU=True,nice_min=15,
            scientific_CPU_seconds=170,scientific_wall_seconds=195,alarm_seconds=220,H_timeout_seconds=270,
            H_memory_max_bytes=768<<20,H_CPU_quota_percent=100,NOFILE=64,CORE=0,
            input_file_bytes=4<<20,input_expanded_bytes=16<<20,input_open_count=1024,
            output_file_bytes=4<<20,output_total_bytes=16<<20,output_file_count=256,terminal_reserve_bytes=1<<20,
            rational_bits=8192,region_component_cap=4096),
        source_admission='Original reward H1a29c7e04a3 and risk H1a29cd68e17 durable exit0/full logs are rechecked from original raw saved receipts.',
        failure='Original event and partial output retained; no automatic same-event rerun or limit change. Interval/resource rejection is not empty feasibility.',
        limitations=['All data are original exposed development177.','Exact affine surrogate is not an actual BLAS forward.',
            'No accuracy, mean, CVaR, NDU or market-PnL improvement is measured in this event.',
            'Historical real147 UNKNOWN and its fence remain untouched.'])
    raw=(json.dumps(protocol,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    with (HERE/'PROTOCOL_DRAFT.json').open('xb') as file:
        file.write(raw)
    print(json.dumps(dict(protocol=pin(raw),inputs=protocol['inputs'],sources=sources),ensure_ascii=False))


if __name__=='__main__':
    main()
