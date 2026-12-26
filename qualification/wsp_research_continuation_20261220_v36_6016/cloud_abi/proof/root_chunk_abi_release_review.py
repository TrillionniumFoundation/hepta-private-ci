"""Source and saved byte verification only; no target imports or remote writes."""
from pathlib import Path
import ast,base64,hashlib,io,json,time,zipfile
R=Path('/workspace/scratch/601614ff46a5/research_resume21/colab_control')
P=R/'private_chunk_stage_abi_control_release_preparation_v1'
t=time.process_time()
def sha(b):return hashlib.sha256(b).hexdigest()
def read(n):return json.loads((P/n).read_bytes())
raw=(P/'FINAL_READY.json').read_bytes()
assert sha(raw)=='9e015b38b702e7caa85421545babb79e3f6008ff8c6245f5758c3b6e5b816118'
r=json.loads(raw)
total=0
for row in r['files']:
 b=(P/row['name']).read_bytes();assert len(b)==row['bytes'] and sha(b)==row['sha256'];total+=len(b)
deps=read('SOURCE_DEPENDENCY_PINS.json')
for row in deps:
 b=Path(row['path']).read_bytes();assert len(b)==row['bytes'] and sha(b)==row['sha256']
assert len(r['files'])==36 and len(deps)==24 and total==314229
def fun(p,n):
 a=[ast.dump(x,include_attributes=False) for x in ast.walk(ast.parse(p.read_text())) if isinstance(x,ast.FunctionDef) and x.name==n]
 assert a;return a
for n in read('INSTALLER_SOURCE_DRAFT_REVIEW.json')['unchanged_original_helper_functions_AST']:
 assert fun(P/'install_control_once.py',n)==fun(R/'install_preparation/install_shared.py',n)
for n in read('STAGER_STATIC_EQUIVALENCE.json')['original_helper_AST_unchanged']:
 assert fun(P/'stage_source_once.py',n)==fun(R/'private_archive_chunk_release_continuation_preparation_v2/stage_source_once.py',n)
base=read('BASE_RELEASE_MAP.json');new=read('CANDIDATE_RELEASE_MAP.json')
assert {k:v for k,v in base.items() if k!='control'}=={k:v for k,v in new.items() if k!='control'}
assert base['job_registry']==new['job_registry'] and len(base['job_registry']['releases'])==10
assert {k for k in base['control'] if base['control'][k]!=new['control'][k]}=={'directory','label','files','sha256'}
assert {k for k,v in base['control']['files'].items() if new['control']['files'][k]!=v}=={'stage_registered_runner.py'}
qualified=json.loads((R/'private_chunk_stage_abi_compat_preparation_v2/READY.json').read_bytes())
src={x['name'][7:]:x['sha256'] for x in qualified['files'] if x['name'].startswith('source/')}
assert src==new['control']['files'] and len(src)==17
upload=read('SOURCE_PACKET_UPLOAD_REQUEST_FROZEN.json')
assert upload['expected_version']=='absent' and upload['host']=='rog'
b=base64.b64decode(upload['data_base64'],validate=True)
assert len(b)==31553 and sha(b)=='119b921935a81e614b71dc8d1252d2e793c0ad0698e892b31772cb0252619c5b'
manifest=read('SOURCE_PACKET_MANIFEST.json')
with zipfile.ZipFile(io.BytesIO(b)) as z:
 assert len(z.namelist())==len(set(z.namelist()))==16 and set(z.namelist())==set(manifest)
 for n,v in manifest.items():
  body=z.read(n);assert len(body)==v['bytes'] and sha(body)==v['sha256']
 assert sum(len(z.read(n)) for n in z.namelist())==110758
 assert z.read('payload/stage_registered_runner.py')==(R/'private_chunk_stage_abi_compat_preparation_v2/source/stage_registered_runner.py').read_bytes()
stage=read('SOURCE_STAGING_REQUEST_FROZEN.json')
assert stage['stdin'].encode()==(P/'stage_source_once.py').read_bytes()
assert stage['host']=='rog' and stage['timeout_seconds']==45 and stage['args']==['-I','-S','-B','-u','-']
create=read('CREATE_ONLY_CONTROL_RELEASE_REQUEST_FROZEN.json')
assert create['host']=='rog' and create['timeout_seconds']==75 and create['args'][-1]=='prepare'
q=read('QUALIFICATION_ACCEPTANCE.json');assert q['status']=='FIVE_NEW_OFFLINE_CASES_QUALIFIED' and set(q['case_statuses'].values())=={'passed'} and len(q['case_statuses'])==5
cas=read('NATIVE_PUBLICATION_REQUEST_FOR_REVIEW.json')
assert base64.b64decode(cas['data_base64'],validate=True)==(P/'CANDIDATE_RELEASE_MAP.json').read_bytes()
assert cas['expected_version'] not in ('','absent') and cas['host']=='rog'
out={'schema':'hepta.root.chunk-abi-control-source-admission.v1','ready_sha256':sha(raw),'local_files':36,'local_bytes':total,'dependency_files':24,'source_packet_bytes':31553,'source_packet_members':16,'source_packet_uncompressed_bytes':110758,'exact_original_helpers_verified':[12,8],'actual_five_case_qualification_bound':True,'all_17_source_SHA_equal_qualified':True,'unchanged_job_descriptors':10,'only_control_changed':True,'admitted_normal_steps':r['normal_request_order'],'CAS_admitted_now':False,'CAS_remaining_condition':'actual PREPARED_RESULT, all17 live source readback, fresh native registry metadata and separate review','unknown_execute_replay_allowed':False,'scientific_calls':0,'cpu_seconds':time.process_time()-t}
(R/'ROOT_CHUNK_ABI_CONTROL_PREPARE_ADMISSION.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out))
