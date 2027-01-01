"""Prepare source and saved-metadata identities only; no graph or PMF calculation."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
REMOTE='/home/qian-qi/wsp0b80-development177-global-hinge-action-gate-v1'
REWARD='/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once'
PMF='/home/qian-qi/wsp0b80-development177-own-e6-pmf-export-v1/export_once'
SPECS={
    'reward_manifest':(WORK/'head147_reward_only_export_preparation_v1/execution_v2/downloaded_output/OUTPUT_MANIFEST.json',
        REWARD+'/OUTPUT_MANIFEST.json',96498,'7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26'),
    'reward_case_index':(WORK/'head147_reward_only_export_preparation_v1/execution_v2/downloaded_output/CASE_INDEX.json',
        REWARD+'/CASE_INDEX.json',24963,'f2ff30585139283f3ae98fb0e1180ac0fc0000a787eb4ac0ea37c4855e58bc44'),
    'pmf_manifest':(WORK/'development177_own_pmf_export_v1/downloaded_output/OUTPUT_MANIFEST.json',
        PMF+'/OUTPUT_MANIFEST.json',47447,'a328709a7db2af92f5d348e1b601995da9ef10c9f0c6414be5dbe91016dac53f'),
    'pmf_case_index':(WORK/'development177_own_pmf_export_v1/downloaded_output/CASE_INDEX.json',
        PMF+'/CASE_INDEX.json',97703,'9501c075ce311e2040ae61eddc212fd8c5b9a8fecd2f754a5bb524a3ad727b1d'),
    'pmf_result':(WORK/'development177_own_pmf_export_v1/downloaded_output/RESULT.json',
        PMF+'/RESULT.json',1554,'45ad9e7ef0925e5f1be30d28a17bc3d1f9cfed1174179e85a92baceae3e91bb8')}


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    metadata={}
    for role,(local,remote,size,digest) in SPECS.items():
        raw=local.read_bytes()
        assert pin(raw)==dict(bytes=size,sha256=digest)
        metadata[role]=dict(path=remote,**pin(raw))
    qualification=(ROOT/'synthetic_once/RESULT.json').read_bytes()
    assert pin(qualification)==dict(bytes=4042,sha256='18c92f8fb8c236c960dadbdf807f4e5d031f50a1ef29f7462680d68ffcf9fb32')
    qualification_ref=dict(path=REMOTE+'/SYNTHETIC_RESULT.json',**pin(qualification))
    with (ROOT/'SYNTHETIC_RESULT.json').open('xb') as f:
        f.write(qualification)
    names=['MATHEMATICS_ZH.md','exact_math.py','loss_core.py','directed_mixture.py',
           'common_threshold.py','saved_inputs.py','gate_pipeline.py','run_actual_once.py',
           'run_actual_export.sh','prepare_actual_protocol.py']
    sources={}
    for name in names:
        raw=(ROOT/name).read_bytes()
        if name.endswith('.py'):
            ast.parse(raw,filename=name)
        sources[name]=pin(raw)
    qualified=json.loads((ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json').read_bytes())
    for name in ('exact_math.py','loss_core.py','directed_mixture.py','common_threshold.py'):
        assert sources[name]==qualified['sources'][name]
    protocol=dict(schema='hepta.development177-common-eta-risk-action-gate.v1',
        event='wsp0b80-development177-common-eta-risk-action-gate-once-v1',
        status='DRAFT_NOT_FOR_EXECUTION',remote_root=REMOTE,reward_root=REWARD,pmf_root=PMF,
        sources=sources,metadata_inputs=metadata,synthetic_result=qualification_ref,
        scope=dict(worlds=177,states=76984,legal_actions=289166,normalized_edges=83478,
            normalized_rows=58214,source_law='own',worlds_previously_exposed=True,
            root_PMF_role='e6_learned_pmf',uniform_world_weight='1/177',tail_mass='1/20',
            research_kappa_grid=['0','1/4','1','4'],new_fixed_policy_distribution_passes=177,
            new_Actor=0,new_hidden_or_head_forwards=0,gradient_steps=0,
            new_Bellman_maximizations=0,independent_law_reads=0,new_worlds=0,
            actual_weight_candidates=0,production_NDU=False),
        resources=dict(CPU_soft_hard_seconds=[180,181],AS_bytes=768<<20,NOFILE=64,CORE=0,
            nice_min=15,single_CPU=True,alarm_seconds=220,outer_timeout_KILL_seconds=240,
            H_timeout_seconds=270,H_memory_max_bytes=1<<30,H_CPU_quota_percent=100,
            scientific_CPU_seconds=170,scientific_wall_seconds=195,explicit_arithmetic_operations=60000000,
            rational_bits=16384,preoperation_bits=32770,complete_PMF_atoms_per_state=81,
            input_file_max=4<<20,input_expanded_max=16<<20,
            output_file_max=4<<20,output_expanded_per_case_max=64<<20,
            output_total_including_lock=64<<20,terminal_reserve=1<<20),
        failure='Retain exact original event and partial output. No candidate, midpoint eta, mass pruning, limit extension or new-key automatic replay.',
        accounting='All process CPU/wall includes imports, pinned reads, fixed-policy distributions, risk gates, serialization/fsync. Explicit arithmetic counters exclude Python reference comparisons and reused directed-envelope internals. Outer H/tool/network costs separate; final stdout snapshots precede stdout flush.',
        historical_unknown='No old real147 invocation, historical UNKNOWN effect or baseline profile is reused or declared closed.',
        command=['/usr/bin/nice','-n','15','/bin/sh',REMOTE+'/run_actual_export.sh','<PROTOCOL_SHA256>'])
    raw=(json.dumps(protocol,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
    with (ROOT/'ACTUAL_PROTOCOL_DRAFT.json').open('xb') as f:
        f.write(raw)
    print(json.dumps(dict(protocol=pin(raw),source_files=len(sources),target_imports=0,
                         graphs_read=0,PMFs_calculated=0)))


if __name__=='__main__':
    main()
