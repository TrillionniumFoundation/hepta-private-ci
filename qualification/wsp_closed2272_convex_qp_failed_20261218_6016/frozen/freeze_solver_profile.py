"""Import and inspect the exact installed solver image; never construct a solver."""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time
START=time.monotonic();CPU=time.process_time()
ROOT=Path(__file__).parent
resource.setrlimit(resource.RLIMIT_CPU,(10,10));resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
os.sched_setaffinity(0,{0})
def expire(*_):raise TimeoutError('profile-only wall20')
signal.signal(signal.SIGALRM,expire);signal.alarm(20)
sys.path.insert(0,str(ROOT/'source'))
from solver_environment import observe,core
def write(name,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (ROOT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'path':str(ROOT/name),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
profile=write('NUMERIC_PROFILE_FROZEN.json',observe())
inspection={'profile':profile,'class_attributes':{name:[v for v in dir(getattr(core,name)) if not v.startswith('__')]
    for name in ('HighsModel','HighsLp','HighsHessian','HighsSparseMatrix','HighsSolution','HighsInfo')},
    'getOptionValue_doc':core._Highs.getOptionValue.__doc__,'getModel_doc':core._Highs.getModel.__doc__,
    'options': [x for x in dir(core.HighsOptions) if not x.startswith('__')],
    'solver_instances':0,'model_instances':0,'passModel':0,'QP_LP_run_calls':0,
    'Actor_head_DP_native_worlds':0,'control_optimization':0,
    'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,
    'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
record=write('SOLVER_INTERFACE_STATIC_QUALIFICATION.json',inspection)
signal.alarm(0);print(json.dumps({'profile':profile,'inspection':record,'solver_calls':0},sort_keys=True))
