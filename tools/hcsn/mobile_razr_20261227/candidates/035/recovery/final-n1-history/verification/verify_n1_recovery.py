"""Pure HOST verification and typed consumption of the completed fixed N1 recovery."""
import hashlib,json,stat,subprocess
from pathlib import Path
ROOT=Path('/home/qq/hepta-razr-7981e29f-production035-r1/recovery-r1/current034-r3/verification-r1')
SCHEMA='hepta.fixed-n1-final-host-verification.v1'
BINDING_SHA='da7738736d24f45249523513aaf75532f250cdd363378b9d77625d1fbab4f8c0'
REPORT_SHA='407336fa5e35d5a35a91cb9e22029ac9da1c63aad9c77cfd972f45c63313ea13'
TASK='172b8cd90b3f45079a4ee307a19b426f'
GENERATION='07ad343b-5470-4d4c-93b7-46497d3f92bf'
REQUEST='c349f035-5ad0-411b-8cf1-7981e29f0012'
PREVIOUS_REQUEST='c349f035-5ad0-411b-8cf1-7981e29f0011'
JOURNAL_SHA='02d2368334b39a2c91bf5d8981cb57c4b832d99bc4579b9d47f6b9865cd68b5d'
PROOF_SHA='24eabb6cabe2684b2bcf0be1b16356cccf70de44261e656de11147b5b92da0be'
ROOT_SCHEMAS=('hepta.fixed-n1-never-effective-continuation.v1','hepta.fixed-n1-never-effective-continuation.v2')
def need(value,code):
 if not value:raise ValueError(code)
