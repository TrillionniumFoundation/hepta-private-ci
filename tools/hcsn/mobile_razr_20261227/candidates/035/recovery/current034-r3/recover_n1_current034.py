#!/usr/bin/env python3
"""Fixed N1 continuation; root alone runs --execute-once. No business/device input."""
import argparse,base64,fcntl,hashlib,json,os,shlex,stat,subprocess,sys,time,types
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path('/home/qq/hepta-razr-7981e29f-production035-r1/recovery-r1/current034-r3')
DIAG=Path('/home/qq/hepta-razr-7981e29f-unified034-r1/n1-readonly-diagnostic-r3/diagnose_n1_readonly034.py')
DIAG_SHA='6c220d1d28807d4e1bd49a54e95c9f2107bc251f7eaa2f829dd4d5815ee8214d'
BUILD_SHA='7ce90fa84c6df0fe6dd48ff0c150100973e32d02a73b3465330e273a78f8bc56'
HELPER_SHA='840178784d486cf24af2327117d3eebe70308ad434f5b9117316e144712e2092'
DEX_SHA='afa65e24fdd37ee48106830fd066d3810080098daa406b841b085af7bc23ede5'
DEX_BYTES=189352
TASK='172b8cd90b3f45079a4ee307a19b426f'
GEN='07ad343b-5470-4d4c-93b7-46497d3f92bf'
WORKER='eaf4f0a4ba4a47a5b08dcc2bf7929cd6'
REQUEST='c349f035-5ad0-411b-8cf1-7981e29f0012'
JOURNAL_SHA='02d2368334b39a2c91bf5d8981cb57c4b832d99bc4579b9d47f6b9865cd68b5d'
ORIGINAL_RESULT_SHA='e51e01db93af5a02fff20dca608aeffb0e69ff62219630a9e70be37106c9c550'
CONFIG_SHA='9259afae6285dd48392b09524b4429f3282e48cf664b6c1071845632c4694f36'
STAGE='/data/local/tmp/hepta-7981e29f-n1-recovery035-r3'
APK='/data/app/~~bspTLyULg2bxqwXbVW92mg==/org.trillionnium.hepta.local-GCRvNF4aK9QWvm6KpeGFyg==/base.apk'
MAIN='org.trillionnium.hepta.background.N1Recovery035Continuation'
BASE='files/general-app-v1/'+TASK+'/'
ATTEMPT=BASE+'recovery-'+REQUEST+'/'
PREVIOUS_REQUEST='c349f035-5ad0-411b-8cf1-7981e29f0011'
PREVIOUS_ROOT=ROOT.parent/'current034-r2'
PREVIOUS_ATTEMPT=BASE+'recovery-'+PREVIOUS_REQUEST+'/'
PREVIOUS_HOST_SHA='4a9070febcff619ee3cdf8a5cae830be00d68870670cdae99ce396040bde2c92'
PREVIOUS_RESULT_SHA='58006cf150423e00c7239287117a6b3b0c868bf048d1b9ea1985374847003b0d'
PREVIOUS_CHECKER_SHA='492b685c915a3719d384bfa014f0c66e9d3405a246280f4605c81e5c4f75500c'
PREVIOUS_ORIGIN_SHA='a37df4434653894e9ed4893226dc8553c7884b5a87481ba872cee416f0da4fff'
READBACK=[('active-journal','files/general-app.active.v1.json',196608),
 ('retired-journal.json',ATTEMPT+'retired-journal.json',196608),
 ('continuation-RESULT.json',ATTEMPT+'RESULT.json',65536),
 ('absence-proof.json',ATTEMPT+'absence-proof.json',8388608),
 ('never-effective-origin.json',ATTEMPT+'never-effective-origin.json',16384),
 ('HCSN-RUNTIME-CONFIG.json',ATTEMPT+'HCSN-RUNTIME-CONFIG.json',196608),
 ('original-business-RESULT.json',BASE+'RESULT.json',4194304),
 ('checker-output.txt',ATTEMPT+'checker-output.txt',8388608),
 ('previous-continuation-RESULT.json',PREVIOUS_ATTEMPT+'RESULT.json',65536),
 ('previous-checker-output.txt',PREVIOUS_ATTEMPT+'checker-output.txt',65536),
 ('previous-never-effective-origin.json',PREVIOUS_ATTEMPT+'never-effective-origin.json',16384)]
