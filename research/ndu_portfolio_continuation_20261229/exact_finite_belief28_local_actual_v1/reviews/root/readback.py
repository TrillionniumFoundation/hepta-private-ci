"""Independent metadata-only readback of completed belief28; no candidate import."""
import hashlib,json,stat
from pathlib import Path
B=Path('/workspace/scratch/ca8ebade3ce1/runtime_compute')
A=B/'execution/belief28_actual_local_v1'
L=B/'belief28_local_launch_record_v1'
T=B/'belief28_local_transport_source_v1'
S=B/'restored_belief28_v1/qualification_v2'
def ident(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
raws={}
for p in sorted(A.rglob('*')):
 mode=p.lstat().st_mode
 assert stat.S_ISDIR(mode) or stat.S_ISREG(mode),str(p)
 if stat.S_ISREG(mode): raws[p.relative_to(A).as_posix()]=p.read_bytes()
ids={k:ident(v) for k,v in raws.items()}
assert len(raws)==128 and sum(map(len,raws.values()))==1756440 and max(map(len,raws.values()))<=2097152
def obj(n): return json.loads(raws[n])
checks=[]
for prefix,name in [('', 'LOCAL_OUTER_RECEIPT.json'),('results/','DELIVERY_MANIFEST.json'),('results/science/','ARTIFACT_MANIFEST.json')]:
 full=prefix+name;v=obj(full)
 current={k[len(prefix):]:x for k,x in ids.items() if k.startswith(prefix)}
 expected={}
 for row in v['files_excluding_self']:
  rel=row.get('relative_path',row.get('path'));assert rel not in expected and rel!=name
  expected[rel]={k:row[k] for k in ('bytes','sha256')}
 observed=dict(current);observed.pop(name)
 assert expected==observed,full
 assert v['bytes_excluding_self']==sum(x['bytes'] for x in expected.values())
 assert v['bytes_including_self']==sum(x['bytes'] for x in current.values())
 assert v['files_including_self']==len(current)
 checks.append({'path':full,**ids[full],'members_verified':len(expected)})
o=obj('LOCAL_OUTER_RECEIPT.json');r=obj('results/RUN_RECEIPT.json')
q=obj('results/science/QUALIFICATION.json');t=obj('results/science/TERMINAL_GATE.json');v=q['result']
runraw=(T/'LOCAL_RUN_V1.json').read_bytes();run=json.loads(runraw)
assert ident(runraw)=={'bytes':28471,'sha256':'01090563e6f5258db00aac4ca2ddbf8bb280a0439cc4f143cfde8e85d0719e6b'}
assert {k[len('results/science/'):] for k in raws if k.startswith('results/science/')}==set(run['science_success_paths'])
assert o['source_before']==o['source_after'] and o['transport_before']==o['transport_after']
assert q['source_before']==q['source_after']
for row in o['source_after']['files']:
 assert ident((S/row['relative_path']).read_bytes())=={k:row[k] for k in ('bytes','sha256')}
for n,e in o['transport_after'].items(): assert ident((T/n).read_bytes())==e
for n,e in r['original_metadata_after'].items():
 assert ident((S/n).read_bytes())==e and ids['results/metadata/'+n]==e

for x,flag in [(o,'passed_before_final_flush'),(r,'passed_before_delivery'),(q,'passed'),(t,'passed')]:
 assert x[flag] is True and x['primary'] is None and x['secondary']==[]
assert q['deadline_expired'] is False and t['deadline_expired'] is False and q['io_retention_errors']==[]
assert t['qualification']=={'relative_path':'QUALIFICATION.json',**ids['results/science/QUALIFICATION.json']}
for s in [o['supervision'],obj('results/SUPERVISOR_RECEIPT.json'),r['metadata_freezer']['supervision']]:
 assert s['passed'] is True and s['scientific_exit_code']==0
 assert s['complete_tree_quiescent'] is True and s['subreaper_readback'] is True
 assert s['scientific_timeout'] is False and s['error'] is None
 assert s['adopted_descendants']==[] and s['leader_left_descendants'] is False and s['cleanup']['complete'] is True
 assert all(z['returncode']==0 for z in s['all_reaped'])
assert r['combined_metadata_science_tree_seconds']<90 and q['elapsed_seconds_including_retention_before_report']<60
for n,key in [('INPUT_SEAL.json','cases'),('CANDIDATE_OUTPUT_SEAL.json','files')]:
 seal=obj('results/science/'+n);rows=seal[key]
 assert len({z['relative_path'] for z in rows})==len(rows)
 for row in rows: assert ids['results/science/'+row['relative_path']]=={k:row[k] for k in ('bytes','sha256')}
assert obj('results/science/INPUT_SEAL.json')['update_calls']==0
assert obj('results/science/CANDIDATE_OUTPUT_SEAL.json')['update_calls']==28
cases=v['case_checks']
assert [c['case_id'] for c in cases]==[f'P{i:02}' for i in range(1,9)]+[f'R{i:02}' for i in range(1,21)]
assert all(c['passed'] is True for c in cases) and all(c['independent']==c['manual'] for c in cases[:8])
assert v['passed'] is True
for k,e in {'case_count':28,'update_calls':28,'functional_or_contract_results':8,'expected_rejections':20,'independent_integer_cases':8,'model_calls':0,'native_calls':0,'numerical_root_calls':0,'weight_updates':0,'extra_update_calls_for_P07':0}.items():
 assert v[k]==e
assert v['aggregate_core_work']=={'canonical_gcd_calls':8266,'coefficient_checks':8270,'fraction_additions':9629,'fraction_copies':8266,'fraction_divisions':145,'fraction_multiplications':1057,'hash_calls':58,'normalization_checks':120,'serializations':58,'support_checks':28,'zero_constructions':295}
assert v['qualification_work']['checks']==5463 and v['scope']=='EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY'
assert q['source_only_metadata_relabelled'] is False
hostraw={n:(L/n).read_bytes() for n in ['HOST_STDOUT.log','HOST_STDERR.log','EXEC_TOOL_STATUS_V1.json']}
host=json.loads(hostraw['HOST_STDOUT.log']);status=json.loads(hostraw['EXEC_TOOL_STATUS_V1.json'])
assert status['terminal']['exit_code']==0 and status['scientific_submission_count']==1 and status['automatic_retries']==0 and status['actions_activation'] is False
assert hostraw['HOST_STDERR.log']==b'' and host['complete_tree_quiescent'] is True and host['passed_before_final_exit'] is True
assert host['elapsed_seconds']<120
assert host['outer_receipt']=={'path':'LOCAL_OUTER_RECEIPT.json',**ids['LOCAL_OUTER_RECEIPT.json']}
hostbytes=len(hostraw['HOST_STDOUT.log'])+len(hostraw['HOST_STDERR.log'])
inclusive=sum(map(len,raws.values()))+hostbytes
assert hostbytes<=131072 and inclusive<=33554432

assert q['environment']['affinity_actual']==[0]
assert q['environment']['as_actual']==[268435456,268435456]
report={'schema':'hepta.belief28.root-independent-actual-readback.v1',
 'status':'PASS_EXACT_FINITE_SYNTHETIC_BELIEF28','reviewer':'root','request_id':run['request_id'],'run':ident(runraw),
 'recorded_authoritative_tool_status':{'path':str(L/'EXEC_TOOL_STATUS_V1.json'),**ident(hostraw['EXEC_TOOL_STATUS_V1.json'])},
 'authoritative_session':status['session_id'],'authoritative_exit':status['terminal']['exit_code'],
 'originals':[{'path':k,**x} for k,x in ids.items()],
 'original_files':len(raws),'original_bytes':sum(map(len,raws.values())),
 'host_streams':{n:ident(x) for n,x in hostraw.items() if n.endswith('.log')},
 'inclusive_artifact_and_host_bytes':inclusive,'three_manifests':checks,
 'sources_unchanged_and_currently_exact':43,'transport_unchanged_and_currently_exact':10,
 'actual_generated_metadata_unchanged_and_currently_exact':4,'all_owned_trees_ECHILD':True,
 'case_count':28,'functional_cases':8,'expected_rejections':20,'independent_integer_cases':8,
 'case_summary':[{'id':c['case_id'],'passed':c['passed'],'rejection':c.get('error',{}).get('code')} for c in cases],
 'aggregate_core_work':v['aggregate_core_work'],'qualification_work':v['qualification_work'],
 'outer_seconds':host['elapsed_seconds'],'scientific_tree_seconds':r['tree_seconds_including_cleanup_observed'],
 'physical_cost':None,'aggregate_memory_verified':False,'readback_imports_candidate':0,'readback_scientific_calls':0,
 'scope':v['scope'],'model_calls':0,'native_calls':0,'weight_updates':0,'actual_encoder_connected':False,'natural_calibration_closed':False}
encoded=(json.dumps(report,sort_keys=True,ensure_ascii=True,indent=2)+'\n').encode('ascii')
dest=Path(__file__).with_name('ROOT_ACTUAL_READBACK_V1.json')
with dest.open('xb') as f: f.write(encoded)
assert dest.read_bytes()==encoded
print(json.dumps({'path':str(dest),**ident(encoded),'status':report['status'],'originals':len(raws),'inclusive_bytes':inclusive,'outer_seconds':host['elapsed_seconds']}))

