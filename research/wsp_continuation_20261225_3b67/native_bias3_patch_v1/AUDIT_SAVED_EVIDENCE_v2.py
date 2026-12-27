"""Read saved four-way observations and inverse inputs; zero new numerical calls."""
from pathlib import Path
import hashlib,json
H=Path(__file__).resolve().parent
P=H/'collection_rog_v1/collected/prepared_rog_v1'
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def pack(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
names=['run_q1/ORACLE.json','run_q1/MEASUREMENTS.json','run_q1/RESULT.json','run_q1/EVALUATION.json','run_q1/BIAS3_PATCH.so','compile_q1/BIAS3_PATCH.so','QUALIFICATION_PROTOCOL.json']
raw={n:(P/n).read_bytes() for n in names}
o=json.loads(raw[names[0]]);m=json.loads(raw[names[1]]);r=json.loads(raw[names[2]]);e=json.loads(raw[names[3]]);q=json.loads(raw[names[6]])
assert r['passed'] and not r['failures'] and r['phase']=='complete'
assert r['oracle']==pin(raw[names[0]]) and r['measurement_artifact']==pin(raw[names[1]]) and r['protocol']==pin(raw[names[6]])
assert e['termination_confirmed'] and e['report_complete'] and e['planned_workload_complete'] and e['outcome']=='unchanged'
assert raw[names[4]]==raw[names[5]] and pin(raw[names[4]])==r['native_image']
assert len(o['cases'])==len(m['observations'])==30
seen={};ticks=[];status={};nobs=0
for i,(a,b) in enumerate(zip(o['cases'],m['observations'])):
    assert b['index']==i and b['arguments']==a['arguments'] and b['function']==a['function'] and a['id']==q['case_axis'][i]
    seen[a['id']]=a;s=a['contract_expected_status'];status[str(s)]=status.get(str(s),0)+1
    old=bytes.fromhex(a['arguments'][2]['bytes_hex']);new=bytes.fromhex(a['expected_new_model_hex'])
    assert hashlib.sha256(new).hexdigest()==a['expected_observation']['buffers'][2]['sha256']
    if s:assert new==old
    if len(new)==32:assert new[24:]==old[24:]
    for label in ['baseline_vm','candidate_vm','baseline_native','candidate_native']:
        obs=b[label];assert {k:obs[k] for k in a['expected_observation']}==a['expected_observation'];assert len(obs['buffers'])==5;nobs+=1
        if label.endswith('_vm'):
            v=obs['ledger'];assert v['program_sha256']==q['expected_compiled_kernel']['core_sha256'] and v['core_step_policy']==q['core_step_policy'];assert v['steps']<=270234;ticks.append(v['steps'])
pairs=[]
for a in o['cases']:
    if a.get('inverse_of'):
        b=seen[a['function']+':'+a['inverse_of']];assert a['arguments'][2]['bytes_hex']==b['expected_new_model_hex'] and a['expected_new_model_hex']==b['arguments'][2]['bytes_hex'];assert len(bytes.fromhex(a['expected_new_model_hex']))==32;pairs.append([b['id'],a['id']])
assert len(pairs)==3 and status==q['oracle_status_counts'] and nobs==120
for n,b in raw.items():assert (P/n).read_bytes()==b
audit={'passed':True,'schema':'hepta.bias3-patch.saved-observation-audit.v1','inputs':{n:pin(b) for n,b in raw.items()},'four_way_observations':nobs,'complete_buffer_records':nobs*5,'inverse_pairs_32_bytes':pairs,'status_counts':status,'Core_steps_max':max(ticks),'Core_steps_sum_all60':sum(ticks),'all_inputs_after_equal':True,'new_oracle_Core_native_or_model_calls':0}
(H/'ROOT_SAVED_EVIDENCE_AUDIT.json').open('xb').write(pack(audit))
public={'schema':'hepta.bias3-patch.public-result.v1','passed':True,'independent_reference_cases':30,'independent_nested_exact_distance_calls':18,'Core_calls':60,'native_calls':60,'status_counts':status,'inverse_pairs_32_bytes':pairs,'max_Core_steps':max(ticks),'static_Core_upper':270234,'compiled_kernel':q['expected_compiled_kernel'],'source_HIA':q['new_sources']['BIAS3_PATCH.hia'],'qualification_wall_seconds':r['wall_seconds'],'coordinator_CPU_seconds':r['coordinator_CPU_seconds'],'finished_child_CPU_seconds':r['finished_child_CPU_seconds'],'peak_RSS_KiB':r['coordinator_maxrss_kib'],'saved_observation_audit':pin(pack(audit)),'actual_model_calls':0,'backward':0,'owned_calls':0,'production_adoption':False,'scope':'Fixed artificial buffers and separately supplied inverse inputs; interrupted live transaction recovery is separate.'}
(H/'PUBLIC_RESULT.json').open('xb').write(pack(public))
print(json.dumps({'passed':True,'observations':nobs,'buffers':nobs*5,'inverse_pairs':3,'max_Core':max(ticks),'public_result':pin(pack(public))}))