def need(value,code):
 if not value:raise ValueError(code)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def ref(path):
 raw=path.read_bytes();return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def pinned(path,digest):
 s=path.lstat();need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'CANONICAL_INPUT')
 raw=path.read_bytes();need(len(raw)==s.st_size and sha(raw)==digest,'INPUT_PIN');return raw
def put(path,raw):
 with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
def load_diag():
 raw=pinned(DIAG,DIAG_SHA);d=types.ModuleType('frozen_n1_original_phone_guards');d.__file__=str(DIAG)
 exec(compile(raw,str(DIAG),'exec'),d.__dict__);return d
def prior_host():
 report_path=PREVIOUS_ROOT/'actual-r1/RESULT.json'
 helper_path=PREVIOUS_ROOT/'actual-r1/02-continuation-RESULT.json'
 checker_path=PREVIOUS_ROOT/'checker-diagnostic-r1/run-r1/checker-output.txt'
 prior=json.loads(pinned(report_path,PREVIOUS_HOST_SHA))
 helper=json.loads(pinned(helper_path,PREVIOUS_RESULT_SHA))
 checker=json.loads(pinned(checker_path,PREVIOUS_CHECKER_SHA))
 need(prior['passed'] is False and prior['helper_dispatch_attempted'] is True
      and prior['helper_result']==helper and helper['passed'] is False,'ACTUAL_FAILED_PREDECESSOR')
 need(helper['request_id']==PREVIOUS_REQUEST and helper['task_id']==TASK and helper['generation']==GEN
      and helper['claim_created'] is True and helper['checker_attempted'] is True
      and helper['archive_rename_attempted'] is False and helper['archive_rename_returned'] is False
      and helper['checker_exit_observed'] is True and helper['checker_exit_code']==70
      and helper['checker_stdout_eof'] is True and helper['checker_stdout_overflow'] is False
      and helper['checker_stdout_read_failed'] is False,'PREDECESSOR_COMPLETED_NO_RETIREMENT')
 need(checker['request_id']==PREVIOUS_REQUEST and checker['cleanup_known'] is False
      and checker['error']=='PHYSICAL_OMITTED_PROFILE_PROCESS_MISSING','EXACT_PREDECESSOR_REJECTION')
 for row in prior['phone_files']:
  if row['present']:need(ref(Path(row['host_copy']['path']))==row['host_copy'],'PREDECESSOR_READBACK_CHANGED')
 return {'host_result':ref(report_path),'phone_result':ref(helper_path),'checker':ref(checker_path)}
def prepare():
 need(Path(__file__).absolute()==ROOT/'recover_n1_current034.py','FIXED_SOURCE_PATH')
 build=json.loads(pinned(ROOT/'BUILD-r2.json',BUILD_SHA))
 need(build['passed'] is True and build['phone_calls']==0 and build['launch_parser_included'] is True and build['nullable_foreign_parser_included'] is True,'HOST_BUILD_PASSED')
 for row in build['inputs']+[build['program_jar']]:need(ref(Path(row['path']))==row,'BUILD_INPUT_CHANGED')
 source=ROOT/'source/org/trillionnium/hepta/background/N1Recovery035Continuation.java'
 pinned(source,HELPER_SHA);dex=pinned(ROOT/'probe.dex',DEX_SHA);need(len(dex)==DEX_BYTES,'DEX_SIZE')
 d=load_diag();b,state,prior=d.prepare()
 return d,b,state,{'build':ref(ROOT/'BUILD-r2.json'),'helper':ref(source),'dex':ref(ROOT/'probe.dex'),
  'source':ref(Path(__file__)),'prior_guard_inputs':prior,'predecessor':prior_host()},dex
