import hashlib,json,pathlib,sys,zipfile
data=json.load(sys.stdin)
C=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
A=C/'execution/implicit_autograd_qualification_actual_rog_v3';B=C/'execution/implicit_autograd_qualification_bundle_v3';R=A/'public_review'
status=data['status'];assert status['job_id']=='1a2c3e50df1-49c7-1a9ca' and status['state']=='succeeded' and status['exit_code']==0
assert not status['timed_out'] and status['output_complete'] and status['output_durable']
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def fid(p):return dict(path=str(p),**ident(p.read_bytes()))
def save(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
def js(p,x):save(p,(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
archive=A/'implicit_ndu_public_results.zip';assert fid(archive)['sha256']=='5c1972d607bb77c8467d9c309036d51d7ce8fbd9451d31f0902e809b15f2c3df'
bundle=json.loads((A/'bundle_receipt.json').read_text());assert bundle['passed'] and bundle['complete_tree_quiescent']
assert not bundle['aggregate_memory_cap_claim'] and bundle['private_inputs']==0
frozen=json.loads((B/'SOURCE_FREEZE.json').read_text());runfreeze=json.loads((B/'RUN_FREEZE_V3.json').read_text())
assert fid(B/'SOURCE_FREEZE.json')['sha256']=='ad953fe7c2f8a8773b92facc01cb87a95c4518b796239eba97a853750416e08c'
assert fid(B/'RUN_FREEZE_V3.json')['sha256']=='a7b5b8037da2d3f22cff9c3010b0c7f5f38b80b8b50a68d7012c3dc49009be3c'
assert not R.exists();R.mkdir(mode=0o700)
members={}
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 infos=z.infolist();assert len(infos)==len({x.filename for x in infos}) and sum(x.file_size for x in infos)<=64*1024*1024
 assert set(z.namelist())==set(bundle['files'])
 for row in infos:
  name=row.filename;rel=pathlib.PurePosixPath(name)
  assert not rel.is_absolute() and '..' not in rel.parts and row.file_size<=4*1024*1024
  raw=z.read(name);pin=bundle['files'][name];assert ident(raw)=={k:pin[k] for k in ['bytes','sha256']}
  original=pathlib.Path(pin['path']);assert original.is_relative_to(A) and raw==original.read_bytes()
  save(R/name,raw);members[name]=dict(original_path=str(original),**ident(raw))
for name,pin in frozen['packet_source_files'].items():
 assert ident((R/'sources'/name).read_bytes())=={k:pin[k] for k in ['bytes','sha256']}
assert len(frozen['packet_source_files'])==13
q=json.loads((R/'results/QUALIFICATION.json').read_text());rr=json.loads((R/'RUN_RECEIPT.json').read_text());sup=json.loads((R/'SUPERVISOR_RECEIPT.json').read_text());res=json.loads((R/'RESOURCES.json').read_text())
assert q['passed'] and q['schema']=='hepta.ndu-implicit-autograd-qualification.v3'
assert all(q.get(k)==v for k,v in runfreeze['expected_counts'].items())
assert rr['passed'] and rr['whole_tree_quiescent_before_artifact_io'] and rr['sources_unchanged'] and rr['source_before']==rr['source_after']
assert sup['complete_tree_quiescent'] and sup['passed']
assert len(res['affinity'])==1 and res['per_process_rlimit_as']==[17179869184,17179869184]
op=A/'operator_records_v1';op.mkdir(mode=0o700)
for name,value in [('H_START.json',data['start']),('H_STATUS.json',status),('H_READ.json',data['read'])]:js(op/name,value)
save(op/'stdout.log',data['read']['stdout']['text'].encode());save(op/'stderr.log',data['read']['stderr']['text'].encode())
receipt=dict(schema='hepta.implicit-autograd-rog-run.v3',job_id=status['job_id'],idempotency_key=data['start']['job']['idempotency_key'],authoritative_state=status['state'],authoritative_exit_code=status['exit_code'],timed_out=status['timed_out'],output_complete=status['output_complete'],output_durable=status['output_durable'],original_job_invocation=fid(B/'ROG_INVOCATION_V3.json'),source=fid(B/'source.py'),run_freeze=fid(B/'RUN_FREEZE_V3.json'),actual_resources=res,requested_rog_resources=dict(cpu_quota_percent=100,memory_max_bytes=2147483648,timeout_seconds=600),aggregate_enforcement_observed=False,resource_scope='Per-process AS16GiB and actual one-CPU affinity verified; requested H memory limit is separate and not promoted to an observed aggregate bound.',science_attempts=1,scientific_reruns=0,qualification=fid(R/'results/QUALIFICATION.json'),supervisor_receipt=fid(R/'SUPERVISOR_RECEIPT.json'),supervisor_elapsed_seconds=sup.get('elapsed_seconds'),reported_driver_timer_seconds=bundle['whole_transport_seconds'],timer_scope='Driver timer begins after source preparation and covers supervision through public ZIP construction; authoritative host wall duration is not exposed.',host_wall_seconds=None,archive=fid(archive),passed=True)
js(R/'ROG_RUN_RECEIPT.json',receipt)
review=dict(schema='hepta.implicit-autograd-artifact-review.v3',all_passed=True,original_public_zip=fid(archive),public_member_count=len(members),public_members=members,packet_source_count=13,scientific_source_count=6,qualification=fid(R/'results/QUALIFICATION.json'),run_receipt=fid(R/'RUN_RECEIPT.json'),rog_run_receipt=fid(R/'ROG_RUN_RECEIPT.json'),counts={k:q.get(k) for k in runfreeze['expected_counts']},actual_resources=res,complete_tree_quiescent=True,source_hashes_unchanged=True,private_payloads=False,new_scientific_execution=False)
js(R/'ARTIFACT_REVIEW.json',review)
save(A/'REVIEW_ARTIFACTS_V3.py',data['collector_source'].encode())
summary=dict(all_passed=True,job_id=status['job_id'],authoritative_exit_code=0,public_review=str(R),public_zip=fid(archive),qualification=fid(R/'results/QUALIFICATION.json'),run_receipt=fid(R/'RUN_RECEIPT.json'),rog_run_receipt=fid(R/'ROG_RUN_RECEIPT.json'),artifact_review=fid(R/'ARTIFACT_REVIEW.json'),public_member_count=len(members),qualification_keys=list(q),counts=review['counts'],supervisor_elapsed_seconds=sup.get('elapsed_seconds'),driver_timer_seconds=bundle['whole_transport_seconds'],actual_resources=res,scientific_execution_count=1)
js(A/'ACTUAL_SUMMARY_V3.json',summary);print(json.dumps(summary,ensure_ascii=False))
