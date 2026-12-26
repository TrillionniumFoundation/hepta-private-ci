"""Prepared one-shot stdlib-only contract fixture entry; not an Actor run."""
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
OPERATION='wsp-3b67-e6-full-actor-bias-contract-tiny-v1-q1'
LIMITS={'CPU_soft_seconds':10,'CPU_hard_seconds':15,'alarm_seconds':20,
        'outer_seconds':30,'outer_grace_seconds':3,'address_space_bytes':268435456,
        'cgroup_memory_max_bytes':268435456,'cgroup_cpu_percent_max':100,
        'nice_minimum':19,'artifact_file_bytes':2097152,'artifact_total_bytes':4194304}


def need(ok,message):
    if not ok:raise ValueError(message)


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def doc(raw):
    def pairs(items):
        value={}
        for key,item in items:
            need(key not in value,'DUPLICATE_KEY');value[key]=item
        return value
    def bad(_):raise ValueError('NONFINITE_JSON')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def ver(s):return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode,s.st_nlink)


def read(path,cap):
    need(path.is_absolute() and path.resolve(strict=True)==path,'CANONICAL_SOURCE')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap,'SOURCE_BOUND')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    need(ver(a)==ver(b)==ver(path.lstat()) and len(raw)==a.st_size<=cap,'STABLE_READ')
    return raw,ver(a)


def load(name,raw,path):
    need(name not in sys.modules,'FRESH_SOURCE_MODULE')
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,str(path),'exec'),m.__dict__)
    return m


def limits():
    for key,a,b in ((resource.RLIMIT_CPU,10,15),(resource.RLIMIT_AS,256<<20,256<<20),
                    (resource.RLIMIT_FSIZE,2<<20,2<<20)):
        old=resource.getrlimit(key)
        need((old[0]==resource.RLIM_INFINITY or old[0]>=a)
             and (old[1]==resource.RLIM_INFINITY or old[1]>=b),'NO_LIMIT_WEAKENING')
        resource.setrlimit(key,(a,b))
    need(os.getpriority(os.PRIO_PROCESS,0)>=19,'SUPERVISED_NICE')
    allowed=os.sched_getaffinity(0);need(bool(allowed),'AFFINITY')
    os.sched_setaffinity(0,{min(allowed)})
    def expired(*_):raise TimeoutError('TINY_BOUNDED_TIME')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(20)


def resources():
    def small(path):
        with open(path,'rb') as f:raw=f.read(65537)
        need(len(raw)<=65536,'RESOURCE_READ_CAP');return raw.decode('ascii').strip()
    rows=small('/proc/self/cgroup').splitlines();cg=[v[3:] for v in rows if v.startswith('0::')]
    need(len(cg)==1 and cg[0].startswith('/') and '..' not in Path(cg[0]).parts,'CGROUP_V2')
    p=Path('/sys/fs/cgroup')/cg[0].lstrip('/')
    values={n:small(p/n) for n in ('memory.max','memory.current','cpu.max')}
    cpu=values['cpu.max'].split()
    need(values['memory.max'].isdigit() and 0<int(values['memory.max'])<=256<<20
         and len(cpu)==2 and all(v.isdigit() for v in cpu) and 0<int(cpu[0])<=int(cpu[1]),
         'ACTUAL_TINY_CGROUP_CAPS')
    return {'path':str(p),'files':values,'affinity':sorted(os.sched_getaffinity(0)),
            'nice':os.getpriority(os.PRIO_PROCESS,0),
            'rlimits':{k:list(resource.getrlimit(getattr(resource,k))) for k in ('RLIMIT_CPU','RLIMIT_AS','RLIMIT_FSIZE')}}


def no_numeric_imports():
    need(not any(n.split('.')[0] in {'numpy','torch','jax','scipy','tensorflow'} for n in sys.modules),
         'STDLIB_SYNTHETIC_ONLY')


