"""Bind the published B recovery to its actual source-only preparation."""
from pathlib import Path
import base64,hashlib,json
B=Path(__file__).resolve().parent
OUT=B/'root_modal4_B_actual_v2r2'
SOURCE=B/'ndu_four_modal_actuator_v2r2_recovery'
REMOTE='/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r2'
COMMIT='5a30d1b9b61ca0d2880a59d57be1ffe96413d6df'
TREE='6b3c96e60eb0f1e9ca2399135f233c7e71a14564'
def load(p):return json.loads(Path(p).read_bytes())
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('xb') as f:f.write(b)
 assert p.read_bytes()==b
 return pin(b)
def main():
 OUT.mkdir(exist_ok=False)
 s=load(B/'root_stage469/PUBLICATION_STATE.json')
 assert s['verified'] and s['branch_updated'] and s['tree_verified'] and s['commit_verified']
 assert (s['commit'],s['tree'])==(COMMIT,TREE)
 for name in ('ROOT_REVIEW.json','SOURCE_PREPARATION_REVIEW.json'):
  assert load(B/'root_stage469_reviews'/name)['passed']
 assert load(B/'root_modal4_R_actual_v2r1/ROOT_A_R_CLOSED_REVIEW.json')['passed']
 mf=load(SOURCE/'source/SOURCE_MANIFEST.json');ef=load(SOURCE/'execution/EXECUTOR_MANIFEST.json')
 pref='experiments/multimodal_output_portfolio/four_modal_training_20261227/recovery_source_v2r2/'
 files=0
 for folder,name,data in [('source','SOURCE_MANIFEST.json',mf),('execution','EXECUTOR_MANIFEST.json',ef)]:
  entries={**data['files'],name:pin((SOURCE/folder/name).read_bytes())}
  for n,v in entries.items():
   raw=(SOURCE/folder/n).read_bytes();assert pin(raw)==v
   published=s['files'][pref+folder+'/'+n]
   assert {k:published[k] for k in ('bytes','sha256')}==v
   files+=1
 input_raw=(SOURCE/'templates/ROOT_RECOVERY_INPUT_BINDING.proposed.json').read_bytes()
 binding=json.loads(input_raw)
 assert binding['schema']=='ndu.modal4.stage-b-recovery-input.v2r2'
 assert binding['source_manifest_sha256']=='128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0'
 assert binding['executor_manifest_sha256']=='fa9ac57a842b0edb9f2dc4c826aca580a6772da2d23effe48da2432312f1739b'
 assert binding['no_new_operator_target_transfer'] is True
 contract=load(SOURCE/'source/bindings/RECOVERY_CONTRACT.json')
 assert binding['prior_input_binding']==contract['prior_input_binding']
 assert binding['prior_failed_B']['failed_B_job_id']=='1a2b70297f3-d253-3ccb1'
 uploads=[]
 def control(name,raw):
  v=write(OUT/name,raw);uploads.append({'name':name,'path':REMOTE+'/'+name,**v,'data_base64':base64.b64encode(raw).decode()});return v
 ip=control('ROOT_RECOVERY_INPUT_BINDING.json',input_raw)
 pub=load(SOURCE/'templates/ROOT_PUBLICATION_B_RECOVERY.template.json')
 assert not pub['source_full_readback_passed'] and not pub['explicit_recovery_after_source_review']
 pub.update(commit=COMMIT,tree=TREE,source_full_readback_passed=True,explicit_recovery_after_source_review=True)
 assert pub['previous_B_preserved_as_FAILED'] is True and pub['automatic_followup'] is False
 pp=control('ROOT_PUBLICATION_B_RECOVERY.json',canonical(pub))
 request=load(SOURCE/'templates/PENDING_NORMAL_REQUEST_B_RECOVERY.json')
 replace={'PENDING_ROOT_PUBLICATION':COMMIT,'PENDING_ACTUAL_PUBLICATION_SHA256':pp['sha256'],'PENDING_ACTUAL_INPUT_BINDING_SHA256':ip['sha256']}
 request['args']=[replace.get(x,x) for x in request['args']]
 assert not any('PENDING' in x for x in request['args'])
 assert request['cwd']==REMOTE and request['idempotency_key']=='ndu-modal4-stage-b-recovery-first-29c21622-20261226-v2r2'
 assert request['memory_max_bytes']==2<<30 and request['timeout_seconds']==1470 and request['cpu_quota_percent']==100
 control('NORMAL_REQUEST.actual.json',canonical(request))
 write(OUT/'UPLOADS.private.json',canonical(uploads));write(OUT/'UPLOAD_MANIFEST.json',canonical([{k:v for k,v in x.items() if k!='data_base64'} for x in uploads]))
 report={'passed':True,'actual_publication':{'commit':COMMIT,'tree':TREE},'current_source_files_including_manifests':files,
  'actual_source_preparation_job':'1a2b71bf714-d253-3cfaf','original_A_job':'1a2b6dd61a0-d253-3c80c','actual_A_independent_readback_job':'1a2b6e2a115-d253-3c8c3',
  'original_failed_B_job':'1a2b70297f3-d253-3ccb1','old_B_independent_readback_job':'1a2b710db54-d253-3ce78',
  'original_failed_B_status':'FAILED','original_failed_B_named_attempts':8,'original_failed_B_work_seconds':79.78874542890117,
  'prior_A_work_seconds':110.95357892313041,'fixed_total_work_seconds':1200,'current_recovery_admission_also_debits_budget':True,
  'this_B_named_calls':2785,'cumulative_A_failedB_newB_named_attempts_if_success':3895,'new_operator_target_transfers':0,
  'new_A_generation_calls':0,'frozen_math_or_fees_changed':False,'automatic_retry':False,'scientific_START_issued_yet':False}
 write(OUT/'ROOT_PREPARATION_REVIEW.json',canonical(report))
 print(json.dumps({'passed':True,'controls':len(uploads),'request':request,'review':report}))
if __name__=='__main__':main()
