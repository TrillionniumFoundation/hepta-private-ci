"""G1-only read-only recovery observer; never dispatches input or a helper stop."""
import ast,copy,fcntl,hashlib,json,os,re,stat,sys,time,types,traceback,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DRIVER=Path('/home/qq/hepta-razr-d1b5e200-controller030-r1/runtime/controller/ordinary_task_driver030_functional.py')
DRIVER_SHA='f0908b2c87b9ddabfbea2fe6d8770fb5c77d26dfa84dfad0ae987ae25e65c845'
JAR=Path('/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/build-r1/hepta-030-classes.jar')
JAR_SHA='6e454673249d4dbf7fb0550e3b848a18b614c722b9846ce7fc913cbc68737dc4'
SESSION=DRIVER.parent/'sessions/flight030-cohort031-g1'
ORIGINAL=SESSION/'entry-1798847488184231939-tap'
STATE_SHA='dc60ccad0cf3471c88d650f2cae1f704d805e6cc0a2860d1e3ce74281c315128'
MAPPING_SHA='7e37566dd55af605413fcd650892c200b2a221101f2743ed5100239283de910b'
APK='ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'
TASK='e6c4b1453d944271846013245f11b551'
RECOVERY='6549dffa-3a05-467d-ae7f-ef88635e052d'
GEN='f7963329-69c8-4abb-92c5-6c108867cfe6'
SCHEMA='hepta.g1.cleanup030.readonly-observer.v1'
def need(v,s):
 if not v:raise RuntimeError('G1_CLEANUP030_'+s)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def raw(path,expected=None,limit=16777216):
 path=Path(path);a=path.lstat()
 need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<a.st_size<=limit,'REGULAR_ORIGINAL')
 value=path.read_bytes();z=path.lstat()
 need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns) and len(value)==a.st_size,'UNCHANGED_ORIGINAL')
 if expected is not None:need(sha(value)==expected,'EXACT_PIN')
 return value
def check_state(s):
 need(type(s.get('version_code'))is int and s['version_code']==568766030 and s.get('version_name')=='0.568766030.0-hcsn-local-bg' and s.get('apk_sha256')==APK,'EXACT_030')
 need(s.get('controller_product_binding_sha256')=='4820b4892ecc8cce569f50ac4a9571b6af85ac65cbc2083c6f160ee7c00fcc62' and s.get('controller_protocol')=='hepta.ordinary-owned-ui.edit1gpu-030-functional.cohort1.v1','PRODUCT_DOMAIN')
 need(s.get('session_id')=='4b36144c64d446a58f7cee3cadc7d340' and s.get('generation')==GEN and s.get('general_task_id')==TASK and s.get('general_recovery_ids')==[RECOVERY],'G1_ONLY')
 need(type(s.get('display_id'))is int and s['display_id']==1054 and s.get('target_package')=='ctrip.android.view' and type(s.get('target_user'))is int and s['target_user']==10,'ORIGINAL_SCOPE')
 need(s.get('start_attempted')is True and s.get('released')is False and s.get('physical_change_latched')is False,'UNRELEASED_UNTAINTED_SCOPE')
 need(s.get('last_input',{}).get('target',{}).get('text')=='清理上一次通用任务' and s.get('last_input',{}).get('dispatch_outcome')=='INPUT_COMMAND_RETURNED_ZERO','ALREADY_DISPATCHED_CLEANUP')
 need(s.get('general_recovery_host_quiet',{}).get('completed')is True and s.get('general_recovery_host_quiet',{}).get('dispatch_sha256')=='927b5451903258dd5375ecbddb9bcb0967ead57a957558354b01f3153e965491','ORIGINAL_QUIET_COMPLETED')
