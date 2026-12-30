import hashlib,json,pathlib,shutil,sys
BASE=pathlib.Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
BUILD=BASE/'execution/durable_state_transport_v1';OUT=BASE/'execution/durable_state_colab_actual_v1'
def ident(path):
 b=path.read_bytes();return {'path':str(path),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def load(path):return json.loads(path.read_bytes())
latest=load(BUILD/'routing/collect_reconcile_v3/stdout.json')['result']
assert latest['request_id']=='ndu-ca8ebade3ce1-durable-20261229-v1'
q=load(OUT/'public_review/results/QUALIFICATION.json');run=load(OUT/'public_review/RUN_RECEIPT.json')
assert q['passed'] and run['execution_passed'] and q['case_count']==17
phases={}
for name in ['plan_sunfo_v1','execute_sunfo_v1','collect_sunfo_v1','collect_reconcile_v2','owned_manager_release_v1','collect_reconcile_v3']:
 src=BUILD/'routing'/name;target=OUT/'routing'/name;target.mkdir(parents=True,exist_ok=True)
 rows={}
 for f in sorted(src.iterdir()):
  if not f.is_file() or f.suffix not in {'.json','.log','.py'}:continue
  data=f.read_bytes();out=target/f.name
  if out.exists():assert out.read_bytes()==data
  else:out.write_bytes(data)
  rows[f.name]=ident(out)
 phases[name]={'receipt':load(src/'RECEIPT.json'),'retained_files':rows}
released=latest['state']=='COLLECTED' and latest.get('receipts',{}).get('release',{}).get('phase')=='released'
assert not released and latest['state']=='RELEASE_PENDING'
receipt={'schema':'hepta.durable-state.colab-execution-final.v1','request_id':latest['request_id'],'account':'sunfo','provider':'colab','adapter_job_id':latest['adapter_job_id'],'scientific_passed':True,'artifact_review_passed':True,'source_files_exact':9,'case_count':17,'scientific_executions':1,'scientific_seconds':run['scientific_seconds'],'transport_elapsed_before_archiving_seconds':run['elapsed_before_archiving_seconds'],'resource_released_confirmed':released,'complete_lifecycle':released,'final_router_state':latest['state'],'final_release_blocker':latest.get('release_blocker'),'final_observed_at':latest['updated_at'],'scope_note':'FIXED_RUNTIME_NOT_FOUND is a provider refusal, not independent proof of runtime removal. Original release uncertainty is retained; no state/config/auth override or further compute submitted.','release_history':['BOOTSTRAP_OPERATION_FAILED','COLAB_RELEASE_UNCONFIRMED','FIXED_RUNTIME_NOT_FOUND'],'source_bundle_sha256':run['source_bundle_sha256'],'source_freeze_sha256':run['source_freeze_sha256'],'runtime_submit_attempts':latest['receipts']['allocate']['runtime_submit_attempts'],'kernel_submit_attempts':latest['receipts']['bind']['kernel_submit_attempts'],'scientific_submit_attempts':latest['receipts']['run']['submit_attempts'],'private_fixtures_remain_private':True,'actual_neural_model_calls':0,'actual_power_failure_tested':False,'physical_external_delivery_tested':False,'phases':phases,'scientific_originals':{name:ident(OUT/'public_review'/name) for name in ['RUN_RECEIPT.json','results/QUALIFICATION.json','results/CASES.partial.jsonl']},'artifact_review':ident(OUT/'ARTIFACT_REVIEW.json')}
path=OUT/'FINAL_EXECUTION_RECEIPT.json'
with path.open('x') as f:f.write(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
(OUT/'FINAL_RECEIPT_BUILDER.py').write_text(sys.orig_argv[sys.orig_argv.index('-c')+1])
print(json.dumps({'receipt':ident(path),'scientific_passed':True,'case_count':17,'lifecycle_complete':released,'state':latest['state'],'blocker':latest.get('release_blocker')}))
