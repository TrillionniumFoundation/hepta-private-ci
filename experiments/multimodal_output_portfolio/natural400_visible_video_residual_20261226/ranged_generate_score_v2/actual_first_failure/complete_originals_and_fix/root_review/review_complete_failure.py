"""Review complete original V2 failure archive and the narrowly proposed fix."""
from pathlib import Path
import ast,hashlib,json,zipfile,zlib
R=Path(__file__).resolve().parent;A=R.parent/'repo_audit_generation_v2_first_failure';O=A/'originals';S=R.parent/'repo_audit_range_generate_recovered_v2';checks=[]
def read(p):return json.loads(p.read_bytes())
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def check(n,v):
 checks.append({'name':n,'passed':bool(v)})
 if not v:raise AssertionError(n)
def tool(p):
 x=read(p);check('tool:'+p.name,not x.get('isError',False));return x.get('structuredContent') or json.loads('\n'.join(c['text'] for c in x['content'] if c['type']=='text'))
info=tool(R/'ROOT_ACTUAL_READBACK_2.tool-result.json');archive=A/'first_generate_score_v2.original.zip';check('root_whole_archive',ident(archive.read_bytes())=={'bytes':info['size'],'sha256':info['sha256']})
mf=read(O/'FILE_MANIFEST.json');members=mf['members'];check('outer_manifest',len(members)==176 and mf['finalization_errors']==[])
with zipfile.ZipFile(archive) as z:
 check('complete177_members',len(z.infolist())==len(set(z.namelist()))==177 and set(z.namelist())==set(members)|{'FILE_MANIFEST.json'})
 for zi in z.infolist():
  b=z.read(zi);check('zip_original:'+zi.filename,b==(O/zi.filename).read_bytes() and len(b)==zi.file_size and zlib.crc32(b)&0xffffffff==zi.CRC)
  if zi.filename in members:check('manifest:'+zi.filename,ident(b)==members[zi.filename])
after=read(O/'science/SOURCE_AFTER.json');check('all53_after_members',after['same'] is True and len(after['files'])==53)
for n,p in after['files'].items():
 b=(S/n).read_bytes();check('source_both_snapshots:'+n,ident(b)==p and b==(O/'source'/n).read_bytes()==(O/'science/source'/n).read_bytes())
for local,remote in [('INPUT_BINDING.root.json','INPUT_BINDING.original.json'),('ROOT_ACTUAL_PUBLICATION.json','ROOT_ACTUAL_PUBLICATION.original.json')]:
 b=(R/local).read_bytes();check('actual_binding:'+local,b==(O/remote).read_bytes()==(O/'science'/remote).read_bytes())
status=tool(R/'OBSERVATION_01_STATUS.tool-result.json');logs=tool(R/'OBSERVATION_01_LOGS.tool-result.json');start=read(R/'OPERATOR_START.original.json');request=read(R/'OPERATOR_REQUEST.original.json')
check('original_normal',status['job_id']==logs['job_id']==start['job']['id']=='1a2b4f9d842-d253-37154' and start['reused'] is False and start['job']['idempotency_key']==request['idempotency_key'])
check('failed_complete_normal',status['state']=='failed' and status['exit_code']==1 and status['output_complete'] and status['output_durable'] and not status['timed_out'] and not status['cancelled'])
for name,n in [('stdout',517),('stderr',0)]:
 x=logs[name];b=bytes.fromhex(x['bytes_hex']);check('normal_stream:'+name,x['offset']==0 and x['eof'] and x['size']==x['next_offset']==len(b)==n and b==x['text'].encode() and status['log_bytes'][name]=={'seen':n,'stored':n} and status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None)
reported=json.loads(bytes.fromhex(logs['stdout']['bytes_hex']))['original_archive'];check('normal_archive_reference',reported['bytes']==info['size'] and reported['sha256']==info['sha256'] and reported['members']==177)
prefix=read(O/'science/ACTUAL_PREFIX.json');process=read(O/'science/PROCESS.json');child=read(O/'science/CHILD_RECEIPT.json');outer=read(O/'PROCESS.json')
check('no_generation_or_target_open',prefix['generation'] is None and prefix['scoring'] is None and prefix['private_original_open_attempts']==0 and prefix['result_returned'] is False and prefix['generation_closed'] is False)
check('actual_failed_states',process['status']=='FAILED' and process['pending'] is None and process['finalization_errors']==[] and outer['exit_code']==1 and outer['timed_out'] is False and outer['finalization_errors']==[])
check('actual_child_failed_finalization_preserved',child['finalization_errors']==[{'message':'Phase did not finish successfully','stage':'output_finish','type':'RuntimeError'}])
oldrec=read(O/'science/admitted/0036_failed_RECEIPT.json');oldfail=read(O/'science/admitted/0032_failed_FAILURE.json');oldprocess=read(O/'science/admitted/0035_failed_PROCESS.json')
row=[{'message':'Phase did not finish successfully','stage':'phase_finalization','type':'RuntimeError'}]
check('exact_historical_original',ident((O/'science/admitted/0036_failed_RECEIPT.json').read_bytes())=={'bytes':2941,'sha256':'10d41af8278e427f7e8ae81a223c6b5fe53ba18562724b40287f1d12b3d011f7'} and oldrec['finalization_errors']==row and oldprocess['finalization_errors']==[])
check('old_failure_still_failed',oldfail['type']=='RuntimeError' and oldfail['message']=='Before-next-operation resource boundary' and oldrec['status']==oldprocess['status']=='FAILED' and oldrec['target_reads']==0 and oldrec['automatic_retry'] is False)
before=(S/'range_recovered_prior.py').read_text();fixed=(A/'source_only_fix/range_recovered_prior.after.py').read_text()
old='         and process.get("finalization_errors")==[] and receipt.get("finalization_errors")==[]'
new='         and process.get("finalization_errors")==[]\n         and receipt.get("finalization_errors")==[{"message":"Phase did not finish successfully",\n             "stage":"phase_finalization","type":"RuntimeError"}]'
check('only_exact_failure_row_changed',before.count(old)==1 and before.replace(old,new)==fixed)
ast.parse(fixed);check('proposed_source_AST',True)
review={'schema':'natural400.generation-v2.root-complete-failure-review.v1','status':'ACTUAL_FAILURE_FULLY_PRESERVED_NARROW_SOURCE_FIX_ACCEPTED','source_commit':'8fc6244e763113d21e8841114b7e8a694e8d6f90','normal_job':status['job_id'],'root_checks':len(checks),'all_root_checks_passed':True,'normal_failed1_complete_durable':True,'stdout_stderr_bytes':[517,0],'archive':ident(archive.read_bytes()),'root_all177_member_SHA_CRC_EOF_independent':True,'all53_source_bytes_in_both_original_snapshots':True,'generation_and_scoring_ledgers':None,'private_original_open_attempts':0,'old_failed_state_and_finalization_row_preserved':True,'new_child_output_finish_error_preserved':True,'narrow_fix_only_exact_receipt_row':True,'fixed_module':ident(fixed.encode()),'V2_source_changed':False,'V3_actual_run':False,'scope':'Admission compatibility defect before owner/generation store. No output-quality result or resource-timeout diagnosis.','new_model_native_codec_target_or_scientific_calls':0}
(R/'ROOT_COMPLETE_CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n');(R/'ROOT_COMPLETE_REVIEW.json').write_text(json.dumps(review,indent=2)+'\n');print(json.dumps(review))
