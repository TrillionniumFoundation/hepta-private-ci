"""Separate desktop calculation using frozen 9440 math after Colab busy.
The Colab entry, protocol, plan, and provider locks are not modified.
"""
from pathlib import Path
import hashlib,json,os,resource,signal,sys,time,traceback
ROOT=Path('/data/HeptaRuntimeTasks/ndu-j1-text-bottleneck-bound-29c21622-v1')
SRC=ROOT/'source_package'
OUT=ROOT/'desktop_bound_after_colab_busy_v1'
INPUT=ROOT/'first_extract_v1/private_inputs/INPUT.json'
MF='94400235c4b7412a159c6a629bb73a1124eba63e23bec55b3adeea69ed181e1c'
IP={'bytes':6874,'sha256':'cf3818c1d7ef621996562300a98d214fa39fd080263cab0188b2561833e66c54'}
ENTRY=time.monotonic()
closing=False
def need(x,m):
    if not x:raise ValueError(m)
def check():
    if time.monotonic()-ENTRY>(75 if closing else 60):raise TimeoutError('Fixed desktop deadline')
def alarm(*unused):
    global closing
    if closing:os._exit(124)
    closing=True
    signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+75-time.monotonic()))
    raise TimeoutError('Work deadline; immutable absolute close')
def sync(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def main():
    global closing
    os.umask(0o077)
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,60)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(60,70))
    need(26 in os.sched_getaffinity(0),'Explicit CPU currently available')
    os.sched_setaffinity(0,{26})
    need(Path.cwd()==ROOT and ROOT.resolve(strict=True)==ROOT,'Exact installed task root')
    helper=(SRC/'source/host_extract.py').read_bytes()
    need(len(helper)==10376 and hashlib.sha256(helper).hexdigest()=='76c14abc09cc5f9e7345223f136db5d82ad3660263c1d4b9b69040d02efb59c7','Exact saved-byte IO helper')
    sys.path.insert(0,str(SRC/'source'))
    import host_extract as io
    before=io.source(SRC,MF);raw=io.read(INPUT,128<<10,IP)
    OUT.mkdir(mode=0o700,exist_ok=False);sync(ROOT)
    def write(name,data):
        check();b=data if isinstance(data,bytes) else io.canonical(data)
        result=io.write(OUT/name,b);sync(OUT);return result
    write('RUNNER.original.py',globals()['__SOURCE_BYTES__']);write('INPUT.original.json',raw)
    result=None;error=None;outputs={}
    try:
        from bound_core import calculate
        result=calculate(io.parse(raw),check)
        need(result['calculation_complete'] and io.source(SRC,MF)==before and io.read(INPUT,128<<10,IP)==raw,'Complete result and unchanged whole sources/input')
        outputs['DP_BOUND']=write('DP_BOUND.json',result)
    except BaseException as e:error={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    finally:
        closing=True;signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+75-time.monotonic()))
        usage=resource.getrusage(resource.RUSAGE_SELF)
        checks={'schema':'ndu.j1.text-bound.desktop-proof-checks.v1','calculation_complete':error is None and result is not None,
            'provider':'desktop','Colab_scientific_execution_claimed':False,
            'reason':'Colab execute ACCOUNT_OR_REQUEST_BUSY; own inspect PLANNED with empty effects and receipts',
            'original_Colab_request':'ndu-j1-text-bound-29c21622-v1','frozen_mathematics':before,'input':IP,
            'error':error,'new_math_counts':None if result is None else result['new_math_counts'],
            'new_original_model_native_codec_target_loader_calls':0,
            'sources_and_input_read_through_EOF_before_after':error is None,
            'origin_scope':'root-admitted 935c reader and exact unchanged extracted input',
            'machine_conclusion_conditional_on_original_binary64_RNE_without_fast_math':True,
            'actual_affinity':sorted(os.sched_getaffinity(0)),
            'actual_rlimits':{'AS':resource.getrlimit(resource.RLIMIT_AS),'CPU':resource.getrlimit(resource.RLIMIT_CPU)},
            'wall_seconds':time.monotonic()-ENTRY,'user_cpu_seconds':usage.ru_utime,
            'system_cpu_seconds':usage.ru_stime,'max_rss_kib':usage.ru_maxrss,'outputs':dict(outputs)}
        outputs['PROOF_CHECKS']=write('PROOF_CHECKS.json',checks)
        receipt={'schema':'ndu.j1.text-bound.desktop-receipt.v1','passed':checks['calculation_complete'],
            'provider':'desktop','decision':None if result is None else result['decision'],
            'outputs':outputs,'error':error,'elapsed_seconds':time.monotonic()-ENTRY}
        write('RECEIPT.json',receipt);check();print(json.dumps(receipt,sort_keys=True),flush=True)
        check();os._exit(0 if receipt['passed'] else 1)
if __name__=='__main__':main()