def meta(path):
 path=Path(path);s=path.lstat()
 need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'N1_HOST_CANONICAL_FILE')
 raw=path.read_bytes();need(len(raw)==s.st_size,'N1_HOST_FILE_CHANGED')
 return {'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def object_at(ref):
 need(meta(ref['path'])==ref,'N1_HOST_PIN_CHANGED')
 value=json.loads(Path(ref['path']).read_bytes());need(type(value) is dict,'N1_HOST_OBJECT')
 return value
def _material():
 binding_path=ROOT/'BINDING.json';need(meta(binding_path)['sha256']==BINDING_SHA,'N1_BINDING_CHANGED')
 binding=json.loads(binding_path.read_bytes())
 need(binding['schema']=='hepta.fixed-n1-final-host-binding.v1','N1_BINDING_SCHEMA')
 for ref in binding['files']:need(meta(ref['path'])==ref,'N1_INPUT_CHANGED')
 need(binding['host_report']['sha256']==REPORT_SHA,'N1_REPORT_PIN')
 report=object_at(binding['host_report']);refs=binding['phone_readbacks']
 done=object_at(refs['continuation-RESULT.json']);proof=object_at(refs['absence-proof.json'])
 return binding,report,refs,done,proof

def verify():
 binding,report,refs,done,proof=_material()
 need(report['passed'] is True and report['operation_lock_acquired'] is True
      and report['helper_dispatch_attempted'] is True and report['phone_commands']==21
      and report['installed_before']==report['installed_after'] and report['helper_result']==done,'N1_COMPLETED_OPERATION')
 need(report['installed_after']=={'apk_path':'/data/app/~~bspTLyULg2bxqwXbVW92mg==/org.trillionnium.hepta.local-GCRvNF4aK9QWvm6KpeGFyg==/base.apk',
      'apk_sha256':'d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f',
      'phone_boot':'bb5a93d4-42c9-4b5c-98fa-b56646967ade','serial':'ZY22LS7WZT','uid':10481,
      'version_code':568766034,'version_name':'0.568766034.0-hcsn-local-bg'},'N1_ORIGINAL_CONTROLLER')
 need(done['schema']==ROOT_SCHEMAS[1] and done['task_id']==TASK and done['generation']==GENERATION
      and done['request_id']==REQUEST,'N1_COMPLETED_IDENTITY')
 for name in ('passed','claim_created','checker_attempted','checker_exit_observed','checker_stdout_eof',
              'archive_rename_attempted','archive_rename_returned','reservation_retired','retired_original_inode',
              'current_generation_resources_absent','predecessor_preserved'):
  need(done.get(name) is True,'N1_COMPLETED_FLAG_'+name)
 for name in ('original_business_result_rewritten','original_cleanup_known','business_goal_satisfied',
              'request_bytes_attempted','request_replayed','selected_target_history_absence_claimed',
              'historical_cleanup_rewritten','automatic_resume','grants_action_authority','prior_claim_reused',
              'original_business_deadline_renewed','checker_stdout_overflow','checker_stdout_read_failed'):
  need(done.get(name) is False,'N1_FORBIDDEN_FLAG_'+name)
 for name in ('physical_ui_inputs','task_removals','display_mutations','model_calls'):
  need(type(done.get(name)) is int and done[name]==0,'N1_FORBIDDEN_EFFECT')
 need(type(done['checker_exit_code']) is int and done['checker_exit_code']==0,'N1_POSITIVE_CHECKER_EXIT')
 need(report['phone_files'][0]['name']=='active-journal' and report['phone_files'][0]['present'] is False,
      'N1_ACTIVE_JOURNAL_NOT_RETIRED')
 pins={'retired-journal.json':JOURNAL_SHA,'original-business-RESULT.json':'e51e01db93af5a02fff20dca608aeffb0e69ff62219630a9e70be37106c9c550',
       'HCSN-RUNTIME-CONFIG.json':'9259afae6285dd48392b09524b4429f3282e48cf664b6c1071845632c4694f36',
       'previous-continuation-RESULT.json':'58006cf150423e00c7239287117a6b3b0c868bf048d1b9ea1985374847003b0d',
       'previous-checker-output.txt':'492b685c915a3719d384bfa014f0c66e9d3405a246280f4605c81e5c4f75500c',
       'previous-never-effective-origin.json':'a37df4434653894e9ed4893226dc8553c7884b5a87481ba872cee416f0da4fff',
       'absence-proof.json':PROOF_SHA}
 for name,digest in pins.items():need(refs[name]['sha256']==digest,'N1_ORIGINAL_PIN')
 need(done['original_journal_sha256']==JOURNAL_SHA==done['retired_journal_sha256']
      and done['never_effective_origin_sha256']==refs['never-effective-origin.json']['sha256']
      and done['predecessor_request_id']==PREVIOUS_REQUEST
      and done['predecessor_result_sha256']==pins['previous-continuation-RESULT.json']
      and done['predecessor_checker_sha256']==pins['previous-checker-output.txt'],'N1_COMPLETED_BYTE_BINDINGS')
 need(object_at(refs['checker-output.txt'])==proof,'N1_CHECKER_PROOF_DISAGREES')
 need(done['checker_started_elapsed_ms']<=proof['finished_elapsed_ms']<=done['retirement_elapsed_ms']
      <proof['deadline_elapsed_ms']==done['checker_deadline_elapsed_ms']==done['checker_started_elapsed_ms']+12000,
      'N1_RETIREMENT_CLOCK')
 completed=subprocess.run(binding['contract_argv'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
 need(completed.returncode==0 and completed.stderr==b'','N1_ORIGINAL_CONTRACT_REPLAY_FAILED')
 replay=json.loads(completed.stdout)
 need(replay['passed'] is True and replay['task_id']==TASK and replay['generation']==GENERATION
      and replay['original_expiry_elapsed_ms']==993152736 and replay['phone_calls']==0,'N1_CONTRACT_REPLAY_DOMAIN')
 return {'schema':SCHEMA,'passed':True,'task_id':TASK,'generation':GENERATION,'request_id':REQUEST,
         'original_journal_sha256':JOURNAL_SHA,'retired_journal_sha256':JOURNAL_SHA,
         'proof_schema':proof['schema'],'proof_sha256':PROOF_SHA,'reservation_retired':True,
         'retired_original_inode':True,'current_generation_resources_absent':True,
         'original_cleanup_known':False,'business_goal_satisfied':False,
         'original_business_failure_preserved':True,'previous_recovery_failure_preserved':True,
         'original_business_deadline_renewed':False,'physical_ui_inputs':0,'model_calls':0,'phone_calls':0,
         'retirement_elapsed_ms':done['retirement_elapsed_ms'],'proof_deadline_elapsed_ms':proof['deadline_elapsed_ms'],
         'phone_readbacks':refs,'contract_replay':replay,'host_result':binding['host_report']}

def _same_ref(actual,expected,code):
 need(type(actual) is dict and actual.get('bytes')==expected['bytes']
      and actual.get('sha256')==expected['sha256'],code)
def consume(data,state,task,request_id,receipt,receipt_ref,active,identity,
            terminal,terminal_ref,resource,resource_ref,post_file,post_journal):
 """Join live read-only controller records to this exact completed root recovery."""
 qualified=verify();refs=qualified['phone_readbacks']
 need(task==TASK==state.get('general_task_id') and active is None,'N1_CURRENT_SCOPE_OR_ACTIVE_JOURNAL')
 need(request_id in (PREVIOUS_REQUEST,REQUEST) and type(receipt) is dict,'N1_ROOT_RECOVERY_REQUEST')
 previous=request_id==PREVIOUS_REQUEST
 expected=refs['previous-continuation-RESULT.json' if previous else 'continuation-RESULT.json']
 _same_ref(receipt_ref,expected,'N1_LIVE_ROOT_RECEIPT_BYTES')
 need(receipt==object_at(expected) and receipt['schema']==ROOT_SCHEMAS[0 if previous else 1]
      and receipt['request_id']==request_id,'N1_LIVE_ROOT_RECEIPT_DOMAIN')
 prefix='files/general-app-v1/'+task+'/recovery-'+request_id+'/'
 original,original_ref=post_file(data,prefix+'original-journal.json',True,196608)
 _same_ref(original_ref,refs['retired-journal.json'],'N1_LIVE_ORIGINAL_JOURNAL_BYTES')
 need(original==object_at(refs['retired-journal.json']),'N1_LIVE_ORIGINAL_JOURNAL_CONTENT')
 recovered=post_journal(original,original_ref,state,task)
 need(recovered['task_id']==TASK and recovered['generation']==GENERATION,'N1_RECOVERED_SCOPE')
 if identity is not None:
  need(all(recovered[k]==identity[k] for k in
           ('task_id','generation','target_wire','owner_sha256','scope_sha256','display_id')),
       'N1_EXISTING_SCOPE_DISAGREES')
 _same_ref(terminal_ref,refs['original-business-RESULT.json'],'N1_LIVE_FAILED_TERMINAL_BYTES')
 need(terminal==object_at(refs['original-business-RESULT.json'])
      and terminal.get('cleanup_known') is False and terminal.get('goal_verified') is False
      and terminal.get('model_reported_complete') is False,'N1_ORIGINAL_BUSINESS_FAILURE')
 need(type(resource_ref) is dict and resource_ref.get('bytes')==1990
      and resource_ref.get('sha256')=='c0fd5854d8462a52bdfa5115ed3abba2fe0b9128a24239370b346e9345405284'
      and type(resource) is dict and resource.get('cleanup_known') is False,'N1_ORIGINAL_RESOURCE_FAILURE')
 sources=[original_ref,receipt_ref]
 evidence={'schema':SCHEMA,'request_id':request_id,'task_id':TASK,'generation':GENERATION,
           'host_result_sha256':REPORT_SHA,'proof_sha256':PROOF_SHA,'root_receipt_schema':receipt['schema'],
           'original_business_failure_preserved':True,'previous_recovery_failure_preserved':True,
           'historical_cleanup_rewritten':False,'business_success_claimed':False,'grants_action_authority':False}
 if previous:
  need(receipt['passed'] is False and receipt['claim_created'] is True and receipt['checker_attempted'] is True
       and receipt['archive_rename_attempted'] is False and receipt['archive_rename_returned'] is False,
       'N1_FAILED_PREDECESSOR_CANNOT_RETIRE')
  evidence.update(role='failed_predecessor',reservation_retired=False)
  return {'completed':False,'identity':recovered,'sources':sources,'verification':evidence}
 proof,proof_ref=post_file(data,prefix+'absence-proof.json',True,8388608)
 _same_ref(proof_ref,refs['absence-proof.json'],'N1_LIVE_COMPLETED_PROOF_BYTES')
 need(proof==object_at(refs['absence-proof.json']) and proof.get('request_id')==REQUEST
      and proof.get('journal_sha256')==JOURNAL_SHA
      and proof.get('current_generation_resources_absent') is True
      and proof.get('original_cleanup_known') is False
      and proof.get('historical_cleanup_rewritten') is False,'N1_LIVE_COMPLETED_PROOF_DOMAIN')
 sources.append(proof_ref)
 evidence.update(role='completed_root_recovery',reservation_retired=True,
                 retired_original_inode=True,retirement_elapsed_ms=qualified['retirement_elapsed_ms'],
                 proof_deadline_elapsed_ms=qualified['proof_deadline_elapsed_ms'])
 return {'completed':True,'identity':recovered,'sources':sources,'verification':evidence}

if __name__=='__main__':
 print(json.dumps(verify(),ensure_ascii=False,sort_keys=True))