def stage_script(d,dex):
 data=base64.b64encode(dex).decode();lines='\n'.join(data[n:n+76] for n in range(0,len(data),76))
 return ('set -eu\n[ "$(id -u)" = 0 ] || exit 99\n'+d.GUARD+'\n'+
 '[ ! -e '+shlex.quote(STAGE)+' ] && [ ! -L '+shlex.quote(STAGE)+' ] || exit 71\n'+
 'umask 077\nmkdir '+shlex.quote(STAGE)+'\n'+
 'base64 -d > '+shlex.quote(STAGE+'/probe.dex')+" <<'HEPTA_FIXED_N1_DEX'\n"+lines+'\nHEPTA_FIXED_N1_DEX\n'+
 'chmod 0444 '+shlex.quote(STAGE+'/probe.dex')+'\n'+
 'got="$(sha256sum '+shlex.quote(STAGE+'/probe.dex')+')"; [ "$'+'{got%% *}" = '+DEX_SHA+' ] || exit 72\n'+
 '[ "$(stat -c %s '+shlex.quote(STAGE+'/probe.dex')+')" = '+str(DEX_BYTES)+' ] || exit 73\n'+
 "printf 'HEPTA_FIXED_N1_STAGE_V1|"+DEX_SHA+'|'+str(DEX_BYTES)+"\\n'\n").encode()
def run_script(d):
 return ('set -eu\n[ "$(id -u)" = 0 ] || exit 99\n'+d.GUARD+'\nexec env '+
  shlex.quote('CLASSPATH='+STAGE+'/probe.dex:'+APK)+' /system/bin/app_process / '+MAIN+' --recover-once\n').encode()
def scoped_readback(d,raw=None):
 previous=d.READS
 try:
  d.READS=READBACK
  return d.private_script() if raw is None else d.parse_frames(raw)
 finally:d.READS=previous
def check_only():
 d,b,state,inputs,dex=prepare();argv=d.ADB+['shell','-T',d.GUARD+'exec su -c sh']
 need(not any(marker in arg for marker in (TASK,GEN,WORKER) for arg in argv),'NONCE_FREE_LAUNCHER')
 need(b'--recover-once' in run_script(d) and b'--generation' not in run_script(d),'FIXED_HELPER_ENTRY')
 return {'schema':'hepta.fixed-n1-current034-host-check.v1','passed':True,'inputs':inputs,
  'root_argv':argv,'stage_script_sha256':sha(stage_script(d,dex)),'helper_script_sha256':sha(run_script(d)),
  'readback_script_sha256':sha(scoped_readback(d)),'phone_calls':0,'phone_inputs':0,'automatic_retry':False,
  'scope':'exact expired N1 reservation, fresh current absence required; original business remains failed'}

