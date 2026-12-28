"""Create-only local diagnostic launch; never calls the old planner or Actor."""
from pathlib import Path
import hashlib,json,os,resource,signal,subprocess,sys,time,traceback
START=time.monotonic();CPU=time.process_time();CHILD=None
def need(ok,text):
    if not ok:raise ValueError(text)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(path,raw):
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
def pin(path):
    b=path.read_bytes();return {'path':str(path),'bytes':len(b),'sha256':sha(b)}
def expire(*_):raise TimeoutError('diagnostic supervisor wall90/CPU10')
def stop_child():
    if CHILD is not None and CHILD.poll() is None:os.killpg(CHILD.pid,signal.SIGKILL);CHILD.wait(timeout=5)
need(len(sys.argv)==3,'frozen protocol and SHA')
path=Path(sys.argv[1]);raw=path.read_bytes();need(sha(raw)==sys.argv[2],'frozen protocol')
p=json.loads(raw);need(p['schema']=='hepta.closed2288-necessary-outer-LP-once.v1','exact diagnostic version')
root=Path(p['execution_root']);need(not root.exists(),'unique create-only diagnostic identity')
need(p['limits']=={'worker_CPU_seconds_hard':60,'worker_wall_seconds':75,'worker_AS_bytes':536870912,
  'supervisor_wall_seconds':90,'supervisor_CPU_timer_seconds':10,'minimum_free_bytes':33554432},'unchanged budgets')
need(os.statvfs(root.parent).f_bavail*os.statvfs(root.parent).f_frsize>=33554432,'32MiB free-space gate')
for item in list(p['source_pins'].values())+list(p['inputs'].values())+[p['numeric_profile'],p['method']]:
    f=Path(item['path']);need(f.is_file() and not f.is_symlink(),'regular pinned input')
    b=f.read_bytes();need((len(b),sha(b))==(item['bytes'],item['sha256']),'all original input/source pins')
need(p['source_pins']['launcher']['sha256']==sha(Path(__file__).read_bytes()),'actual supervisor identity')
resource.setrlimit(resource.RLIMIT_CPU,(70,70));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
signal.signal(signal.SIGPROF,expire);signal.setitimer(signal.ITIMER_PROF,10)
signal.signal(signal.SIGALRM,expire);signal.alarm(90)
root.mkdir(mode=0o700);(root/'output').mkdir()
write(root/'LAUNCH_CLAIM.json',canonical({'protocol_sha256':sha(raw),'maximum_new_LP_calls':1,
 'maximum_new_Actor_backward_DP_native_weight_candidates_worlds':0,'automatic_scientific_retry':False,
 'original_joint_SLSQP_not_called':True,'previous_QP_not_recalled':True,'new2288_input_version_explicit':True,'old2272_certificate_not_reused':True,'explicit_new_local_numeric_platform':True}))
argv=[p['python_executable'],'-I','-B',p['source_pins']['worker']['path'],str(path),sha(raw)]
before=resource.getrusage(resource.RUSAGE_CHILDREN);error=None;exit_code=None
try:
    with (root/'stdout').open('xb') as stdout,(root/'stderr').open('xb') as stderr:
        CHILD=subprocess.Popen(argv,cwd=str(root),env={**os.environ,**p['thread_environment']},
          stdout=stdout,stderr=stderr,start_new_session=True)
        pid=CHILD.pid;exit_code=CHILD.wait(timeout=80)
except BaseException as e:
    error={'error':repr(e),'traceback':traceback.format_exc()};stop_child()
    exit_code=CHILD.returncode if CHILD is not None else None
finally:
    signal.alarm(0);signal.setitimer(signal.ITIMER_PROF,0)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
receipt={'schema':'closed2288-necessary-outer-LP-execution-receipt.v1','protocol_sha256':sha(raw),
 'argv':argv,'pid':CHILD.pid if CHILD is not None else None,'exit_code':exit_code,'error':error,
 'child_CPU_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
 'child_maxrss_KiB':after.ru_maxrss,'supervisor_CPU_seconds':time.process_time()-CPU,
 'wall_seconds':time.monotonic()-START,'stdout':pin(root/'stdout'),'stderr':pin(root/'stderr'),
 'automatic_scientific_retry':False,'no_model_parameter_written_or_selected':True}
for name in ['RESULT.json','OUTPUT_MANIFEST.json','LP_ENTERED.json','LP_RETURN.json','EXACT_SEPARATION_CERTIFICATE.json']:
    f=root/'output'/name
    if f.is_file():receipt[name]=pin(f)
write(root/'EXECUTION_RECEIPT.json',canonical(receipt));print(json.dumps(receipt,sort_keys=True),flush=True)
raise SystemExit(0 if exit_code==0 else 1)