def load(patch=True):
 original=raw(DRIVER,DRIVER_SHA);raw(JAR,JAR_SHA)
 with zipfile.ZipFile(JAR)as z:
  pins={'org/trillionnium/hepta/background/GeneralAppPreparationEnvelopeBudget.class':'4ec1cdde0e94f546093c7b903dd1b79346de02f8e54e3aa74ebd75ea2fae3a39','org/trillionnium/hepta/local/GeneralAppPermissionPreparation.class':'4087cea99dafdf9eae737d7992f8c4cb992ad9b534242cfd0d9698cb963039cb'}
  for name,value in pins.items():need(sha(z.read(name))==value,'ACTUAL_030_BYTECODE')
 m=types.ModuleType('g1_cleanup030_original');m.__file__=str(DRIVER);exec(compile(original,str(DRIVER),'exec'),m.__dict__)
 if patch:
  lines=original.decode().splitlines(keepends=True);nodes=[n for n in ast.parse(original).body if isinstance(n,ast.FunctionDef)and n.name=='_exact_product_runtime_preparation_maximum']
  need(len(nodes)==1,'ONE_ENVELOPE_FUNCTION');n=nodes[0];text=''.join(lines[n.lineno-1:n.end_lineno])
  for old,new,count in [('568766026','568766030',2),('82811c45ad2f9732e2619a6bfe07234b55e53fa9d8bed85ddd1ee31f3e68f6ee',APK,1)]:
   need(text.count(old)==count,'EXACT_PRODUCT_LITERALS');text=text.replace(old,new)
  exec(compile(text,str(ROOT/'qualified030-envelope'),'exec'),m.__dict__)
 return m
def fixture():
 s=json.loads(raw(ORIGINAL/'STATE-AFTER.json',STATE_SHA));check_state(s)
 d=json.loads(raw(ROOT/'ORIGINAL-RECORD-MAPPING.json',MAPPING_SHA))
 for relative,v in d['files'].items():
  p=Path(v['source']['path']);r=raw(p,v['source']['sha256'])
  need(p.parent==ORIGINAL and json.loads(r)==v['value'] and len(r)==v['bytes'] and sha(r)==v['sha256'],'ORIGINAL_RECORD_MAPPING')
 return s,d
def offline(m):
 s,d=fixture();v=m.general_reconcile({'general':d},copy.deepcopy(s),validate_runtime=False)
 need(v.get('phase')=='recovered' and v.get('active')is False and v.get('cleanup_known')is True and v.get('goal_verified')is False and v.get('error')=='后台响应提前结束','ORIGINAL_RECOVERY_ONLY')
 return {'schema':SCHEMA+'.offline','passed':True,'historical_only':True,'phone_operations':0,'current_phone_absence_verified':False,'original_status':v,'business_success':False,'input_or_cleanup_authority':False}
def absent(s,census,processes):
 need(s['generation']==GEN and s['task']['generation']==GEN and s['task']['display_id']==1054 and s['task']['task_id']==1338,'BOUND_OUTER_GENERATION')
 return {'display_absent':1054 not in census['power']['displays'],
  'task_and_recents_absent':not any(r.get('task_id')==1338 for k in ('live_tasks','internal','visible','hidden') for r in census['tasks'][k].values()),
  'helper_process_absent':not re.search(r'(?m)^\s*'+str(s['pid'])+r'\s',processes.decode()) and s['remote'] not in processes.decode()}
def observe_absence(m,phone,s,out):
 deadline=time.monotonic()+8;samples=[]
 try:
  for wave in (1,2):
   need(time.monotonic()<deadline,'ORIGINAL_EIGHT_SECOND_WINDOW')
   current,processes=m.release_absence_census(phone,out,'same-g1-outer-'+str(wave),deadline)
   record=absent(s,current,processes)
   need(time.monotonic()<deadline and all(record.values()),'ORIGINAL_OUTER_NOT_ABSENT')
   samples.append(dict(record,wave=wave,observed_host_monotonic=time.monotonic()))
   if wave==1:
    remaining=deadline-time.monotonic();need(remaining>0,'ORIGINAL_EIGHT_SECOND_WINDOW');time.sleep(min(.2,remaining))
 finally:
  m.put(out/'OUTER-ABSENCE.json',m.encoded({'schema':SCHEMA+'.outer-absence','generation':GEN,'display_id':1054,'task':s['task'],'phone_boot':s['phone_boot'],'samples':samples,'current_absence_verified':len(samples)==2,'deadline_host_monotonic':deadline,'deadline_extended':False,'stop_requests_dispatched':0,'inner_cleanup_proof':False}))
 return samples
