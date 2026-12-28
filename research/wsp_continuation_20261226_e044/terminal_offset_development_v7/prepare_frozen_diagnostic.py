"""Freeze reviewed source/old-input identities only; never run diagnostics."""
from pathlib import Path
import ast,hashlib,json

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def identity(path):return {'local_path':str(path.resolve()),**pin(path.read_bytes())}

def main():
    here=Path(__file__).resolve().parent;old=here.parent
    p=json.loads((here/'DEVELOPMENT_DIAGNOSTIC_DRAFT.json').read_bytes())
    if Path(p['local_execution_identity']['run_root']).exists():raise ValueError('execution root already exists')
    original_raw=(old/'FROZEN_PROTOCOL.json').read_bytes()
    if pin(original_raw)['sha256']!='ea3981b2befb5bf46ccaa443816633bf0468cc3be8c42e09bf357df32fada875':raise ValueError('v6 protocol')
    original=json.loads(original_raw)
    inherited=['context.py','worlds.py','baseline_certificate.py','source/joint_deploy.py','source/joint_task.py',
               'source/legacy_task.py','source/planning.py','source/risk_graph.py','source/risk_summary.py','source/policy.py']
    fresh=['terminal_offset_program.py','diagnostic_common.py','diagnostic_world.py','diagnostic_worker.py',
           'diagnostic_aggregate.py','run_local_diagnostic.py','prepare_frozen_diagnostic.py']
    p['sources']={}
    for name in inherited:
        row=identity(old/name)
        if {k:row[k] for k in ('bytes','sha256')}!=original['sources'][name]:raise ValueError('inherited source '+name)
        p['sources']['inherited/'+name]=row
    for name in fresh:
        source=here/name;ast.parse(source.read_bytes(),filename=name)
        p['sources'][name]=identity(source)
    for name,row in p['inputs'].items():
        if pin(Path(row['local_path']).read_bytes())!={k:row[k] for k in ('bytes','sha256')}:raise ValueError('old input '+name)
    p['state']='FROZEN_DEVELOPMENT_DIAGNOSTIC'
    p['inherited_source_root']=str(old)
    p['local_environment_preflight']=identity(here/'LOCAL_EXECUTION_PREFLIGHT.json')
    p['human_protocol']=identity(here/'DEVELOPMENT_DIAGNOSTIC_DRAFT.zh.md')
    p['caps']['coordinator_CPU_soft_seconds']=60;p['caps']['coordinator_CPU_hard_seconds']=61
    p['caps']['output_cap_scope']='16 MiB completed-output acceptance gate, with pre-stage allowances and post-stage audit; not an OS aggregate quota on failure artifacts or logs. Each file still has hard 4 MiB FSIZE.'
    p['failure_output_scope']='A hard CPU/AS/FSIZE or outer-wall failure can leave partial files. Preserve actual exit status and all existing bytes; no trimming or retry. Ordinary exception receipts are attempted, not guaranteed past hard limits.'
    p['resource_measurements']='Own Linux ru_maxrss at receipt plus coordinator cumulative RUSAGE_CHILDREN peak after each reaped child; the latter is not an isolated per-stage peak.'
    p['numerical_profile']={'integer_decimal_string_digits':4300,
        'existing_input_inspection':identity(here/'EXISTING_RATIONAL_LENGTHS.json'),
        'scope':'Preserve the inspected Python default 4300-digit decimal conversion bound. Old saved input maximum is 720 digits per numerator/denominator; this does not bound new exact arithmetic. Exceeding the fixed limit is a retained failure, not permission to change representation or precision.'}
    p['cross_environment_scope']='Baseline actions/PMF equality is required, but does not prove old ROG p/q or all counterfactual branch arithmetic bit identity. New words and graph hashes belong to this local replay.'
    p['execution_requires']='Root publication commit, byte-equal readback and matching protocol authority; no science has run.'
    p.pop('source_plan',None)
    target=here/'PROTOCOL.json';target.write_bytes(json.dumps(p,sort_keys=True,indent=2).encode()+b'\n')
    files=[];prefix='research/wsp_continuation_20261226_e044/terminal_offset_development_v7/'
    public=fresh+['PROTOCOL.json','DEVELOPMENT_DIAGNOSTIC_DRAFT.zh.md','MECHANISM_DRAFT.zh.md',
                  'LOCAL_EXECUTION_PREFLIGHT.json','LOCAL_PREFLIGHT_FAILURE_001.json','ROOT_THEORY_SECTIONS_1_4_REVIEW.json',
                  'EXISTING_RATIONAL_LENGTHS.json','prepare_diagnostic_draft.py','DEVELOPMENT_DIAGNOSTIC_DRAFT.json']
    for name in public:
        files.append({'repository_path':prefix+name,**identity(here/name)})
    receipt={'schema':'hepta-terminal-development-freeze-and-publication-map','protocol':identity(target),'files':files,
             'inherited_source_origin':'already published v6 source pins in protocol; no duplicate binary model',
             'new_model_decodes':0,'new_Actor_calls':0,'new_graph_reconstructions':0,'new_fits':0,'actual_execution_launched':False}
    out=here/'PUBLICATION_MAP.json';out.write_bytes(json.dumps(receipt,sort_keys=True,indent=2).encode()+b'\n')
    print(json.dumps({'protocol':identity(target),'map':identity(out),'files':len(files),'source_count':len(p['sources']),'new_science':0}))

if __name__=='__main__':main()