def execute():
 checked=json.loads((ROOT/'HOST-CHECK.json').read_bytes())
 need(checked['passed'] is True and checked['inputs']['source']==ref(Path(__file__)),'CHECKED_EXACT_SOURCE')
 d,b,state,inputs,dex=prepare();need(inputs==checked['inputs'],'CHECKED_INPUTS_CHANGED')
 out=ROOT/'actual-r1';out.mkdir(exist_ok=False)
 report={'schema':'hepta.fixed-n1-current034-operator.v1','passed':False,'inputs':inputs,'commands':[],
  'operation_lock_acquired':False,'stage_attempted':False,'stage_complete':False,'helper_dispatch_attempted':False,
  'automatic_retry':False,'physical_ui_inputs':0,'components_started':0,'new_business_owner':False,
  'task_removals':0,'display_mutations':0,'model_calls':0,'business_success_claimed':False,
  'original_business_result_rewritten':False,'phone_files':[]}
 fd=None
 class Runner(d.Reader):
  def run(self,argv,label,stdin=None,kind='read',allow_failure=False):
   self.check();need(argv[:len(d.ADB)]==d.ADB and not any(t in a for t in (TASK,GEN,WORKER) for a in argv),'NONCE_FREE_FIXED_ARGV')
   self.seq+=1;prefix='%02d-%s'%(self.seq,label)
   record={'argv':argv,'label':label,'exit_code':None,'operation_kind':kind,'task_nonce_in_argv':False}
   self.report['commands'].append(record)
   if stdin is not None:
    path=self.out/(prefix+'.stdin.sh');put(path,stdin);record['stdin']=ref(path)
   try:r=subprocess.run(argv,input=stdin,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=75 if kind=='fixed-recovery-once' else 30)
   except subprocess.TimeoutExpired as e:
    for key,value in [('stdout',e.stdout or b''),('stderr',e.stderr or b'')]:
     path=self.out/(prefix+'.'+key);put(path,value);record[key]=ref(path)
    record['timed_out']=True;raise
   for key,value in [('stdout',r.stdout),('stderr',r.stderr)]:
    path=self.out/(prefix+'.'+key);put(path,value);record[key]=ref(path)
   record['exit_code']=r.returncode;self.check()
   need(len(r.stdout)<=25165824 and len(r.stderr)<=1048576,'OUTPUT_CAP')
   if not allow_failure:need(r.returncode==0,'COMMAND_FAILED_'+label)
   return r.returncode,r.stdout
 try:
  d.mutex();fd=os.open(d.LOCK,os.O_RDWR|os.O_NOFOLLOW);until=time.monotonic()+5.0
  while True:
   try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);break
   except BlockingIOError:need(time.monotonic()<until,'MUTEX_BUSY_NO_PHONE_CALLS');time.sleep(0.05)
  report['operation_lock_acquired']=True;p=Runner(b,state,fd,out,report);p.check()
  report['installed_before']=p.installed()
  for name,cmd in d.CENSUS:p.command(cmd,'before-'+name)
  root_argv=d.ADB+['shell','-T',d.GUARD+'exec su -c sh'];need(root_argv==checked['root_argv'],'CHECKED_ROOT_ARGV')
  staged=stage_script(d,dex);need(sha(staged)==checked['stage_script_sha256'],'CHECKED_STAGE')
  report['stage_attempted']=True
  _,answer=p.run(root_argv,'stage-fixed-dex',staged,kind='new-exclusive-artifact-stage')
  need(answer==('HEPTA_FIXED_N1_STAGE_V1|'+DEX_SHA+'|'+str(DEX_BYTES)+'\n').encode(),'STAGE_RECEIPT')
  report['stage_complete']=True
  command=run_script(d);need(sha(command)==checked['helper_script_sha256'],'CHECKED_HELPER')
  dispatch={'schema':'hepta.fixed-n1-dispatch-once.v1','request_id':REQUEST,'source':ref(Path(__file__)),
   'dex_sha256':DEX_SHA,'script_sha256':sha(command),'automatic_retry_permitted':False}
  put(out/'DISPATCH.json',encoded(dispatch));report['helper_dispatch_attempted']=True
  code,raw=p.run(root_argv,'fixed-n1-recovery-once',command,kind='fixed-recovery-once',allow_failure=True)
  helper=json.loads(raw);report['helper_result']=helper
  _,wire=p.run(d.ADB+['shell','-T',d.GUARD+'exec run-as '+d.PKG+' sh'],'fixed-recovery-readback',scoped_readback(d))
  parsed=scoped_readback(d,wire);data={}
  for i,row in enumerate(parsed):
   item=dict(row)
   if item['present']:
    value=item.pop('raw');dest=out/('%02d-'%i+item['name']);put(dest,value);item['host_copy']=ref(dest);data[item['name']]=value
   report['phone_files'].append(item)
  for name,cmd in d.CENSUS:p.command(cmd,'after-'+name)
  report['installed_after']=p.installed();need(report['installed_before']==report['installed_after'],'INSTALLED_CHANGED')
  need(code==0 and helper.get('passed') is True,'HELPER_NOT_PASSED')
  need(helper['task_id']==TASK and helper['generation']==GEN and helper['request_id']==REQUEST,'HELPER_IDENTITY')
  for flag in ('claim_created','checker_attempted','archive_rename_attempted','archive_rename_returned',
               'reservation_retired','retired_original_inode','current_generation_resources_absent','predecessor_preserved'):
   need(helper[flag] is True,'HELPER_REQUIRED_FLAG_'+flag)
  for flag in ('original_business_result_rewritten','original_cleanup_known','business_goal_satisfied',
               'request_bytes_attempted','request_replayed','selected_target_history_absence_claimed',
               'historical_cleanup_rewritten','automatic_resume','grants_action_authority','prior_claim_reused','original_business_deadline_renewed'):
   need(helper[flag] is False,'HELPER_FORBIDDEN_FLAG_'+flag)
  need(helper['overlay_dex_sha256']==DEX_SHA and helper['original_journal_sha256']==JOURNAL_SHA
       and helper['retired_journal_sha256']==JOURNAL_SHA,'HELPER_PINNED_ARTIFACTS')
  need(helper['predecessor_request_id']==PREVIOUS_REQUEST
       and helper['predecessor_result_sha256']==PREVIOUS_RESULT_SHA
       and helper['predecessor_checker_sha256']==PREVIOUS_CHECKER_SHA,'HELPER_PREDECESSOR_IDENTITY')
  need(sha(data['previous-continuation-RESULT.json'])==PREVIOUS_RESULT_SHA
       and sha(data['previous-checker-output.txt'])==PREVIOUS_CHECKER_SHA
       and sha(data['previous-never-effective-origin.json'])==PREVIOUS_ORIGIN_SHA,'PREDECESSOR_NOT_PRESERVED')
  need(parsed[0]['present'] is False,'ACTIVE_JOURNAL_NOT_RETIRED')
  need(sha(data['retired-journal.json'])==JOURNAL_SHA and sha(data['original-business-RESULT.json'])==ORIGINAL_RESULT_SHA
       and sha(data['HCSN-RUNTIME-CONFIG.json'])==CONFIG_SHA,'ORIGINAL_BYTES_NOT_PRESERVED')
  need(json.loads(data['continuation-RESULT.json'])==helper,'HELPER_PERSISTED_RECEIPT_CHANGED')
  proof=json.loads(data['absence-proof.json']);origin=data['never-effective-origin.json']
  need(sha(origin)==helper['never_effective_origin_sha256']==proof['never_effective_origin_sha256'],'ORIGIN_PROOF_BINDING')
  need(proof['request_id']==REQUEST and proof['journal_sha256']==JOURNAL_SHA and proof['task_id']==TASK
       and proof['generation']==GEN and proof['current_generation_resources_absent'] is True,'PERSISTED_PROOF_IDENTITY')
  need(helper['retirement_elapsed_ms']<proof['deadline_elapsed_ms']==helper['checker_deadline_elapsed_ms'],'RETIREMENT_DEADLINE')
  p.check();report['passed']=True
 except Exception as e:report['error']=type(e).__name__+': '+str(e)
 finally:
  if fd is not None:
   if report['operation_lock_acquired']:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  report['phone_commands']=len(report['commands']);put(out/'RESULT.json',encoded(report))
 return report,out/'RESULT.json'
def main():
 parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group(required=True)
 g.add_argument('--check-only',action='store_true');g.add_argument('--execute-once',action='store_true');args=parser.parse_args()
 if args.check_only:
  result=check_only();path=ROOT/'HOST-CHECK.json';raw=encoded(result)
  if path.exists():need(path.read_bytes()==raw,'HOST_CHECK_ALREADY_DIFFERENT')
  else:put(path,raw)
 else:result,path=execute()
 print(json.dumps({'passed':result['passed'],'result':ref(path),'phone_commands':result.get('phone_commands',0),
  'helper_dispatch_attempted':result.get('helper_dispatch_attempted',False),'automatic_retry':False}))
 return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