def main():
    need(len(sys.argv)==3 and all(len(v)==64 and all(c in '0123456789abcdef' for c in v)
                                for v in sys.argv[1:]),'REQUEST_AND_APPROVAL_SHA')
    need(sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode
         and not sys.flags.optimize,'ISOLATED_STDLIB_ENTRY')
    request_raw,rv=read(HERE/'TINY_REQUEST.json',1<<20)
    approval_raw,av=read(HERE/'ROOT_TINY_EXECUTION_APPROVAL.json',1<<20)
    need(pin(request_raw)['sha256']==sys.argv[1] and pin(approval_raw)['sha256']==sys.argv[2], 'PINNED_CONTROLS')
    request,approval=doc(request_raw),doc(approval_raw)
    need(request['schema']=='hepta.e6.full-actor-bias.tiny-request.v1'
         and request['operation_key']==OPERATION and request['limits']==LIMITS
         and approval['schema']=='hepta.e6.full-actor-bias.tiny-root-approval.v1'
         and approval['operation_key']==OPERATION and approval['authorized'] is True
         and type(approval['allowed_runs']) is int and approval['allowed_runs']==1
         and approval['request']==pin(request_raw) and approval['entry']==request['entry']
         and approval['freeze']==request['freeze'],'ONE_APPROVED_SYNTHETIC_RUN')
    out=HERE/'tiny_q1';out.mkdir(mode=0o700,exist_ok=False)
    start,cpu=time.monotonic(),time.process_time();guard=None;result=None;failure=None;after_errors=[]
    before_resource=after_resource=None;after={};expected=None
    try:
        limits();sys.set_int_max_str_digits(100000);no_numeric_imports();before_resource=resources()
        freeze_raw,fv=read(HERE/'FREEZE_PREPARED.json',2<<20)
        need(pin(freeze_raw)==request['freeze'],'SOURCE_FREEZE')
        freeze=doc(freeze_raw);entries={r['path']:{k:r[k] for k in ('bytes','sha256')} for r in freeze['members']}
        need(len(entries)==len(freeze['members']) and entries['QUALIFY_TINY.py']==request['entry'], 'TINY_ENTRY_PIN')
        bootstrap={}
        for name in ('QUALIFY_TINY.py','evidence_io.py','bound_io.py'):
            raw,v=read(HERE/name,2<<20);need(pin(raw)==entries[name],'BOOTSTRAP_PIN');bootstrap[name]=(raw,v)
        io=load('evidence_io',bootstrap['evidence_io.py'][0],HERE/'evidence_io.py')
        bounded=load('bound_io',bootstrap['bound_io.py'][0],HERE/'bound_io.py');guard=bounded.Guard()
        for name,raw,v,cap in (('TINY_REQUEST.json',request_raw,rv,1<<20),
             ('ROOT_TINY_EXECUTION_APPROVAL.json',approval_raw,av,1<<20),('FREEZE_PREPARED.json',freeze_raw,fv,2<<20)):
            guard.remember(HERE/name,raw,v,cap)
        for name,(raw,v) in bootstrap.items():guard.remember(HERE/name,raw,v,2<<20)
        source=bounded.source_tree(guard,HERE,freeze)
        env=guard.load_checked_module('environment',source['environment.py'],HERE/'environment.py')
        contract=bounded.document(source['ENVIRONMENT_CONTRACT.private.json']);env.python_gate(guard,contract)
        expected=bounded.document(source['TINY_EXPECTED.json'])
        need(expected=={'methods':8,'top_level_attempts':35,'returns':15,'expected_refusals':20,
             'candidate_score_reference_RN_attempts':4,'candidate_score_reference_RN_returns':4,
             'full_Actor_calls':0,'NumPy_imports':0,'TRAIN_or_TEST_payload_reads':0},'FIXED_HAND_EXPECTATIONS')
        for name,file in (('rn64_reference','reference/rn64_reference.py'),('selection_contract','selection_contract.py'),
                          ('capture_head','reference/capture_head.py'),('actor_check','actor_check.py'),
                          ('test_contract','test_contract.py')):
            guard.load_checked_module(name,source[file],HERE/file)
        result=sys.modules['test_contract'].run_prepared_suite()
        need(result['methods']==8 and result['failures']==[] and result['errors']==[]
             and result['counts']==result['expected_counts']=={k:expected[k] for k in
                  ('top_level_attempts','returns','expected_refusals')}
             and result['reference_counts']==result['expected_reference_counts']=={k:expected[k] for k in
                  ('candidate_score_reference_RN_attempts','candidate_score_reference_RN_returns')},'EXACT_HAND_MENU_PASS')
        env.python_gate(guard,contract);no_numeric_imports()
    except BaseException as exc:
        failure={'type':type(exc).__name__,'message':str(exc)[:8192],'traceback':traceback.format_exc(limit=18)[-16384:]}
    finally:
        remaining=signal.alarm(0)
        if guard is not None:after,after_errors=guard.after()
        try:
            no_numeric_imports();after_resource=resources()
            if before_resource is not None:
                need(before_resource['path']==after_resource['path'] and all(
                     before_resource['files'][k]==after_resource['files'][k] for k in ('memory.max','cpu.max')), 'RESOURCE_AFTER')
        except BaseException as exc:after_errors.append({'gate':'final','type':type(exc).__name__,'message':str(exc)[:2048]})
        complete=failure is None and result is not None and not after_errors
        output={'schema':'hepta.e6.full-actor-bias.tiny-result.v1','operation_key':OPERATION,
            'passed':complete,'fixture_result':result,'failure':failure,'after_errors':after_errors,
            'source_before':{} if guard is None else guard.records,'source_after':after,
            'source_after_equal':guard is not None and not after_errors,
            'before_resource':before_resource,'after_resource':after_resource,
            'actual_python':sys.version,'actual_executable':sys.executable,
            'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,
            'maxrss_KiB_linux':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'alarm_remaining_when_cancelled':remaining,'alarm_excludes_final_hash_and_publication':True,
            'actual_Actor_calls':0,'NumPy_imports':0,'actual_TRAIN_or_TEST_payload_reads':0,
            'Core_calls':0,'HIA_native_calls':0,'decision':None,'adoption_authorized':False,
            'original_outer_trusted_terminal_required':True}
        raw=(json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(len(raw)<=2<<20,'TINY_OUTPUT_CAP')
        with (out/'RESULT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        print(json.dumps({'operation_key':OPERATION,'passed':complete,'RESULT':pin(raw)},sort_keys=True))
    return 0 if complete else 1


if __name__=='__main__':raise SystemExit(main())
