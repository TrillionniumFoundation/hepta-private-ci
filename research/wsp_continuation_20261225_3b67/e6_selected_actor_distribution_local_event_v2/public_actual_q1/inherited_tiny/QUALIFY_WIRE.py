"""One fixed hand-fixture run; no actual world, Actor, threshold or PMF call."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import types

HERE=Path(__file__).resolve().parent
OPERATION='wsp-3b67-selected-actor-distribution-wire-tiny-v1-q1'
MODULES=('source_graph','antichain_exact','adapter_io','verify_distribution','test_wire')
LIMITS={'CPU_soft_seconds':10,'CPU_hard_seconds':15,'alarm_seconds':20,
        'outer_seconds':30,'address_space_bytes':268435456,'file_bytes':4194304}


def need(ok,message):
    if not ok:raise ValueError(message)


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def version(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


def read(path,expected=None):
    need(path.is_absolute() and path.resolve(strict=True)==path,'CANONICAL_FILE')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream:
        a=os.fstat(stream.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=1<<20,'SMALL_SOURCE')
        raw=stream.read((1<<20)+1);b=os.fstat(stream.fileno())
    need(version(a)==version(b)==version(path.lstat()) and len(raw)==a.st_size,'STABLE_SOURCE')
    if expected is not None:need(pin(raw)==expected,'EXACT_SOURCE_PIN')
    return raw,version(a)


def main():
    need(len(sys.argv)==3 and all(len(x)==64 and all(c in '0123456789abcdef' for c in x)
                                 for x in sys.argv[1:]),'CONTROL_SHA_ARGUMENTS')
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and not sys.flags.optimize,'ISOLATED_STDLIB')
    rr,rv=read(HERE/'TINY_REQUEST.json');ar,av=read(HERE/'ROOT_TINY_APPROVAL.json')
    need(pin(rr)['sha256']==sys.argv[1] and pin(ar)['sha256']==sys.argv[2],'ORIGINAL_CONTROL_BYTES')
    request,approval=json.loads(rr),json.loads(ar)
    need(request['schema']=='hepta.selected-actor-distribution.tiny-request.v1'
         and request['operation_key']==OPERATION and request['limits']==LIMITS
         and approval['authorized'] is True and type(approval['allowed_runs']) is int
         and approval['allowed_runs']==1 and approval['request']==pin(rr)
         and approval['entry']==request['entry'],'ONE_FIXED_HAND_SUITE')
    out=HERE/'tiny_q1';out.mkdir(mode=0o700,exist_ok=False)
    tracked={str(HERE/'TINY_REQUEST.json'):(pin(rr),rv),str(HERE/'ROOT_TINY_APPROVAL.json'):(pin(ar),av)}
    started,cpu=time.monotonic(),time.process_time();suite=None;failure=None;errors=[];after={}
    try:
        allowed=os.sched_getaffinity(0);need(allowed,'CPU_AVAILABLE');os.sched_setaffinity(0,{min(allowed)})
        for key,a,b in ((resource.RLIMIT_CPU,10,15),(resource.RLIMIT_AS,256<<20,256<<20),
                        (resource.RLIMIT_FSIZE,4<<20,4<<20)):
            old=resource.getrlimit(key);need((old[0]==resource.RLIM_INFINITY or old[0]>=a)
                 and (old[1]==resource.RLIM_INFINITY or old[1]>=b),'NO_LIMIT_WEAKENING')
            resource.setrlimit(key,(a,b))
        def expired(*_):raise TimeoutError('FIXED_HAND_SUITE_BUDGET')
        signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(20)
        need(set(request['sources'])=={n+'.py' for n in MODULES},'EXACT_FIVE_MODULES')
        raw,old=read(HERE/'QUALIFY_WIRE.py',request['entry']);tracked[str(HERE/'QUALIFY_WIRE.py')]=(pin(raw),old)
        for name in MODULES:
            raw,old=read(HERE/(name+'.py'),request['sources'][name+'.py'])
            tracked[str(HERE/(name+'.py'))]=(pin(raw),old)
            need(name not in sys.modules,'FRESH_MODULE');m=types.ModuleType(name)
            m.__file__=str(HERE/(name+'.py'));sys.modules[name]=m;exec(compile(raw,m.__file__,'exec'),m.__dict__)
        suite=sys.modules['test_wire'].run()
        need(suite['passed'] is True and suite['top_level_calls']==12 and suite['returns']==4
             and suite['expected_refusals']==8,'EXACT_HAND_EXPECTATIONS')
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    finally:
        remaining=signal.alarm(0)
        for path,(expected,old) in sorted(tracked.items()):
            try:
                raw,observed=read(Path(path),expected);need(observed==old,'UNCHANGED_SOURCE_VERSION_AFTER')
                after[path]=(pin(raw),observed)
            except BaseException as exc:errors.append({'path':path,'message':str(exc)})
        if any(n.split('.')[0] in {'numpy','torch','jax','scipy','tensorflow'} for n in sys.modules):
            errors.append({'gate':'imports','message':'UNEXPECTED_NUMERIC_LIBRARY'})
        passed=failure is None and suite is not None and not errors and after==tracked
        result={'schema':'hepta.selected-actor-distribution.tiny-result.v1','passed':passed,
            'operation_key':OPERATION,'suite':suite,'failure':failure,'after_errors':errors,
            'source_before':tracked,'source_after':after,'source_after_equal':after==tracked,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-started,
            'maxrss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'alarm_remaining_when_cancelled':remaining,'actual_python':sys.version,
            'actual_world_or_model_or_root_forward_calls':0,'TEST_queries':0,
            'finalization_excluded_from_inner_alarm':True,'outer_dependency_gate_required':True}
        raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode();need(len(raw)<=1<<20,'SMALL_RESULT')
        with (out/'RESULT.json').open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
        print(json.dumps({'operation_key':OPERATION,'passed':passed,'result':pin(raw)}))
    return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
