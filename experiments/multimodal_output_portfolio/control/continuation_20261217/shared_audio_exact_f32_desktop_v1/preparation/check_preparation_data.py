"""Pure bytes/JSON/static-literal audit; does not parse or import candidate Python."""
from pathlib import Path
import base64
import hashlib
import json
import re

P=Path('/workspace/scratch/722d298732ac/.audit_tmp/audio_exact_desktop_preparation_v1')
OLD=P.parent/'audio_exact_realization_preparation_v1'
rows=[]
def ck(name,ok,detail=None):
    rows.append({'name':name,'passed':bool(ok),'detail':detail})
    if not ok:raise ValueError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(n):return (P/n).read_bytes()
def obj(n):return json.loads(read(n))
def pins(b,p):return len(b)==p['bytes'] and sha(b)==p['sha256'] and ('git_blob' not in p or git(b)==p['git_blob'])

delta=obj('RUNNER_EXACT_DELTA.json');a=read('runner.original.py').decode();b=a
for i,x in enumerate(delta['replacements']):
    ck('source_forward_unique_'+str(i),b.count(x['before'])==1)
    b=b.replace(x['before'],x['after'])
ck('source_forward_complete',b.encode()==read('runner.py'))
for i,x in reversed(list(enumerate(delta['replacements']))):
    ck('source_reverse_unique_'+str(i),b.count(x['after'])==1)
    b=b.replace(x['after'],x['before'])
ck('source_reverse_complete',b==a)
ck('source_base_pin',pins(a.encode(),delta['baseline']))
ck('source_final_pin',pins(read('runner.py'),delta['candidate']))
old=json.loads((OLD/'INPUT.json').read_bytes());spec=obj('INPUT.json');d=obj('INPUT_DELTA.json')
def transform(v):
    if isinstance(v,str):return v.replace(d['old_task'],d['new_task'])
    if isinstance(v,list):return [transform(x) for x in v]
    if isinstance(v,dict):return {k:transform(x) for k,x in v.items()}
    return v
rebuilt=transform(old);rebuilt['schema']=d['new_schema']
for k in d['remove']:rebuilt.pop(k)
rebuilt.update(d['add_or_replace'])
ck('input_exact_json_reconstruction',rebuilt==spec)
ck('input_old_pin',pins((OLD/'INPUT.json').read_bytes(),d['old']))
ck('input_new_pin',pins(read('INPUT.json'),d['new']))
ck('all64_roles',len(spec['roles'])==64 and sum(x['bytes'] for x in spec['roles'].values())==20108943)
for k,x in spec['roles'].items():
    ck('role_byte_identity_'+k,(x['bytes'],x['sha256'])==(old['roles'][k]['bytes'],old['roles'][k]['sha256']))
for k,x in spec['sources'].items():
    ck('dependency_byte_identity_'+k,(x['bytes'],x['sha256'])==(old['sources'][k]['bytes'],old['sources'][k]['sha256']))
for k in ['accepted_checkpoint_sha256','accepted_functional_id','train_contexts','limits','science_evaluation_schedule','output_caps','parameter_R8_enforced']:
    ck('science_unmodified_'+k,spec[k]==old[k])
ck('role_development_count',sum(k.startswith('dev_') for k in spec['roles'])==19)
ck('full_baseline_from_current_candidate',all('train_candidate/' in x['member'] for k,x in spec['roles'].items() if k.startswith(('tree_','bundle_','baseline_'))))
ck('current_cp_from_proposed',spec['roles']['incumbent_checkpoint']['member']=='checkpoints/proposed.f32le')
ck('87_output_caps',len(spec['output_caps'])==87 and sum(spec['output_caps'].values())==77898596)
reuse=obj('REUSE_LEDGER.json')
ck('same_27_definitions',len(reuse['unchanged_textual_top_level_definitions'])==27)
for k in ['cgroup_snapshot','output_caps','bias_change','verify_method','bind_occurrences','functional','load_development_archive']:
    ck('protected_definition_'+k,k in reuse['unchanged_textual_top_level_definitions'])