def observe_release(m,expected):
 need(re.fullmatch('[0-9a-f]{64}',str(expected))is not None,'REVIEWED_STATE_SHA')
 original=raw(SESSION/'STATE.json',expected);check_state(json.loads(original))
 m.htp316_require_build();m.load_protocol()
 out=ROOT/('observation-'+str(time.time_ns()));out.mkdir(mode=0o700)
 # Once-only HOST intent; a partial/unknown observation is never auto-resumed.
 m.put(out/'STATE-REVIEWED.json',original)
 fd_once=os.open(ROOT/'OBSERVATION-ATTEMPT.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd_once,'wb')as f:
  f.write(m.encoded({'schema':SCHEMA+'.once','session':str(SESSION),'state_sha256':expected,'source':m.reference(Path(__file__).resolve()),'output':str(out),'device_input':False,'automatic_retry':False}));f.flush();os.fsync(f.fileno())
 dfd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(dfd)
 finally:os.close(dfd)
 result={'schema':SCHEMA+'.current-result','passed':False,'device_mutations':0,'UI_inputs':0,'stop_requests_dispatched':0,'business_success':False,'old_failure_rewritten':False,'automatic_retry':False}
 fd=None;locked=False;s=None
 try:
  a=m.LOCK.lstat();m.need(stat.S_ISREG(a.st_mode)and a.st_nlink==1 and a.st_uid==a.st_gid==1000 and stat.S_IMODE(a.st_mode)==0o600,'canonical shared lock required')
  fd=os.open(m.LOCK,os.O_RDWR|os.O_NOFOLLOW);limit=m.operation_lock_deadline(types.SimpleNamespace(command='release'),SESSION,time.monotonic())
  result['operation_lock_wait']={};m.acquire_operation_lock(fd,a,limit,result['operation_lock_wait']);locked=True
  m.operation_lock_identity(fd,a);need(time.monotonic()<limit,'ORIGINAL_LOCK_DEADLINE')
  r=raw(SESSION/'STATE.json',expected);s=json.loads(r);check_state(s)
  m.htp316_require_state(s);m.ordinary_main_mode(s);m.activation_api().require_product(s);m.activation_api().bound(s,m.helper_api)
  m.require_general_start_phone_quiet_finished(s);m.require_general_recovery_phone_quiet_finished(s)
  m.put(out/'STATE-BEFORE.json',r)
  class ReadOnlyPhone(m.Phone):
   def allow(self,command):
    need(not(command and command[0]in ('input','touch','mkdir','chmod','chown','am')),'READ_ONLY_PHONE_ENTRY')
    return super().allow(command)
  phone=ReadOnlyPhone(out,fd,s);result['installed_before']=phone.installed()
  app=m.app_observation(phone,out,'fresh-inner-reconcile');m.require_idle(app)
  status=m.general_release_start_admission(app,s)
  need(status.get('phase')=='recovered' and status.get('active')is False and status.get('cleanup_known')is True and status.get('goal_verified')is False,'FRESH_INNER_RECOVERY_REQUIRED')
  result['business']=status
  result['outer_absence_samples']=observe_absence(m,phone,s,out)
  result['installed_after']=phone.installed()
  s['released']=True;s['status']='OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED'
  s['outer_release_observation_mode']='ALREADY_ABSENT_TWO_FRESH_CENSUSES_NO_STOP'
  s['cleanup030_observer_evidence']=m.reference(out/'OUTER-ABSENCE.json')
  result.update(passed=True,owned_release_verified=True,app_cleanup_proof_source='original recovery plus freshly absent active journal')
 except BaseException as e:
  result.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
 finally:
  if s is not None:
   m.put(out/'STATE-AFTER.json',m.encoded(s));result['state']=m.reference(out/'STATE-AFTER.json')
   # Original physical refusal latches and validated success are retained.
   m.persist(SESSION,s)
  if fd is not None:
   if locked:fcntl.flock(fd,fcntl.LOCK_UN)
   os.close(fd)
  m.put(out/'RESULT.json',m.encoded(result))
 print(json.dumps(result,ensure_ascii=False));return 0 if result['passed']else 1
def main():
 need(len(sys.argv)in (2,4),'CLI')
 m=load()
 if sys.argv[1:]==['check-evidence']:
  print(json.dumps(offline(m),ensure_ascii=False));return 0
 need(len(sys.argv)==4 and sys.argv[1:3]==['observe-release','--state-sha256'],'ONLY_ORIGINAL_READ_ONLY_OBSERVATION')
 offline(m)
 return observe_release(m,sys.argv[3])
if __name__=='__main__':raise SystemExit(main())
