import sys,os,json,hashlib,types,stat,fcntl,copy,time,traceback
from pathlib import Path
P=Path('/home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1/operator-r1/calculator032_emergency_candidate.py')
d=P.read_bytes();assert len(d)==53615 and hashlib.sha256(d).hexdigest()=='3639cf0b7b8cb0d32ba213f7b32d80a29540aa1813e78f4a2c2d7c6d80090e14'
assert os.geteuid()==1000 and Path('/proc/sys/kernel/random/boot_id').read_text().strip()=='3109d6b9-26d5-41de-bdd4-cc4d33db41b0'
m=types.ModuleType('fixed_r8_readonly');m.__file__=str(P);exec(compile(d,str(P),'exec'),m.__dict__)
w,o,b,state,journal,native,getter,wm,historic=m.load()
prior=m.parse(m.exact(P.parent/'SIGNAL-RESULT.json',(140773,'530b5955e17b43e099af8d4ecaac923cca4f9af2d2a0a7268d00c1926e7ee763')))
m.verify_native_command(prior,native,w);m.validate_native(prior['native'],prior['signal_nonce'],prior['emergency_deadline_ms'])
m.verify_process_evidence(prior['after_processes'],o,historic,True)
R=Path('/home/qq/hepta-razr-d1b5e200-r8-postsignal-observation-r1');R.mkdir(mode=0o700)
result={'schema':'hepta.calculator032.fresh-postsignal-readonly.v1','passed':False,'cleanup_known':False,'signals':0,'ui_inputs':0,'app_launches':0,'original_signal_result':m.ref(P.parent/'SIGNAL-RESULT.json')}
fd=None;locked=False
try:
 a=b.LOCK.lstat();assert stat.S_ISREG(a.st_mode) and (a.st_dev,a.st_ino,a.st_uid,a.st_gid,a.st_nlink,stat.S_IMODE(a.st_mode))==(66306,55364314,1000,1000,1,0o600)
 fd=os.open(b.LOCK,os.O_RDWR|os.O_NOFOLLOW);result['operation_lock_wait']={}
 b.acquire_operation_lock(fd,a,time.monotonic()+b.OPERATION_LOCK_WAIT_SECONDS,result['operation_lock_wait']);locked=True;b.operation_lock_identity(fd,a)
 phone=b.Phone(R,fd,copy.deepcopy(state));phone.original_signal_finished=True
 result['processes']=m.processes(phone,b,o,journal,R,'fresh',historic,True)
 result['absence']=m.pairs(phone,b,o,state,R,'fresh',True,prior['before']['outside'])
 data,meta=m.read_journal(phone,b,o,R,'active-current.json');m.unchanged_journal(data,meta);result['journal']=meta
 result['passed']=True
except BaseException as e:result.update(error=type(e).__name__+': '+str(e),traceback=traceback.format_exc())
finally:
 if fd is not None:
  if locked:fcntl.flock(fd,fcntl.LOCK_UN)
  os.close(fd)
 m.putnew(R/'RESULT.json',m.encoded(result))
print(json.dumps({'passed':result['passed'],'error':result.get('error'),'cleanup_known':False,'signals':0,'ui_inputs':0,'result':m.ref(R/'RESULT.json')}));sys.exit(0 if result['passed']else 1)