source=read('runner.py').decode()
ck('zero_swap_gate_retained','need(swap == "0", "observed zero additional swap")' in source)
ck('core_sha_literal_preserved','807522648f78fbc9a107cb256c11be9396032b88bb2de0c26eb0041558d36339' in source)
run=obj('RUN.json');stage=obj('STAGE_INPUT.json');budget=obj('BUDGET.json')
for n,p in [('launch.py',run['launcher']),('runner.py',run['runner']),('INPUT.json',run['science_input'])]:ck('RUN_pin_'+n,pins(read(n),p))
ck('unit_same',('UNIT = "'+run['unit']+'"') in source and ("UNIT = '"+run['unit']+"'") in read('launch.py').decode())
properties=['Restart=no','MemoryAccounting=yes','CPUAccounting=yes','MemoryMax=1073741824','MemorySwapMax=0','CPUQuota=100%','CPUQuotaPeriodSec=100ms','RuntimeMaxSec=595s','TimeoutStartSec=10s','TimeoutStopSec=5s','KillMode=control-group','SendSIGKILL=yes','NoNewPrivileges=yes','Nice=15']
ck('exact14_unit_properties',run['properties']==properties)
ck('carrier_30_caps',len(run['carrier_caps'])==30 and sum(run['carrier_caps'].values())==5472256)
ck('stage_19_payloads',len(stage['payloads'])==len({x['name'] for x in stage['payloads']})==19)
ck('stage_stdin_bound',len(read('STAGE_INPUT.json'))<=1<<20)
decoded={}
for x in stage['payloads']:
    b=base64.b64decode(x['base64'],validate=True);decoded[x['name']]=b;ck('inline_full_identity_'+x['name'],pins(b,x))
for k,n in [('runner','runner.py'),('science_input','INPUT.json'),('bank_files','BANK_FILES.json')]:ck('stage_fixed_role_'+k,pins(decoded[n],stage[k]))
ck('science_input_inside_stage',decoded['INPUT.json']==read('INPUT.json'))
ck('launcher_inside_stage',decoded['launch.py']==read('launch.py'))
ck('run_inside_stage',decoded['RUN.json']==read('RUN.json'))
ck('full232core_inside_stage',pins(decoded['sources/audio_bias_exact.py'],spec['sources']['audio_bias_exact']))
for k,x in spec['roles'].items():
    if x['carrier']=='engineering':ck('old_engineering_'+k,pins(decoded[str(Path(x['path']).relative_to(spec['task_root']))],x))
bank=json.loads(decoded['BANK_FILES.json'])
ck('bank145_exact_old_bytes',decoded['BANK_FILES.json']==(OLD/'BANK_FILES.json').read_bytes())
ck('bank_scope',len(bank)==145 and sum(x['bytes'] for x in bank.values())==1789527)
create=obj('CREATE_STAGE.json');ck('current_CREATE_schema',set(create)=={'host','path','expected_version','data_base64'} and create['expected_version']=='absent')
ck('CREATE_full_source',base64.b64decode(create['data_base64'],validate=True)==read('stage_desktop.py'))
for n,input_name,source_name in [('STAGE_PROCESS.json','STAGE_INPUT.json','stage_desktop.py'),('PROCESS.json','RUN.json','launch.py')]:
    x=obj(n);ck(n+'_stdin',x['stdin'].encode()==read(input_name))
    ck(n+'_args_input',x['args'][-1]==sha(read(input_name)))
    ck(n+'_args_source',x['args'][-3]==sha(read(source_name)))
    ck(n+'_normal_fields',set(x)=={'host','executable','args','cwd','idempotency_key','timeout_seconds','memory_max_bytes','cpu_quota_percent','nice','stdin'})
    ck(n+'_isolated_plain_data_outer',x['args'][:4]==['-I','-S','-B','-u'])
    ck(n+'_no_unknown_swap_field','memory_swap_max_bytes' not in x)
ck('new_science_process_660_128',obj('PROCESS.json')['timeout_seconds']==660 and obj('PROCESS.json')['memory_max_bytes']==128<<20)
ck('new_stage_process_120_256',obj('STAGE_PROCESS.json')['timeout_seconds']==120 and obj('STAGE_PROCESS.json')['memory_max_bytes']==256<<20)
ck('budget_stage_raw',budget['staging']['inline_decoded_bytes']==sum(len(b) for b in decoded.values()))
ck('budget_stage_stdin',budget['staging']['stdin_bytes']==len(read('STAGE_INPUT.json')))
ck('budget_40MiB',budget['staging']['file_bytes_before_environment_and_report']+65536+262144<40<<20)
ck('budget_192MiB', (40<<20)+(96<<20)+budget['carrier']['sum_success_carrier_caps']+budget['postdecision_dev']['materialized_bytes'] <192<<20)
ck('full_science_limits_never_enlarged',budget['science']['limits']==old['limits'])
ck('same_old32floor_role',decoded['evidence/run_bound.original.json']==(OLD/'evidence/run_bound.original.json').read_bytes())
report={'schema':'hepta.exact-desktop-author-pure-data-checks.v1','checks':rows,'passed':all(x['passed'] for x in rows),
        'check_count':len(rows),'candidate_imports':0,'AST_or_compiler_calls':0,'model_or_solver_calls':0,'H_jobs_started':0,
        'negative_preparation_readers':[{'kind':'wrong_key_lookup','detail':'First summary reader requested resources instead of actual limits; KeyError, no candidate execution.'}],
        'runtime_resources_match_not_evaluated':True,'actual_new_scientific_result':None}
(P/'STATIC_CHECKS.json').write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({'passed':report['passed'],'checks':len(rows),'bytes':(P/'STATIC_CHECKS.json').stat().st_size}))
