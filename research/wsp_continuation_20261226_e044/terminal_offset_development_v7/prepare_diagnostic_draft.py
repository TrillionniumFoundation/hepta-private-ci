"""Metadata-only plan from saved v6 receipts; no model/Actor/graph/fit imports."""
from pathlib import Path
import gzip,hashlib,json

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n'

def main():
    here=Path(__file__).resolve().parent
    saved=Path('/dev/shm/e044_r26/neuron_v6_complete/artifacts')
    index=json.loads((saved.parent/'ARTIFACT_INDEX.json').read_bytes())
    names=['MODEL.private.json.gz','TRAIN_PUBLICS.json','SELECTION_PUBLICS.json',
           'TRAIN_PMFS_00.private.json.gz','TRAIN_PMFS_01.private.json.gz',
           'SELECTION_PMFS.private.json.gz','COMPILED.json','CANDIDATES_SEALED.json']
    inputs={};data={}
    for name in names:
        raw=(saved/name).read_bytes();assert pin(raw)==index[name]['identity']
        inputs[name]={'local_path':str(saved/name),**pin(raw)}
        if name!='MODEL.private.json.gz':data[name]=json.loads(gzip.decompress(raw) if name.endswith('.gz') else raw)
    groups={'train':data['TRAIN_PMFS_00.private.json.gz']+data['TRAIN_PMFS_01.private.json.gz'],
            'selection':data['SELECTION_PMFS.private.json.gz']}
    assert len(groups['train'])==32 and len(groups['selection'])==16
    blocks=[];records=[]
    for cohort,rows in groups.items():
        for i,row in enumerate(rows):
            assert row['world']==i
            records.append({'cohort':cohort,'index':i,'expected_augmented_states':row['actions']['e6']['bytes'],
                            'e6_actions':row['actions']['e6'],'e6_PMF':pin(canon(row['PMFs']['e6']))})
        for start in range(0,len(rows),8):
            blocks.append({'id':cohort+'_'+str(start//8),'cohort':cohort,'start':start,'stop':start+8,
                           'Actor_call_cap':sum(r['actions']['e6']['bytes'] for r in rows[start:start+8])})
    eta=data['COMPILED.json']['pooled_eta']
    p={'schema':'hepta-terminal-offset-development-diagnostic-draft-v7','state':'DRAFT_NOT_AUTHORIZED_NOT_EXECUTED',
       'classification':'exposed-v6 development mechanism diagnostic; no generalization inference',
       'v6_preregistration':'bae2d866c53472d1b113917fad95735e4e46caa6',
       'v6_archive_sha256':'c6916ac216f01c4f2f41a3a7b2a0866e8fc3b34ba4f64565dab4222c18aea234',
       'inputs':inputs,'world_records':records,'worker_blocks':blocks,
       'program_eta_menu':['0','1',eta],'same_three_programs_in_both_cohorts':True,
       'baseline_gate_eta':{'train':eta,'selection':data['CANDIDATES_SEALED.json']['summaries']['e6']['eta']},
       'calls':{'new_public_draws':0,'new_seeds':0,'new_fits':0,'checkpoint_edits':0,
                'existing_world_reconstructions':48,'expected_original_Actor_calls':24760,
                'hard_original_Actor_cap':sum(x['expected_augmented_states'] for x in records),
                'additional_network_calls_for_offset_programs':0},
       'caps':{'worker_count':6,'worlds_per_worker':8,'summary_workers':1,'CPU_soft_seconds':45,'CPU_hard_seconds':46,
               'wall_seconds':60,'address_space_bytes':1<<30,'single_file_bytes':4<<20,'worker_zip_bytes':2<<20,
               'total_durable_output_bytes':16<<20,'disk_reserve_bytes':8<<20,'CPU_cores':1,
               'total_stage_soft_CPU_upper_seconds':315,'coordinator_wall_deadline_seconds':600},
       'runtime_plan':'One local execution using newly recorded existing interpreter/dependencies. Original ROG numerical outputs are hard cross-environment gates, not assumed reproducible.',
       'source_plan':{'reuse_pinned_v6':['context.py','worlds.py::graph only','baseline_certificate.py','source/joint_deploy.py',
            'source/joint_task.py','source/legacy_task.py','source/planning.py','source/risk_graph.py'],
            'terminal_offset_program.py':pin((here/'terminal_offset_program.py').read_bytes()),
            'worker_aggregator_driver':'pending implementation/review/freeze'},
       'required_gates':['all input hashes','no sampler or random seed','old public order','augmented state counts',
           'every original augmented action byte SHA','every original payoff probability and calls exact Fraction',
           'actual p/q from one uncached original Actor.predict per physical state','unchanged checkpoint hash'],
       'failure_contract':'Mismatch/nonfinite/limit/incomplete result is retained and stops. No automatic environment reinterpretation, retry, row pruning, menu change or partial-completion claim.',
       'retention':'All three programs and complete PMFs retained. Save original physical score/belief words once, graph and action identities, counts and bounded witnesses. No eta winner or production adoption.',
       'scope_document':'DEVELOPMENT_DIAGNOSTIC_DRAFT.zh.md'}
    assert p['calls']['hard_original_Actor_cap']==25965
    out=here/'DEVELOPMENT_DIAGNOSTIC_DRAFT.json';out.write_bytes(json.dumps(p,sort_keys=True,indent=2).encode()+b'\n')
    print(json.dumps({'draft':str(out),**pin(out.read_bytes()),'blocks':blocks,'new_Actor_or_graph_or_fit':0}))

if __name__=='__main__':main()
