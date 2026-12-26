"""One bounded local fixed-modulus diagnostic; no network or model execution."""
import os
import resource
import sys
import time

START_WALL=time.monotonic()
START_CPU=time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(45,46))
resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS,0)<15:
    os.setpriority(os.PRIO_PROCESS,0,15)
sys.dont_write_bytecode=True

import hashlib
import json
from pathlib import Path
import signal
import traceback

HERE=Path(__file__).resolve().parent
FROZEN=HERE/'frozen'
INPUT=HERE/'inputs'
OUTPUT=HERE/'actual'
OUTPUT.mkdir(mode=0o700,exist_ok=False)
class Unresolved(Exception):
    """Early process limit before the verified scientific modules are imported."""

def require(ok,message):
    if not ok:raise ValueError(message)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(name,value,cap):
    require(Path(name).name==name,'flat_output_name')
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    require(len(raw)<=cap,'bounded:'+name)
    p=OUTPUT/name
    with p.open('xb',buffering=0) as f:
        os.fchmod(f.fileno(),0o600)
        at=0
        while at<len(raw):
            count=f.write(raw[at:]);require(bool(count),'complete_output_write');at+=count
        os.fsync(f.fileno())
    require(p.read_bytes()==raw,'output_readback')
def outer_budget():
    if time.process_time()-START_CPU>40:raise Unresolved('whole_source_CPU_40s')
    if time.monotonic()-START_WALL>55:raise Unresolved('whole_source_wall_55s')
def signal_limit(signum,frame):
    raise Unresolved('process_signal_limit:'+str(signum))

signal.signal(signal.SIGALRM,signal_limit)
signal.signal(signal.SIGXCPU,signal_limit)
signal.signal(signal.SIGTERM,signal_limit)
signal.alarm(60)
counts={}
runtime=None
result=None
after=None
error=None
status='FAILED'
phase='source_freeze'
denials=[]
try:
    freeze=json.loads((HERE/'SOURCE_FREEZE.json').read_bytes())
    require(pin(Path(__file__).read_bytes())==freeze['wrapper'],'local_wrapper_pin')
    exe=Path(sys.executable).resolve()
    require(str(exe)==freeze['python_executable']['path'] and pin(exe.read_bytes())=={k:freeze['python_executable'][k] for k in ('bytes','sha256')},'python_executable_pin')
    protocol=FROZEN/'PROTOCOL_FROZEN.json'
    require(pin(protocol.read_bytes())==freeze['protocol'],'protocol_pin')
    q=json.loads(protocol.read_bytes())
    task=[Path(__file__),HERE/'SOURCE_FREEZE.json',protocol]
    for r in q['inputs'].values():task.append(INPUT/r['name'])
    for r in q['sources'].values():
        p=FROZEN/r['name'];require(pin(p.read_bytes())=={k:r[k] for k in ('bytes','sha256')},'source_pin:'+r['name']);task.append(p)
    sys.path.insert(0,str(FROZEN/'source'))
    from cloud_numeric_runtime import Runtime,early_deny_network_and_process
    from cloud_modular_worker import experiment
    from modular_certificate import Unresolved
    for name in ('cloud_numeric_runtime','cloud_modular_worker','modular_certificate','modular_cloud_binding','evidence_store'):
        require(Path(sys.modules[name].__file__).resolve()==FROZEN/'source'/(name+'.py'),'imported_source_location:'+name)
    denials=early_deny_network_and_process()
    limits={name:list(resource.getrlimit(kind)) for name,kind in (
        ('CPU',resource.RLIMIT_CPU),('AS',resource.RLIMIT_AS),('FSIZE',resource.RLIMIT_FSIZE),
        ('NOFILE',resource.RLIMIT_NOFILE),('CORE',resource.RLIMIT_CORE))}
    save('START.json',{'schema':'local-fixed-modular-start-v75','key':q['key'],
        'pid':os.getpid(),'limits':limits,'affinity':sorted(os.sched_getaffinity(0)),
        'nice':os.getpriority(os.PRIO_PROCESS,0),'protocol':freeze['protocol'],
        'wrapper':freeze['wrapper'],'HeptaRuntime_cloud_execution':False,
        'controller_contract':'GNU timeout TERM65s then KILL2s; one scientific process',
        'scientific_execution_intent':1},32768)
    phase='actual_runtime_before'
    runtime=Runtime(task,OUTPUT,counts)
    np=runtime.import_numeric()
    outer_budget()
    before=runtime.freeze_runtime_origins()
    save('RUNTIME_BEFORE.json',before,1048576)
    runtime.install_audit()
    outer_budget()
    phase='original_scientific_diagnostic'
    result=experiment(np,protocol,INPUT,FROZEN,OUTPUT,outer_budget,counts)
    save('RESULT.json',result,131072)
    phase='actual_runtime_after'
    after=runtime.finish()
    save('RUNTIME_AFTER.json',after,1048576)
    require(after['ending_passed'] and not denials,'runtime_finish')
    status=result['status']
except BaseException as exc:
    error={'phase':phase,'type':type(exc).__name__,'message':str(exc),
           'traceback':traceback.format_exc()[-12000:]}
finally:
    signal.alarm(0)
    try:
        ending={'schema':'local-fixed-modular-terminal-v75','status':status,'error':error,
            'source_CPU_seconds_from_first_imports':time.process_time()-START_CPU,
            'source_wall_seconds_from_first_imports':time.monotonic()-START_WALL,
            'full_process_rusage_self':list(resource.getrusage(resource.RUSAGE_SELF)),
            'counts':counts,'denied_network_or_process_calls':denials,
            'original_result_available':result is not None,
            'runtime_after_available':after is not None,
            'new_model_forward':0,'new_training':0,'new_HIA_execution':0,
            'cloud_qualification_claimed':False,'old_unknown_outcomes_changed':False}
        save('TERMINAL.json',ending,262144)
        print(json.dumps({'status':status,'phase':phase,'error_type':None if error is None else error['type'],
                          'result_available':result is not None}),flush=True)
    except BaseException:
        traceback.print_exc()
        raise
raise SystemExit(0 if status in ('COMPLETED','UNRESOLVED_MODULAR_RANK','UNRESOLVED_RESOURCE_CAP') else 2)
